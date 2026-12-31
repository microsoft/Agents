# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Supplementary checks for card details and mention-style dispatch."""

import unittest

from microsoft_agents.activity import Activity, ResourceResponse
from microsoft_agents.hosting.aiohttp import CloudAdapter
from microsoft_agents.hosting.core import TurnContext

from src.agent import create_agent
from src.cards import create_card_actions_card, create_toggle_visibility_card


class OfflineTokenProvider:
    async def get_access_token(self, *_args, **_kwargs):
        raise AssertionError("Card dispatch must not request credentials.")


class OfflineConnections:
    def get_token_provider(self, *_args, **_kwargs):
        return OfflineTokenProvider()


class MemoryAdapter(CloudAdapter):
    def __init__(self):
        super().__init__(connection_manager=OfflineConnections())
        self.sent = []

    async def send_activities(self, _context, activities):
        self.sent.extend(
            activity.model_dump(mode="json", by_alias=True, exclude_none=True)
            for activity in activities
        )
        return [ResourceResponse(id=str(index)) for index, _ in enumerate(activities)]


class CardSupplementaryTests(unittest.IsolatedAsyncioTestCase):
    def test_action_card_preserves_url_and_required_name_field(self):
        card = create_card_actions_card()
        self.assertEqual(card["actions"][0]["url"], "https://adaptivecards.io")
        name_form = card["actions"][1]["card"]
        self.assertEqual(name_form["body"][0]["isRequired"], True)
        self.assertEqual(name_form["body"][0]["errorMessage"], "Name is required")

    def test_visibility_card_preserves_title_and_greeting(self):
        card = create_toggle_visibility_card()
        self.assertEqual(card["body"][0]["text"], "Click to show or hide the message")
        self.assertEqual(card["body"][1]["text"], "**Hello World!**")
        self.assertEqual(card["actions"][0]["title"], "Click me!")

    async def test_mention_text_dispatches_card_actions(self):
        connections = OfflineConnections()
        agent = create_agent({}, connections)
        adapter = MemoryAdapter()
        activity = Activity.model_validate(
            {
                "type": "message",
                "channelId": "msteams",
                "serviceUrl": "https://example.invalid",
                "conversation": {"id": "conversation-1", "conversationType": "personal"},
                "from": {"id": "user-1", "name": "Alice"},
                "recipient": {"id": "agent-1", "name": "Agent Cards"},
                "text": "<at>Agent Cards</at> card actions",
                "entities": [
                    {
                        "type": "mention",
                        "mentioned": {"id": "agent-1", "name": "Agent Cards"},
                        "text": "<at>Agent Cards</at>",
                    }
                ],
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
            await agent.on_turn(context)
            self.assertEqual(
                adapter.sent[0]["attachments"][0]["content"]["body"][0]["text"],
                "Adaptive Card Actions",
            )
        finally:
            await context._aclose()
