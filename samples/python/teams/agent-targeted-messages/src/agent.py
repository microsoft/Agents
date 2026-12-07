# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Compose the Teams agent and register its activity routes."""

import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any

from microsoft_agents.activity import ActivityTypes
from microsoft_agents.hosting.core import (
    AgentApplication,
    MemoryStorage,
    TurnContext,
    TurnState,
)
from microsoft_agents.hosting.core.app.proactive import ProactiveOptions
from microsoft_agents.hosting.core.authorization import Connections
from microsoft_agents.hosting.msteams import TeamsAgentExtension
from microsoft_teams.api import AdaptiveCardActionMessageResponse

from .message_helpers import (
    _commands,
    is_targeted,
    send_invoke_response,
    send_message as _send_message,
)
from .reminders import ReminderService, sender_id


LOGGER = logging.getLogger(__name__)
ReactionHandler = Callable[
    [TurnContext, str, str | None, str], Awaitable[None]
]


def create_agent(
    configuration: dict[str, Any],
    connection_manager: Connections,
    *,
    reminders: ReminderService,
    agent_id: str = "",
    reaction: ReactionHandler | None = None,
) -> AgentApplication:
    application = AgentApplication[TurnState](
        storage=MemoryStorage(),
        connection_manager=connection_manager,
        proactive=ProactiveOptions(),
        **configuration,
    )
    teams = TeamsAgentExtension(application)

    async def send_message(
        context: TurnContext,
        _teams: TeamsAgentExtension,
        **options: Any,
    ) -> None:
        await _send_message(
            context,
            application,
            True,
            **options,
        )

    reminders.configure(application, teams, send_message)

    async def show_help(context: TurnContext) -> None:
        text = (
            "**Personal Reminder Agent - Help**\n\n"
            "**Set a reminder:**\n"
            "- `remind me in 5 minutes to check email`\n"
            "- `remind me in 1 hour meeting starts`\n"
            "- `remind me in 30 seconds test`\n"
            "- `remind @John in 10 minutes review PR`\n\n"
            "**Supported time formats:** seconds (`30 seconds`, `30 secs`, `30s`), "
            "minutes (`5 minutes`, `5 mins`, `5m`), and hours (`1 hour`, `2 hrs`, `1h`).\n\n"
            "**Manage reminders:**\n"
            "- `my-reminders` - View your active reminders\n"
            "- `cancel-reminder [id]` - Cancel a specific reminder\n"
            "- `reminder-help` - Show this help message\n"
            "- Use reminder card actions to cancel, dismiss, or snooze a delivery.\n\n"
            "**Reactions:**\n"
            "- `add-reaction [type]` - Add a reaction to a message\n"
            "- `remove-reaction [type]` - Remove a reaction from a message\n"
            "- Reactions cannot be used from slash-command messages.\n"
            "- The agent acknowledges reactions people add to or remove from messages."
        )
        await send_message(
            context,
            teams,
            text=text,
            suggested_actions=_commands(
                sender_id(context.activity),
                [
                    ("Set a 30-second test reminder", "remind me in 30 seconds test"),
                    ("Set a 5-minute reminder", "remind me in 5 minutes check email"),
                    ("My reminders", "my-reminders"),
                ],
            ),
        )

    async def handle_reaction(
        context: TurnContext,
        command: str,
        targeted: bool,
        operation: str,
        quoted_id: str | None,
    ) -> None:
        command_name = "add-reaction" if operation == "add" else "remove-reaction"
        reaction_type = re.sub(
            rf"^{command_name}\s*", "", command, flags=re.IGNORECASE
        ).strip()
        if not reaction_type:
            await send_message(
                context,
                teams,
                text=f"Please specify a reaction type. Example: `{command_name} like`",
            )
            return
        if targeted:
            action = "added" if operation == "add" else "removed"
            await send_message(
                context,
                teams,
                text=(
                    f"Reactions cannot be {action} via slash commands. Please use "
                    f"`{command_name}` by @mentioning the agent in a regular message."
                ),
            )
            return

        activity = context.activity
        message_id = quoted_id or activity.reply_to_id or activity.id
        conversation = activity.conversation
        try:
            if reaction is not None:
                await reaction(context, operation, message_id, reaction_type)
            else:
                client = teams.get_teams_api_client(context)
                method = (
                    client.reactions.add
                    if operation == "add"
                    else client.reactions.delete
                )
                await method(
                    conversation.id if conversation else None,
                    message_id,
                    reaction_type,
                )
        except Exception:
            LOGGER.exception("Failed to %s reaction", operation)
            verb = "adding" if operation == "add" else "removing"
            await send_message(
                context,
                teams,
                text=f"Sorry, I could not finish {verb} that reaction.",
            )
            return

        verb = "Added" if operation == "add" else "Removed"
        await send_message(
            context,
            teams,
            text=f"{verb} a **{reaction_type}** reaction to your message!",
        )

    async def route_command(
        context: TurnContext,
        command: str,
        targeted: bool,
        quoted_id: str | None = None,
        *,
        from_invoke: bool = False,
    ) -> None:
        normalized = command.lower().strip()
        if normalized in ("reminder-help", "help"):
            await show_help(context)
        elif normalized.startswith("remind"):
            await reminders.create_reminder(context, command)
        elif normalized == "my-reminders":
            await reminders.list_reminders(context)
        elif from_invoke:
            await send_message(context, teams, text=f"Executing: {command}")
        elif normalized.startswith("cancel-reminder"):
            identifier = re.sub(
                r"^cancel-reminder\s*", "", command, flags=re.IGNORECASE
            ).strip()
            message = await reminders.cancel_reminder(context, identifier)
            await send_message(context, teams, text=message)
        elif normalized.startswith("add-reaction"):
            await handle_reaction(
                context, command, targeted, "add", quoted_id
            )
        elif normalized.startswith("remove-reaction"):
            await handle_reaction(
                context, command, targeted, "delete", quoted_id
            )
        else:
            await send_message(
                context,
                teams,
                text="Use `reminder-help` to see available commands.",
                suggested_actions=_commands(
                    sender_id(context.activity),
                    [
                        ("Show help", "reminder-help"),
                        ("Remind me in 5 minutes test", "remind me in 5 minutes test"),
                        ("My reminders", "my-reminders"),
                    ],
                ),
                ai_generated=True,
            )

    @application.activity(ActivityTypes.message)
    async def on_message(context: TurnContext, _state: TurnState) -> None:
        activity = context.activity
        text = activity.text or ""
        if not text:
            return

        bot_id = activity.recipient.id if activity.recipient else None
        for mention in activity.get_mentions():
            if mention.mentioned and mention.mentioned.id == bot_id and mention.text:
                text = text.replace(mention.text, "")
        quoted_id = None
        quoted_match = re.search(
            r'<quoted\s+messageId="([^"]+)"\s*/>', text
        )
        if quoted_match:
            quoted_id = quoted_match.group(1)
            text = text.replace(quoted_match.group(0), "")
        await route_command(
            context,
            text.strip(),
            is_targeted(context, application, True),
            quoted_id,
        )

    @application.invoke("suggestedActions/submit")
    async def on_suggested_action(
        context: TurnContext, _state: TurnState
    ) -> None:
        value = context.activity.value
        command = value.get("command") if isinstance(value, dict) else None
        if isinstance(command, str) and command:
            await route_command(
                context,
                command,
                False,
                from_invoke=True,
            )
        else:
            await send_message(context, teams, text="No command specified.")
        await send_invoke_response(context)

    @application.adaptive_card.action_execute("cancel_reminder")
    async def cancel_card_reminder(
        context: TurnContext,
        _state: TurnState,
        action_data: dict[str, Any] | None,
    ) -> AdaptiveCardActionMessageResponse:
        identifier = action_data.get("reminderId") if action_data else None
        result = await reminders.cancel_reminder(
            context,
            identifier if isinstance(identifier, str) else "",
            card_action=True,
        )
        return AdaptiveCardActionMessageResponse(value=result)

    @application.adaptive_card.action_execute("dismiss_reminder")
    async def dismiss_card_reminder(
        context: TurnContext,
        _state: TurnState,
        action_data: dict[str, Any] | None,
    ) -> AdaptiveCardActionMessageResponse:
        identifier = action_data.get("reminderId") if action_data else None
        result = await reminders.dismiss_reminder(
            context, identifier if isinstance(identifier, str) else ""
        )
        return AdaptiveCardActionMessageResponse(value=result)

    @application.adaptive_card.action_execute("snooze_reminder")
    async def snooze_card_reminder(
        context: TurnContext,
        _state: TurnState,
        action_data: dict[str, Any] | None,
    ) -> AdaptiveCardActionMessageResponse:
        return await reminders.snooze_reminder(context, action_data)

    @application.activity("messageReaction")
    async def on_reaction_event(
        context: TurnContext, _state: TurnState
    ) -> None:
        sender = context.activity.from_property
        sender_name = sender.name if sender and sender.name else "Someone"
        for item in context.activity.reactions_added or []:
            user = getattr(item, "user", None)
            name = (
                getattr(user, "display_name", None)
                or getattr(user, "name", None)
                or sender_name
            )
            await send_message(
                context,
                teams,
                text=f"Thanks for the **{item.type}** reaction, {name}!",
            )
        for item in context.activity.reactions_removed or []:
            user = getattr(item, "user", None)
            name = (
                getattr(user, "display_name", None)
                or getattr(user, "name", None)
                or sender_name
            )
            await send_message(
                context,
                teams,
                text=f"Noted! {name} removed their **{item.type}** reaction.",
            )

    return application
