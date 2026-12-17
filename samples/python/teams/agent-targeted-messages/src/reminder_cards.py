# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Adaptive Card payloads used by reminder operations."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .reminder_formatting import format_time_span

if TYPE_CHECKING:
    from .reminders import Reminder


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


def build_confirmation_card(reminder: Reminder, delay: int) -> dict[str, Any]:
    recipient_name = (
        "yourself"
        if reminder.creator_id == reminder.target_id
        else reminder.target_name
    )
    return _card(
        [
            {
                "type": "TextBlock",
                "text": "Reminder Set!",
                "weight": "Bolder",
                "size": "Medium",
                "color": "Good",
            },
            {
                "type": "FactSet",
                "facts": [
                    {"title": "Reminder:", "value": reminder.text},
                    {"title": "For:", "value": recipient_name},
                    {"title": "In:", "value": format_time_span(delay)},
                    {"title": "ID:", "value": reminder.identifier},
                ],
            },
            {
                "type": "TextBlock",
                "text": "This is a targeted message - only you can see this.",
                "size": "Small",
                "isSubtle": True,
                "wrap": True,
            },
        ],
        [
            _action(
                "Cancel Reminder",
                "cancel_reminder",
                {
                    "action": "cancel_reminder",
                    "reminderId": reminder.identifier,
                },
            )
        ],
    )


def build_delivery_card(reminder: Reminder) -> dict[str, Any]:
    return _card(
        [
            {
                "type": "TextBlock",
                "text": "Reminder",
                "weight": "Bolder",
                "size": "Large",
                "color": "Accent",
            },
            {
                "type": "TextBlock",
                "text": reminder.text,
                "wrap": True,
                "size": "Medium",
            },
            {
                "type": "TextBlock",
                "text": f"Set by {reminder.creator_name}",
                "size": "Small",
                "isSubtle": True,
            },
        ],
        [
            _action(
                "Dismiss",
                "dismiss_reminder",
                {"action": "dismiss_reminder", "reminderId": reminder.identifier},
            ),
            _action(
                "Snooze 5 min",
                "snooze_reminder",
                {
                    "action": "snooze_reminder",
                    "reminderId": reminder.identifier,
                    "reminderText": reminder.text,
                    "snoozeMinutes": "5",
                },
            ),
        ],
    )


def build_snooze_confirmation_card(
    reminder: Reminder, snooze_minutes: int
) -> dict[str, Any]:
    return _card(
        [
            {
                "type": "TextBlock",
                "text": "Snoozed!",
                "weight": "Bolder",
                "size": "Medium",
                "color": "Accent",
            },
            {"type": "TextBlock", "text": reminder.text, "wrap": True},
            {
                "type": "TextBlock",
                "text": f"Will remind you again in {snooze_minutes} minutes.",
                "size": "Small",
                "isSubtle": True,
            },
        ],
        [
            _action(
                "Cancel",
                "cancel_reminder",
                {
                    "action": "cancel_reminder",
                    "reminderId": reminder.identifier,
                },
            )
        ],
    )
