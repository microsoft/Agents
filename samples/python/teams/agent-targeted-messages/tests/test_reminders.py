# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Supplementary parser and reminder-creation rollback tests."""

import unittest
from unittest.mock import AsyncMock

from microsoft_agents.activity import Activity, ResourceResponse
from microsoft_agents.hosting.aiohttp import CloudAdapter
from microsoft_agents.hosting.core import TurnContext

from src.agent import create_agent
from src.reminder_formatting import format_time_span
from src.reminders import ReminderService, parse_reminder


class ReminderParsingTests(unittest.TestCase):
    def test_time_span_formatting(self):
        for seconds, expected in ((30, "30s"), (65, "1m 5s"), (3660, "1h 1m")):
            with self.subTest(seconds=seconds):
                self.assertEqual(format_time_span(seconds), expected)

    def test_supported_time_units(self):
        examples = (
            ("30 seconds", 30),
            ("30 secs", 30),
            ("30s", 30),
            ("5 minutes", 300),
            ("5 mins", 300),
            ("5m", 300),
            ("2 hours", 7200),
            ("2 hrs", 7200),
            ("2h", 7200),
        )

        for expression, expected_delay in examples:
            with self.subTest(expression=expression):
                result = parse_reminder(
                    f"remind me in {expression} to check email",
                    None,
                )
                self.assertIsNotNone(result)
                self.assertEqual(result.delay, expected_delay)
                self.assertEqual(result.text, "check email")

    def test_mentioned_recipient_is_removed_from_reminder_text(self):
        result = parse_reminder(
            "remind <at>Bob</at> in 5 minutes review PR",
            "<at>Bob</at>",
        )

        self.assertIsNotNone(result)
        self.assertFalse(result.for_self)
        self.assertEqual(result.delay, 300)
        self.assertEqual(result.text, "review PR")


class ReminderCreationRollbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_confirmation_cancels_new_reminder_and_timer(self):
        scheduled = []

        def schedule(callback, delay):
            entry = {"callback": callback, "delay": delay, "cancelled": False}
            scheduled.append(entry)

            def cancel():
                entry["cancelled"] = True

            return cancel

        class OfflineTokenProvider:
            async def get_access_token(self, *_args, **_kwargs):
                raise AssertionError("Unexpected credential request")

        class OfflineConnections:
            def get_token_provider(self, *_args, **_kwargs):
                return OfflineTokenProvider()

        connections = OfflineConnections()
        adapter = CloudAdapter(connection_manager=connections)
        adapter.send_activities = AsyncMock(return_value=[ResourceResponse(id="sent")])
        service = ReminderService(schedule=schedule)
        application = create_agent({}, connections, reminders=service)

        async def dispatch(text):
            activity = Activity.model_validate(
                {
                    "type": "message",
                    "id": "message-1",
                    "channelId": "msteams",
                    "serviceUrl": "https://example.invalid",
                    "conversation": {
                        "id": "chat-1",
                        "conversationType": "groupChat",
                        "isGroup": True,
                    },
                    "from": {"id": "user-1", "name": "Alice"},
                    "recipient": {"id": "agent-1"},
                    "text": text,
                }
            )
            context = TurnContext(
                adapter,
                activity,
                identity=adapter.create_claims_identity(
                    "11111111-1111-4111-8111-111111111111"
                ),
            )
            try:
                await application.on_turn(context)
            finally:
                await context._aclose()

        try:
            await dispatch("remind me in 1 hour existing")
            adapter.send_activities.side_effect = RuntimeError("confirmation failed")
            with self.assertRaisesRegex(RuntimeError, "confirmation failed"):
                await dispatch("remind me in 5 minutes not confirmed")

            self.assertEqual(len(scheduled), 2)
            self.assertFalse(scheduled[0]["cancelled"])
            self.assertTrue(scheduled[1]["cancelled"])
            self.assertEqual(scheduled[1]["delay"], 300)
            self.assertEqual([item.text for item in service.reminders.values()], ["existing"])
            self.assertEqual(len(service._scheduled), 1)

            adapter.send_activities.side_effect = None
            adapter.send_activities.reset_mock()
            await scheduled[1]["callback"]()
            adapter.send_activities.assert_not_awaited()
        finally:
            await service.close()
