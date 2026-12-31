# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Targeted reminders retain ownership, cancellation and proactive delivery."""

import asyncio
import json
import unittest
from unittest.mock import AsyncMock

from harness import (
    APPLICATION_ADAPTERS,
    HostingContracts,
    SYNTHETIC_AUTH,
    close_application,
    dispatch,
    invoke_response,
    sample_application,
)


GROUP = {"id": "chat-1;messageid=123", "isGroup": True, "conversationType": "groupChat"}


class TimerDriver:
    def __init__(self):
        self.timers = []

    def schedule(self, callback, seconds):
        timer = {"run": callback, "seconds": seconds, "cancelled": False}
        self.timers.append(timer)

        def cancel():
            timer["cancelled"] = True

        return cancel


def reminder_id(sent):
    return sent[0]["attachments"][0]["content"]["actions"][0]["data"]["reminderId"]


class TargetedContracts(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.driver = TimerDriver()
        self.reaction = AsyncMock()
        self.app = sample_application({
            "now": lambda: 1000, "schedule": self.driver.schedule, "reaction": self.reaction,
        })

    async def asyncTearDown(self):
        await close_application(self.app)

    def assert_private(self, activity, recipient):
        self.assertEqual(activity["recipient"]["id"], recipient)
        self.assertTrue(any(
            entity.get("type") == "activityTreatment" and entity.get("treatment") == "targeted"
            for entity in activity.get("entities", [])
        ))

    async def test_reminder_description_preserves_later_time_expressions(self):
        sent = await dispatch(self.app, {
            "text": "remind me in 5 minutes to leave in 10 minutes",
        })
        self.assertIn("leave in 10 minutes", json.dumps(sent))
        self.assertEqual(self.driver.timers[0]["seconds"], 300)

    async def test_reminder_delay_is_positive_and_at_most_thirty_days(self):
        for duration in ("0s", "2592001s"):
            with self.subTest(duration=duration):
                sent = await dispatch(self.app, {
                    "text": f"remind me in {duration} rejected",
                })
                self.assertFalse(any(item.get("attachments") for item in sent))
                self.assertEqual(self.driver.timers, [])
        await dispatch(self.app, {"text": "remind me in 2592000s supported maximum"})
        self.assertEqual(self.driver.timers[0]["seconds"], 2592000)

    async def test_snooze_uses_the_same_positive_thirty_day_limit(self):
        for minutes in (0, -1, 43201, True, "9" * 5000):
            with self.subTest(minutes=minutes):
                try:
                    sent = await dispatch(self.app, {
                        "type": "invoke", "name": "adaptiveCard/action",
                        "value": {"action": {
                            "type": "Action.Execute", "verb": "snooze_reminder",
                            "data": {
                                "action": "snooze_reminder",
                                "snoozeMinutes": minutes,
                                "reminderText": "invalid",
                            },
                        }},
                    })
                except ValueError as error:
                    self.fail(f"Invalid snooze duration escaped SDK dispatch: {error}")
                self.assertIn("Invalid snooze duration", json.dumps(invoke_response(sent)))
                self.assertEqual(self.driver.timers, [])
        await dispatch(self.app, {
            "type": "invoke", "name": "adaptiveCard/action",
            "value": {"action": {
                "type": "Action.Execute", "verb": "snooze_reminder",
                "data": {
                    "action": "snooze_reminder",
                    "snoozeMinutes": 43200,
                    "reminderText": "maximum",
                },
            }},
        })
        self.assertEqual(self.driver.timers[0]["seconds"], 2592000)

    async def test_failed_snooze_confirmation_leaves_no_active_reminder(self):
        adapter = APPLICATION_ADAPTERS[self.app]
        original_send = adapter.send_activities
        adapter.send_activities = AsyncMock(side_effect=RuntimeError("confirmation failed"))
        try:
            with self.assertRaises(RuntimeError):
                await dispatch(self.app, {
                    "type": "invoke", "name": "adaptiveCard/action",
                    "value": {"action": {
                        "type": "Action.Execute", "verb": "snooze_reminder",
                        "data": {
                            "action": "snooze_reminder",
                            "snoozeMinutes": 5,
                            "reminderText": "not confirmed",
                        },
                    }},
                })
        finally:
            adapter.send_activities = original_send
        self.assertTrue(all(timer["cancelled"] for timer in self.driver.timers))
        listed = await dispatch(self.app, {"text": "my-reminders"})
        self.assertEqual(listed[0]["text"], "You have no active reminders.")

    async def test_cancelled_confirmations_roll_back_only_the_new_reminder(self):
        for operation in ("create", "snooze"):
            with self.subTest(operation=operation):
                driver = TimerDriver()
                app = sample_application({"schedule": driver.schedule})
                adapter = APPLICATION_ADAPTERS[app]
                original_send = adapter.send_activities
                confirmation_started = asyncio.Event()
                request = None

                async def blocked_confirmation(_context, _activities):
                    confirmation_started.set()
                    await asyncio.Event().wait()

                try:
                    await dispatch(app, {"text": "remind me in 1h existing"})
                    adapter.send_activities = blocked_confirmation
                    payload = {"text": "remind me in 5m cancelled confirmation"}
                    if operation == "snooze":
                        payload = {
                            "type": "invoke", "name": "adaptiveCard/action",
                            "value": {"action": {
                                "type": "Action.Execute", "verb": "snooze_reminder",
                                "data": {
                                    "snoozeMinutes": 5,
                                    "reminderText": "cancelled confirmation",
                                },
                            }},
                        }
                    request = asyncio.create_task(dispatch(app, payload))
                    await asyncio.wait_for(confirmation_started.wait(), timeout=5)
                    request.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await request
                    adapter.send_activities = original_send
                    self.assertEqual(len(driver.timers), 2)
                    self.assertTrue(driver.timers[1]["cancelled"])
                    self.assertFalse(driver.timers[0]["cancelled"])
                    listed = await dispatch(app, {"text": "my-reminders"})
                    self.assertIn("existing", listed[0]["text"])
                    self.assertNotIn("cancelled confirmation", listed[0]["text"])
                finally:
                    adapter.send_activities = original_send
                    if request is not None:
                        request.cancel()
                        await asyncio.gather(request, return_exceptions=True)
                    await close_application(app)

    async def test_failed_delivery_is_logged_and_is_not_silently_retried(self):
        await dispatch(self.app, {"text": "remind me in 1s one-shot delivery"})
        adapter = APPLICATION_ADAPTERS[self.app]
        original_send = adapter.send_activities
        adapter.send_activities = AsyncMock(side_effect=RuntimeError("delivery failed"))
        try:
            with self.assertLogs(level="ERROR") as observed:
                await self.driver.timers[0]["run"]()
        finally:
            adapter.send_activities = original_send
        self.assertTrue(any(record.exc_info for record in observed.records))
        self.assertEqual(len(self.driver.timers), 1)
        listed = await dispatch(self.app, {"text": "my-reminders"})
        self.assertEqual(listed[0]["text"], "You have no active reminders.")

    async def test_completed_delivery_is_not_reported_as_an_active_reminder(self):
        await dispatch(self.app, {"text": "remind me in 1s completed delivery"})
        await self.driver.timers[0]["run"]()
        listed = await dispatch(self.app, {"text": "my-reminders"})
        self.assertEqual(listed[0]["text"], "You have no active reminders.")

    async def test_reaction_failures_send_an_explanatory_response(self):
        self.reaction.side_effect = RuntimeError("reaction rejected")
        for command, operation in (("add-reaction like", "add"), ("remove-reaction heart", "remove")):
            with self.subTest(operation=operation):
                try:
                    sent = await dispatch(self.app, {"text": command})
                except RuntimeError as error:
                    self.fail(f"Reaction failure escaped SDK dispatch: {error}")
                text = " ".join(item.get("text", "") for item in sent).lower()
                self.assertIn("reaction", text)
                self.assertRegex(text, r"fail|could not|unable")

    async def test_native_scheduler_delivers_and_shutdown_cancels_pending_work(self):
        app = sample_application()
        adapter = APPLICATION_ADAPTERS[app]
        delivered = asyncio.Event()
        original_send = adapter.send_activities

        async def observe(context, activities):
            responses = await original_send(context, activities)
            if "native delivery" in json.dumps(adapter.sent):
                delivered.set()
            return responses

        try:
            await dispatch(app, {"text": "remind me in 2s native delivery"})
            adapter.send_activities = observe
            adapter.sent = []
            await asyncio.wait_for(delivered.wait(), timeout=10)
            self.assertIn("native delivery", json.dumps(adapter.sent))
            before = set(asyncio.all_tasks())
            await dispatch(app, {"text": "remind me in 60s cancel at shutdown"})
            pending = set(asyncio.all_tasks()) - before
            self.assertTrue(pending)
            await close_application(app)
            self.assertTrue(all(task.done() for task in pending))
        finally:
            await close_application(app)

    async def test_shutdown_awaits_cleanup_after_public_native_cancellation(self):
        from microsoft_agents.activity import load_configuration_from_env
        from microsoft_agents.authentication.msal import MsalConnectionManager

        app_id = SYNTHETIC_AUTH["CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID"]
        configuration = load_configuration_from_env({
            **SYNTHETIC_AUTH,
            "CONNECTIONSMAP__DEFAULT__AUDIENCE": app_id,
            "CONNECTIONSMAP__DEFAULT__SERVICEURL": "*",
            "CONNECTIONSMAP__DEFAULT__CONNECTION": "SERVICE_CONNECTION",
        })
        connections = MsalConnectionManager(**configuration)
        connections.get_default_connection().get_access_token = AsyncMock(return_value="offline-token")
        app = sample_application(configuration=configuration, connection_manager=connections)
        adapter = APPLICATION_ADAPTERS[app]
        original_send = adapter.send_activities
        delivery_started = asyncio.Event()
        cleanup_started = asyncio.Event()
        cleanup_finished = asyncio.Event()
        release_cleanup = asyncio.Event()
        close_entered = asyncio.Event()
        closing = None
        owned_tasks = set()
        recipient = {"id": "28:" + app_id}

        async def blocked_delivery(context, activities):
            for activity in activities:
                attachments = activity.attachments or []
                if attachments and attachments[0].content["body"][0].get("text") == "Reminder":
                    delivery_started.set()
                    try:
                        await asyncio.Event().wait()
                    finally:
                        cleanup_started.set()
                        await release_cleanup.wait()
                        cleanup_finished.set()
            return await original_send(context, activities)

        async def close():
            close_entered.set()
            await close_application(app)

        try:
            adapter.send_activities = blocked_delivery
            before = set(asyncio.all_tasks())
            sent = await dispatch(app, {
                "text": "remind me in 1s cleanup lifecycle", "recipient": recipient,
            })
            owned_tasks = set(asyncio.all_tasks()) - before
            self.assertTrue(owned_tasks)
            identifier = reminder_id(sent)
            await asyncio.wait_for(delivery_started.wait(), timeout=5)
            await dispatch(app, {
                "text": "cancel-reminder " + identifier, "recipient": recipient,
            })
            await asyncio.wait_for(cleanup_started.wait(), timeout=5)
            closing = asyncio.create_task(close())
            await close_entered.wait()
            self.assertFalse(closing.done(), "Shutdown returned before cancelled delivery cleanup")
            self.assertFalse(cleanup_finished.is_set())
            release_cleanup.set()
            await asyncio.wait_for(asyncio.shield(closing), timeout=5)
            self.assertTrue(cleanup_finished.is_set())
            self.assertTrue(all(task.done() for task in owned_tasks))
        finally:
            release_cleanup.set()
            await asyncio.gather(
                *owned_tasks,
                *((closing,) if closing is not None else ()),
                return_exceptions=True,
            )
            await close_application(app)

    async def test_delivered_card_dismissal_acknowledges_without_rescheduling(self):
        await dispatch(self.app, {"text": "remind me in 1s delivered card"})
        await self.driver.timers[0]["run"]()
        adapter = APPLICATION_ADAPTERS[self.app]
        identifier = adapter.sent[-1]["attachments"][0]["content"]["actions"][0]["data"]["reminderId"]
        sent = await dispatch(self.app, {
            "type": "invoke", "name": "adaptiveCard/action",
            "value": {"action": {
                "type": "Action.Execute", "verb": "dismiss_reminder",
                "data": {"reminderId": identifier},
            }},
        })
        self.assertIn("Reminder dismissed", json.dumps(invoke_response(sent)))
        self.assertEqual(len(self.driver.timers), 1)

    async def test_delivered_card_snooze_preserves_recipient_ownership_and_privacy(self):
        await dispatch(self.app, {
            "conversation": GROUP,
            "text": "remind <at>Bob</at> in 1s review",
            "entities": [{
                "type": "mention", "text": "<at>Bob</at>",
                "mentioned": {"id": "user-2", "name": "Bob"},
            }],
        })
        await self.driver.timers[0]["run"]()
        adapter = APPLICATION_ADAPTERS[self.app]
        actions = adapter.sent[-1]["attachments"][0]["content"]["actions"]
        snooze = next(action for action in actions if action["verb"] == "snooze_reminder")
        sent = await dispatch(self.app, {
            "type": "invoke", "name": "adaptiveCard/action", "conversation": GROUP,
            "from": {"id": "user-2", "name": "Bob"},
            "value": {"action": {
                "type": "Action.Execute", "verb": "snooze_reminder", "data": snooze["data"],
            }},
        })
        self.assertEqual(invoke_response(sent)["status"], 200)
        confirmation = next(item for item in sent if item.get("attachments"))
        self.assert_private(confirmation, "user-2")
        self.assertEqual(self.driver.timers[1]["seconds"], 300)
        await self.driver.timers[1]["run"]()
        self.assert_private(adapter.sent[-1], "user-2")

    async def test_personal_reminder_confirms_and_delivers_without_targeting(self):
        sent = await dispatch(self.app, {
            "text": "remind me in 2 mins to review PR",
            "conversation": {"id": "personal-chat", "isGroup": False, "conversationType": "personal"},
        })
        self.assertFalse(any(e.get("treatment") == "targeted" for e in sent[0].get("entities", [])))
        await self.driver.timers[0]["run"]()
        adapter = APPLICATION_ADAPTERS[self.app]
        self.assertFalse(any(e.get("treatment") == "targeted" for e in adapter.sent[-1].get("entities", [])))

    async def test_mentioned_reminder_confirms_privately_and_delivers_to_recipient(self):
        sent = await dispatch(self.app, {
            "conversation": GROUP,
            "text": "<at>Agent</at> remind <at>Bob</at> in 2 mins to review PR",
            "entities": [
                {"type": "mention", "text": "<at>Agent</at>", "mentioned": {"id": "agent-1"}},
                {"type": "mention", "text": "<at>Bob</at>", "mentioned": {"id": "user-2", "name": "Bob"}},
            ],
        })
        self.assert_private(sent[0], "user-1")
        self.assertEqual(self.driver.timers[0]["seconds"], 120)
        await self.driver.timers[0]["run"]()
        adapter = APPLICATION_ADAPTERS[self.app]
        self.assertEqual(len(adapter.continued), 1)
        self.assertEqual(adapter.continued[0]["activity"]["conversation"]["id"], "chat-1")
        self.assert_private(adapter.sent[-1], "user-2")

    async def test_listing_and_cancel_enforce_ownership(self):
        created = await dispatch(self.app, {"text": "remind me in 1 hour meeting", "conversation": GROUP})
        identifier = reminder_id(created)
        outsider = {"id": "user-3", "name": "Charlie"}
        hidden = await dispatch(self.app, {"text": "my-reminders", "from": outsider, "conversation": GROUP})
        self.assertEqual(hidden[0]["text"], "You have no active reminders.")
        denied = await dispatch(self.app, {
            "text": f"cancel-reminder {identifier}", "from": outsider, "conversation": GROUP,
        })
        self.assertIn("only cancel reminders", denied[0]["text"])
        self.assertFalse(self.driver.timers[0]["cancelled"])
        await dispatch(self.app, {"text": f"cancel-reminder {identifier}", "conversation": GROUP})
        self.assertTrue(self.driver.timers[0]["cancelled"])

    async def test_suggested_actions_acknowledge_and_share_command_routing(self):
        for command in ("help", "remind me in 1s test", "my-reminders", "custom-command", None):
            sent = await dispatch(self.app, {
                "type": "invoke", "name": "suggestedActions/submit",
                "conversation": GROUP, "value": {"command": command},
            })
            self.assertEqual(invoke_response(sent)["status"], 200)
            if command == "custom-command":
                self.assertIn("Executing: custom-command", [item.get("text") for item in sent])
        self.assertEqual(self.driver.timers[0]["seconds"], 1)

    async def test_reaction_id_precedence(self):
        await dispatch(self.app, {"text": '<quoted messageId="quoted-1"/> add-reaction like', "replyToId": "reply-1"})
        await dispatch(self.app, {"text": "remove-reaction heart", "replyToId": "reply-1"})
        await dispatch(self.app, {"text": "add-reaction launch"})
        observed = [call.args[1:] for call in self.reaction.await_args_list]
        self.assertEqual(observed, [
            ("add", "quoted-1", "like"), ("delete", "reply-1", "heart"),
            ("add", "incoming-activity", "launch"),
        ])

    async def test_default_reaction_transport_uses_the_teams_client(self):
        from microsoft_teams.api import ApiClient

        app = sample_application({"schedule": TimerDriver().schedule})
        client = ApiClient("https://example.invalid")
        client.reactions.add = AsyncMock()
        client.reactions.delete = AsyncMock()
        try:
            await dispatch(app, {"text": "add-reaction like", "conversation": GROUP}, teams_client=client)
            client.reactions.add.assert_awaited_once_with(GROUP["id"], "incoming-activity", "like")
            await dispatch(app, {
                "text": "remove-reaction heart", "conversation": GROUP, "replyToId": "reply-1",
            }, teams_client=client)
            client.reactions.delete.assert_awaited_once_with(GROUP["id"], "reply-1", "heart")
        finally:
            await close_application(app)

    async def test_slash_reactions_are_blocked_and_prompt_preview_is_preserved(self):
        sent = await dispatch(self.app, {
            "text": "add-reaction like", "conversation": GROUP,
            "recipient": {"id": "agent-1", "isTargeted": True},
        })
        self.reaction.assert_not_awaited()
        self.assertIn("cannot be added via slash", sent[0]["text"])
        self.assert_private(sent[0], "user-1")
        self.assertTrue(any(
            entity.get("type") == "targetedMessageInfo"
            and entity.get("messageId") == "incoming-activity"
            for entity in sent[0].get("entities", [])
        ))

    async def test_help_and_fallback_keep_suggestions_and_ai_metadata(self):
        help_messages = await dispatch(self.app, {"text": "reminder-help", "conversation": GROUP})
        self.assert_private(help_messages[0], "user-1")
        self.assertRegex(help_messages[0]["text"], r"(?s)remind @John.*my-reminders.*add-reaction")
        self.assertTrue(help_messages[0]["suggestedActions"]["actions"])
        fallback = await dispatch(self.app, {"text": "hello", "conversation": GROUP})
        self.assertTrue(fallback[0]["suggestedActions"]["actions"])
        self.assertTrue(any(
            "AIGeneratedContent" in entity.get("additionalType", [])
            for entity in fallback[0].get("entities", [])
        ))

    async def test_card_cancel_dismiss_and_snooze_acknowledge(self):
        created = await dispatch(self.app, {"text": "remind me in 1h test", "conversation": GROUP})
        identifier = reminder_id(created)
        for verb, data in (
            ("cancel_reminder", {"reminderId": identifier}),
            ("snooze_reminder", {"reminderText": "test", "snoozeMinutes": 5}),
        ):
            sent = await dispatch(self.app, {
                "type": "invoke", "name": "adaptiveCard/action", "conversation": GROUP,
                "value": {"action": {
                    "type": "Action.Execute", "verb": verb, "data": {"action": verb, **data},
                }},
            })
            self.assertEqual(invoke_response(sent)["status"], 200)
        self.assertTrue(self.driver.timers[0]["cancelled"])
        self.assertEqual(self.driver.timers[-1]["seconds"], 300)
        confirmation = next(item for item in sent if item.get("attachments"))
        snoozed_id = reminder_id([confirmation])
        dismissed = await dispatch(self.app, {
            "type": "invoke", "name": "adaptiveCard/action", "conversation": GROUP,
            "value": {"action": {
                "type": "Action.Execute", "verb": "dismiss_reminder",
                "data": {"action": "dismiss_reminder", "reminderId": snoozed_id},
            }},
        })
        self.assertEqual(invoke_response(dismissed)["status"], 200)
        self.assertTrue(self.driver.timers[-1]["cancelled"])

    async def test_reaction_events_preserve_added_and_removed_behavior(self):
        added = await dispatch(self.app, {
            "from": {"id": "user-2", "name": "Ada"},
            "type": "messageReaction", "reactionsAdded": [{
                "type": "like", "user": {"displayName": "Ada"},
            }],
        })
        self.assertTrue(any("like" in item.get("text", "") for item in added))
        self.assertTrue(any("Ada" in item.get("text", "") for item in added))
        removed = await dispatch(self.app, {
            "from": {"id": "user-2", "name": "Ada"},
            "type": "messageReaction", "reactionsRemoved": [{
                "type": "heart", "user": {"displayName": "Ada"},
            }],
        })
        # Python's pinned source acknowledges removals; retain its explicit behavior.
        self.assertTrue(any("removed" in item.get("text", "") and "heart" in item.get("text", "") for item in removed))
        self.assertTrue(any("Ada" in item.get("text", "") for item in removed))

    async def test_invalid_times_and_shutdown_do_not_leave_timers(self):
        for text in (
            "remind me in -1s invalid",
            "remind me in 999999999999999999999h overflow",
            "remind me in " + "9" * 5000 + "h overflow",
        ):
            await dispatch(self.app, {"text": text, "conversation": GROUP})
        self.assertEqual(self.driver.timers, [])
        await dispatch(self.app, {"text": "remind me in 1h cleanup", "conversation": GROUP})
        await close_application(self.app)
        self.assertTrue(all(timer["cancelled"] for timer in self.driver.timers))

    async def test_application_instances_do_not_share_reminders(self):
        await dispatch(self.app, {"text": "remind me in 1h private", "conversation": GROUP})
        other = sample_application({"schedule": TimerDriver().schedule})
        try:
            sent = await dispatch(other, {"text": "my-reminders", "conversation": GROUP})
            self.assertEqual(sent[0]["text"], "You have no active reminders.")
        finally:
            await close_application(other)
