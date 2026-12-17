# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Own pending attachment data and background OneDrive uploads."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import uuid4

from microsoft_agents.activity import Activity, Attachment
from microsoft_agents.hosting.core import TurnContext

from .files import download_attachment, upload_to_onedrive


logger = logging.getLogger(__name__)
CONTENT_TYPE_FILE_DOWNLOAD = "application/vnd.microsoft.teams.file.download.info"
CONTENT_TYPE_FILE_CONSENT = "application/vnd.microsoft.teams.card.file.consent"
CONTENT_TYPE_FILE_INFO = "application/vnd.microsoft.teams.card.file.info"


def _mapping(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value

    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        dumped = model_dump(mode="python", by_alias=False, exclude_none=True)
        if isinstance(dumped, dict):
            return dumped

    return {}


def _field(mapping: dict[str, Any], *names: str) -> Any:
    for name in names:
        if name in mapping:
            return mapping[name]

    return None


async def _download_attachment_or_none(
    attachment: Attachment | None,
    downloader: Callable[[str], Awaitable[bytes]],
) -> bytes | None:
    if attachment is None or attachment.content_type != CONTENT_TYPE_FILE_DOWNLOAD:
        return None

    content = _mapping(attachment.content)
    url = content.get("downloadUrl") or content.get("download_url")
    if not isinstance(url, str) or not url:
        logger.warning("Incoming file attachment did not include a download URL")
        return None

    try:
        return await downloader(url)
    except Exception:
        logger.exception("Failed to download incoming attachment")
        return None


class UploadService:
    def __init__(
        self,
        *,
        download: Callable[[str], Awaitable[bytes]] = download_attachment,
        upload: Callable[[str, bytes], Awaitable[None]] = upload_to_onedrive,
    ) -> None:
        self._download = download
        self._upload = upload
        self._pending_uploads: dict[str, bytes] = {}
        self._tasks: set[asyncio.Task[None]] = set()

    async def get_attachment_content(self, context: TurnContext) -> bytes | None:
        attachment = next(iter(context.activity.attachments or []), None)
        return await _download_attachment_or_none(attachment, self._download)

    async def send_file_consent(
        self, context: TurnContext, filename: str, content: bytes
    ) -> None:
        file_id = str(uuid4())
        self._pending_uploads[file_id] = content
        consent_context = {"filename": filename, "file_id": file_id}
        attachment = Attachment(
            content_type=CONTENT_TYPE_FILE_CONSENT,
            name=filename,
            content={
                "description": "This is the file I want to send you",
                "sizeInBytes": len(content),
                "acceptContext": consent_context,
                "declineContext": consent_context,
            },
        )
        await context.send_activity(Activity(type="message", attachments=[attachment]))

    async def handle_file_consent(self, context: TurnContext) -> None:
        value = _mapping(context.activity.value)
        action = value.get("action")
        consent_context = _mapping(value.get("context"))
        file_id = _field(consent_context, "file_id", "fileId")
        filename = _field(consent_context, "filename") or "file"
        if not isinstance(file_id, str):
            logger.warning("File-consent activity did not include its file identifier")
            return

        if action == "decline":
            self._pending_uploads.pop(file_id, None)
            await context.send_activity(
                f"Declined. We won't upload file <b>{filename}</b>."
            )
            return

        if action != "accept":
            logger.warning("Ignoring unsupported file-consent action: %s", action)
            return

        content = self._pending_uploads.pop(file_id, None)
        if content is None:
            logger.warning("Ignoring file-consent action for unavailable file %s", file_id)
            return

        await context.send_activity(f"Accepted. Uploading <b>{filename}</b>...")
        upload_info = _mapping(_field(value, "upload_info", "uploadInfo"))
        continuation_data = context.activity.model_dump(
            mode="json", by_alias=True, exclude_none=True
        )
        continuation_data["type"] = "message"
        for field in ("id", "name", "value", "replyToId"):
            continuation_data.pop(field, None)
        continuation_activity = Activity.model_validate(continuation_data)
        adapter = context.adapter
        identity = context.identity

        async def continue_upload(continued_context: TurnContext) -> None:
            await self._upload_in_continuation(
                continued_context, upload_info, content
            )

        async def run_upload() -> None:
            try:
                await adapter.continue_conversation_with_claims(
                    identity, continuation_activity, continue_upload
                )
            except Exception:
                logger.exception("Could not continue file upload for %s", filename)

        task = asyncio.create_task(run_upload())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _upload_in_continuation(
        self,
        context: TurnContext,
        upload_info: dict[str, Any],
        content: bytes,
    ) -> None:
        url = _field(upload_info, "upload_url", "uploadUrl")
        if not isinstance(url, str) or not url:
            raise ValueError("File consent did not include an upload URL")

        await self._upload(url, content)
        filename = _field(upload_info, "name") or "file"
        file_info = Attachment(
            content_type=CONTENT_TYPE_FILE_INFO,
            name=filename,
            content_url=_field(upload_info, "content_url", "contentUrl"),
            content={
                "uniqueId": _field(upload_info, "unique_id", "uniqueId"),
                "fileType": _field(upload_info, "file_type", "fileType"),
            },
        )
        await context.send_activity(
            Activity(
                type="message",
                text=f"<b>{filename}</b> has been successfully uploaded.",
                attachments=[file_info],
            )
        )

    async def wait(self) -> None:
        while self._tasks:
            await asyncio.gather(*tuple(self._tasks), return_exceptions=True)

    async def close(self) -> None:
        await self.wait()
