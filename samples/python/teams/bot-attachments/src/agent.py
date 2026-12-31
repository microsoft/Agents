# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Teams attachment consent routes for the Agents SDK."""

from typing import Any
from uuid import uuid4

from microsoft_agents.activity import Activity
from microsoft_agents.hosting.core import AgentApplication, MemoryStorage, TurnContext
from microsoft_agents.hosting.core.authorization import Connections

from .uploads import (
    CONTENT_TYPE_FILE_DOWNLOAD,
    UploadService,
    _download_attachment_or_none,
)


def create_agent(
    configuration: dict[str, Any],
    connection_manager: Connections,
    *,
    uploads: UploadService,
) -> AgentApplication:
    app = AgentApplication(
        storage=MemoryStorage(),
        connection_manager=connection_manager,
        **configuration,
    )

    @app.invoke("fileConsent/invoke")
    async def on_file_consent(context: TurnContext, _state: Any) -> None:
        await uploads.handle_file_consent(context)
        await context.send_activity(
            Activity(type="invokeResponse", value={"status": 200})
        )

    @app.activity("message")
    async def on_message(context: TurnContext, _state: Any) -> None:
        content = await uploads.get_attachment_content(context)
        if content is None:
            await context.send_activity(
                "Welcome to the Agent Attachments sample! Please attach a file or "
                "image to save to your OneDrive."
            )
            return

        attachment = next(iter(context.activity.attachments or []), None)
        filename = (
            (attachment.name if attachment else None) or f"image_{uuid4()}.png"
        )
        await context.send_activity(
            f"Received <b>{filename}</b>. Requesting permission to save to your "
            "OneDrive..."
        )
        await uploads.send_file_consent(context, filename, content)

    return app
