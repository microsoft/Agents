# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Reminder domain operations and their scheduled delivery lifecycle."""

import asyncio
import copy
import logging
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from microsoft_agents.activity import Activity, ChannelAccount
from microsoft_agents.hosting.core import (
    AgentApplication,
    ChannelServiceAdapter,
    TurnContext,
    TurnState,
)
from microsoft_agents.hosting.core.app.proactive import Conversation
from microsoft_agents.hosting.msteams import TeamsAgentExtension
from microsoft_teams.api import AdaptiveCardActionMessageResponse

from .message_helpers import _commands
from .reminder_cards import (
    build_confirmation_card,
    build_delivery_card,
    build_snooze_confirmation_card,
)


LOGGER = logging.getLogger(__name__)
MAX_REMINDER_SECONDS = 2_592_000
MAX_SNOOZE_MINUTES = MAX_REMINDER_SECONDS // 60
TIME_PATTERN = re.compile(
    r"in\s+(\d+)\s*(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h)\b",
    re.IGNORECASE,
)
SELF_PATTERN = re.compile(r"^me(?:\s|,|$)", re.IGNORECASE)

SendMessage = Callable[..., Awaitable[None]]


@dataclass(frozen=True)
class ReminderCommand:
    text: str
    delay: int
    for_self: bool


def parse_reminder(command: str, mention_text: str | None) -> ReminderCommand | None:
    text = re.sub(r"^remind\b", "", command.strip(), flags=re.IGNORECASE).strip()
    for_self = bool(SELF_PATTERN.match(text))
    if mention_text:
        text = text.replace(mention_text, "").strip()
    text = SELF_PATTERN.sub("", text).strip().lstrip(",").strip()

    match = TIME_PATTERN.search(text)
    if match is None:
        return None

    try:
        amount = int(match.group(1))
    except ValueError:
        return None
    unit = match.group(2).lower()
    if unit.startswith("m"):
        amount *= 60
    elif unit.startswith("h"):
        amount *= 3600
    if amount <= 0 or amount > MAX_REMINDER_SECONDS:
        return None

    description = text[:match.start()] + text[match.end():]
    description = description.strip().lstrip(",").strip()
    description = re.sub(r"^(to|that)\s+", "", description, flags=re.IGNORECASE)
    return ReminderCommand(description or "You have a reminder!", amount, for_self)


@dataclass
class Reminder:
    identifier: str
    conversation: Conversation
    adapter: ChannelServiceAdapter
    target_id: str
    target_name: str
    creator_id: str
    creator_name: str
    text: str
    due_time: float


def sender_id(activity: Activity) -> str | None:
    return activity.from_property.id if activity.from_property else None


class ReminderService:
    """Owns reminders, domain operations, and every scheduled delivery task."""

    def __init__(
        self,
        *,
        now: Callable[[], float] = time.time,
        schedule: Callable[
            [Callable[[], Awaitable[None]], float], Callable[[], None]
        ] | None = None,
    ) -> None:
        self.now = now
        self.schedule_override = schedule
        self.reminders: dict[str, Reminder] = {}
        self._scheduled: dict[
            str, tuple[Callable[[], None], asyncio.Task[None] | None]
        ] = {}
        self._closed = False
        self._sequence = 0
        self._application: AgentApplication | None = None
        self._teams: TeamsAgentExtension | None = None
        self._send_message: SendMessage | None = None

    def configure(
        self,
        application: AgentApplication,
        teams: TeamsAgentExtension,
        send_message: SendMessage,
    ) -> None:
        if self._application is not None:
            raise RuntimeError("ReminderService is already configured.")
        self._application = application
        self._teams = teams
        self._send_message = send_message

    def _runtime(self) -> tuple[AgentApplication, TeamsAgentExtension, SendMessage]:
        if (
            self._application is None
            or self._teams is None
            or self._send_message is None
        ):
            raise RuntimeError("ReminderService must be configured before use.")
        return self._application, self._teams, self._send_message

    def next_identifier(self) -> str:
        self._sequence += 1
        return f"{int(self.now()) % 100000:05x}{self._sequence:04x}"

    def schedule(
        self,
        callback: Callable[[], Awaitable[None]],
        delay: float,
    ) -> Callable[[], None]:
        return self._schedule(f"scheduled-{self._sequence}", callback, delay)

    def schedule_for(
        self,
        identifier: str,
        callback: Callable[[], Awaitable[None]],
        delay: float,
    ) -> Callable[[], None]:
        return self._schedule(identifier, callback, delay)

    def _schedule(
        self,
        key: str,
        callback: Callable[[], Awaitable[None]],
        delay: float,
    ) -> Callable[[], None]:
        if self._closed:
            raise RuntimeError("Cannot schedule work after ReminderService.close().")

        async def run_callback() -> None:
            try:
                await callback()
            finally:
                self._scheduled.pop(key, None)

        if self.schedule_override is not None:
            cancel = self.schedule_override(run_callback, delay)

            def cancel_override() -> None:
                cancel()
                self._scheduled.pop(key, None)

            self._scheduled[key] = (cancel_override, None)
            return cancel_override

        async def run_scheduled_callback() -> None:
            await asyncio.sleep(delay)
            await run_callback()

        task = asyncio.create_task(run_scheduled_callback())

        def cancel_task() -> None:
            task.cancel()
            self._scheduled.pop(key, None)

        self._scheduled[key] = (cancel_task, task)
        task.add_done_callback(lambda _task: self._scheduled.pop(key, None))
        return cancel_task

    def _cancel_scheduled(self, identifier: str) -> None:
        scheduled = self._scheduled.pop(identifier, None)
        if scheduled is not None:
            scheduled[0]()

    def _create_scheduled_reminder(
        self,
        context: TurnContext,
        text: str,
        delay: int,
        target: ChannelAccount | None,
    ) -> Reminder:
        activity = context.activity
        sender = activity.from_property or ChannelAccount()
        recipient = target or sender

        conversation = copy.deepcopy(Conversation.from_turn_context(context))
        reference = conversation.conversation_reference
        if reference.conversation.id:
            reference.conversation.id = reference.conversation.id.split(";")[0]
        reference.user = ChannelAccount(
            id=recipient.id or "",
            name=recipient.name or ("User" if target else "You"),
        )

        reminder = Reminder(
            identifier=self.next_identifier(),
            conversation=conversation,
            adapter=context.adapter,
            target_id=recipient.id or "",
            target_name=recipient.name or ("User" if target else "You"),
            creator_id=sender.id or "",
            creator_name=sender.name or "You",
            text=text,
            due_time=self.now() + delay,
        )
        self.reminders[reminder.identifier] = reminder
        self.schedule_for(
            reminder.identifier,
            lambda: self.deliver_reminder(reminder),
            delay,
        )
        return reminder

    async def create_reminder(self, context: TurnContext, command: str) -> None:
        activity = context.activity
        mentions = activity.get_mentions()
        bot_id = activity.recipient.id if activity.recipient else None
        target_mention = next(
            (
                mention
                for mention in mentions
                if mention.mentioned and mention.mentioned.id != bot_id
            ),
            None,
        )
        parsed = parse_reminder(
            command, target_mention.text if target_mention else None
        )
        if parsed is None:
            _, teams, send_message = self._runtime()
            await send_message(
                context,
                teams,
                text=(
                    "Could not parse time. Use `remind me in 5 minutes`.\n\n"
                    "Use `reminder-help` for usage examples."
                ),
            )
            return

        target = (
            target_mention.mentioned
            if target_mention and not parsed.for_self
            else None
        )
        if sender_id(activity) is None:
            _, teams, send_message = self._runtime()
            await send_message(context, teams, text="Could not determine your user ID.")
            return

        reminder = self._create_scheduled_reminder(
            context, parsed.text, parsed.delay, target
        )
        _, teams, send_message = self._runtime()
        try:
            await send_message(
                context,
                teams,
                card=build_confirmation_card(reminder, parsed.delay),
            )
        except Exception:
            self.reminders.pop(reminder.identifier, None)
            self._cancel_scheduled(reminder.identifier)
            raise

    async def list_reminders(self, context: TurnContext) -> None:
        _, teams, send_message = self._runtime()
        user_id = sender_id(context.activity)
        own_reminders = sorted(
            (
                reminder
                for reminder in self.reminders.values()
                if reminder.target_id == user_id or reminder.creator_id == user_id
            ),
            key=lambda reminder: reminder.due_time,
        )
        if not own_reminders:
            await send_message(
                context,
                teams,
                text="You have no active reminders.",
                suggested_actions=_commands(
                    user_id,
                    [
                        ("Remind me in 5 minutes test", "remind me in 5 minutes test"),
                        ("Remind me in 1 hour meeting", "remind me in 1 hour meeting"),
                        ("Show help", "reminder-help"),
                    ],
                ),
            )
            return

        lines = []
        for reminder in own_reminders:
            recipient_name = (
                "yourself"
                if reminder.creator_id == reminder.target_id
                else reminder.target_name
            )
            remaining = reminder.due_time - self.now()
            due = f"in {self._format_span(remaining)}" if remaining > 0 else "overdue"
            lines.append(
                f'- **{reminder.identifier}**: "{reminder.text}" '
                f"for {recipient_name} ({due})"
            )
        await send_message(
            context,
            teams,
            text=(
                "**Your Active Reminders:**\n\n"
                + "\n".join(lines)
                + "\n\nUse `cancel-reminder [id]` to cancel a reminder."
            ),
        )

    async def cancel_reminder(
        self,
        context: TurnContext,
        identifier: str,
        *,
        card_action: bool = False,
    ) -> str:
        reminder = self.reminders.get(identifier)
        user_id = sender_id(context.activity)
        if reminder is None:
            if card_action:
                return "Reminder not found or already completed."
            if not identifier:
                return (
                    "Please specify a reminder ID. Use `my-reminders` to see "
                    "your active reminders."
                )
            return f"Reminder **{identifier}** not found or already completed."
        if user_id not in (reminder.creator_id, reminder.target_id):
            return "You can only cancel reminders you created or are assigned to you."

        self._cancel_scheduled(identifier)
        self.reminders.pop(identifier, None)
        if card_action:
            return "Reminder cancelled!"
        return f"Reminder **{identifier}** has been cancelled."

    async def dismiss_reminder(self, context: TurnContext, identifier: str) -> str:
        reminder = self.reminders.get(identifier)
        if reminder is None:
            return "Reminder dismissed!"
        user_id = sender_id(context.activity)
        if user_id not in (reminder.creator_id, reminder.target_id):
            return "You can only dismiss reminders you created or are assigned to you."
        self._cancel_scheduled(identifier)
        self.reminders.pop(identifier, None)
        return "Reminder dismissed!"

    async def snooze_reminder(
        self,
        context: TurnContext,
        action_data: dict[str, object] | None,
    ) -> AdaptiveCardActionMessageResponse:
        raw_minutes = action_data.get("snoozeMinutes") if action_data else None
        if raw_minutes is None:
            raw_minutes = 5
        if isinstance(raw_minutes, str) and re.fullmatch(r"\d+", raw_minutes.strip()):
            raw_minutes = int(raw_minutes)
        if type(raw_minutes) is not int or not 1 <= raw_minutes <= MAX_SNOOZE_MINUTES:
            return AdaptiveCardActionMessageResponse(value="Invalid snooze duration.")

        original_identifier = (
            action_data.get("reminderId") if action_data else None
        )
        if isinstance(original_identifier, str):
            original = self.reminders.get(original_identifier)
            if original is None:
                return AdaptiveCardActionMessageResponse(
                    value="Reminder not found or already completed."
                )
            user_id = sender_id(context.activity)
            if user_id not in (original.creator_id, original.target_id):
                return AdaptiveCardActionMessageResponse(
                    value="You can only snooze reminders you created or are assigned to you."
                )

        text = action_data.get("reminderText") if action_data else None
        reminder = self._create_scheduled_reminder(
            context,
            text if isinstance(text, str) and text else "Snoozed reminder",
            raw_minutes * 60,
            context.activity.from_property,
        )
        _, teams, send_message = self._runtime()
        try:
            await send_message(
                context,
                teams,
                text=f"Snoozed for {raw_minutes} minutes",
                card=build_snooze_confirmation_card(reminder),
            )
        except Exception:
            self.reminders.pop(reminder.identifier, None)
            self._cancel_scheduled(reminder.identifier)
            raise

        if isinstance(original_identifier, str):
            self._cancel_scheduled(original_identifier)
            self.reminders.pop(original_identifier, None)
        return AdaptiveCardActionMessageResponse(
            value=f"Snoozed for {raw_minutes} minutes!"
        )

    async def deliver_reminder(self, reminder: Reminder) -> None:
        if reminder.identifier not in self.reminders:
            return

        application, teams, send_message = self._runtime()

        async def continue_delivery(
            context: TurnContext, _state: TurnState
        ) -> None:
            await send_message(
                context,
                teams,
                card=build_delivery_card(reminder),
            )

        try:
            await application.proactive.continue_conversation(
                reminder.adapter,
                reminder.conversation,
                continue_delivery,
            )
        except Exception:
            LOGGER.exception("Failed to deliver reminder %s", reminder.identifier)
            self.reminders.pop(reminder.identifier, None)
            self._cancel_scheduled(reminder.identifier)

    @staticmethod
    def _format_span(seconds: float) -> str:
        total = round(seconds)
        if total >= 3600:
            return f"{total // 3600}h {(total % 3600) // 60}m"
        if total >= 60:
            return f"{total // 60}m {total % 60}s"
        return f"{total}s"

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True

        scheduled = tuple(self._scheduled.values())
        self._scheduled.clear()
        tasks = []
        for cancel, task in scheduled:
            cancel()
            if task is not None:
                tasks.append(task)
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self.reminders.clear()
