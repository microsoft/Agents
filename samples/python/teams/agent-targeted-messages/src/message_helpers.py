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
from microsoft_agents.hosting.msteams import TeamsAgentExtension, TeamsTurnContext


def is_targeted(
    context: TurnContext,
    application: Any,
    teams_extension_enabled: bool,
) -> bool:
    if teams_extension_enabled:
        teams_context = TeamsTurnContext(context, application)
        return teams_context.activity.is_recipient_targeted()
    recipient = context.activity.recipient
    return bool(recipient and recipient.properties.get("isTargeted"))


def _card(body: list[dict[str, Any]], actions: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.5",
        "body": body,
        "actions": actions,
    }


def _action(title: str, verb: str, data: dict[str, Any]) -> dict[str, Any]:
    return {"type": "Action.Execute", "title": title, "verb": verb, "data": data}


def _format_span(seconds: float) -> str:
    total = round(seconds)
    if total >= 3600:
        return f"{total // 3600}h {(total % 3600) // 60}m"
    if total >= 60:
        return f"{total // 60}m {total % 60}s"
    return f"{total}s"


def _commands(user_id: str | None, entries: list[tuple[str, str]]) -> SuggestedActions:
    actions = [
        CardAction(type="Action.Submit", title=title, value={"command": command})
        for title, command in entries
    ]
    return SuggestedActions(to=[user_id] if user_id else [], actions=actions)


async def send_message(
    context: TurnContext,
    application: Any,
    teams_extension_enabled: bool,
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

    if teams_extension_enabled:
        activity.recipient = context.activity.from_property
        teams_context = TeamsTurnContext(context, application)
        await teams_context.send_targeted_activity(activity, activity.recipient)
        return

    activity.recipient = context.activity.from_property
    activity.entities = [
        Entity(type="activityTreatment", treatment="targeted")
    ]
    if is_targeted(context, application, False) and context.activity.id:
        activity.entities.append(
            Entity(
                type="targetedMessageInfo",
                targetedMessageId=context.activity.id,
            )
        )
    await context.send_activity(activity)


async def send_invoke_response(
    context: TurnContext, body: dict[str, Any] | None = None
) -> None:
    value = {"status": 200}
    if body is not None:
        value["body"] = body
    await context.send_activity(
        Activity(type="invokeResponse", value=value)
    )
