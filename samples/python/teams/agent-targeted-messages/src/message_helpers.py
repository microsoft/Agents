# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Typed activity and card helpers for the reminder agent."""

from typing import Any

from microsoft_agents.activity import (
    Activity,
    ActivityTypes,
    Attachment,
    CardAction,
    Entity,
    SuggestedActions,
)
from microsoft_agents.hosting.core import TurnContext
from microsoft_agents.hosting.msteams import TeamsTurnContext


def is_targeted(context: TeamsTurnContext) -> bool:
    return context.activity.is_recipient_targeted()


def _commands(user_id: str | None, entries: list[tuple[str, str]]) -> SuggestedActions:
    actions = [
        CardAction(type="Action.Submit", title=title, value={"command": command})
        for title, command in entries
    ]
    return SuggestedActions(to=[user_id] if user_id else [], actions=actions)


async def send_message(
    context: TurnContext,
    application: Any,
    *,
    text: str | None = None,
    card: dict[str, Any] | None = None,
    suggested_actions: SuggestedActions | None = None,
    ai_generated: bool = False,
) -> None:
    attachments = (
        [
            Attachment(
                content_type="application/vnd.microsoft.card.adaptive",
                content=card,
            )
        ]
        if card is not None
        else None
    )
    fields: dict[str, Any] = {}
    if text is not None:
        fields["text"] = text
    if attachments is not None:
        fields["attachments"] = attachments
    if suggested_actions is not None:
        fields["suggested_actions"] = suggested_actions
    if ai_generated:
        fields["entities"] = [
            Entity(
                type="https://schema.org/Message",
                additionalType=["AIGeneratedContent"],
            )
        ]
    activity = Activity(type=ActivityTypes.message, **fields)
    conversation = context.activity.conversation
    if conversation and conversation.conversation_type == "personal":
        await context.send_activity(activity)
        return

    activity.recipient = context.activity.from_property
    teams_context = TeamsTurnContext(context, application)
    await teams_context.send_targeted_activity(activity, activity.recipient)


async def send_invoke_response(
    context: TurnContext, body: dict[str, Any] | None = None
) -> None:
    value = {"status": 200}
    if body is not None:
        value["body"] = body
    await context.send_activity(
        Activity(type="invokeResponse", value=value)
    )
