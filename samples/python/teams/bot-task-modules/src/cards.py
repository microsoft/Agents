# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Adaptive Card payloads used by the task-module agent."""

from microsoft_agents.activity import Attachment


def build_launcher_card() -> dict:
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "Task Module Invocation from Adaptive Card",
                "weight": "Bolder",
                "size": "Large",
            }
        ],
        "actions": [
            _launch_action("Adaptive Card", "adaptive_card"),
            _launch_action("Custom Form", "custom_form"),
            _launch_action("Multi-step Form", "multi_step_form"),
        ],
    }


def build_adaptive_input_card() -> dict:
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.0",
        "body": [
            {"type": "TextBlock", "text": "Enter Text Here", "weight": "Bolder"},
            {
                "type": "Input.Text",
                "id": "usertext",
                "placeholder": "add some text and submit",
                "isMultiline": True,
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Submit",
                "data": {"verb": "adaptive_card_submit"},
            }
        ],
    }


def build_name_step_card() -> dict:
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "Step 1 of 2 - Your Name",
                "size": "Large",
                "weight": "Bolder",
            },
            {
                "type": "Input.Text",
                "id": "name",
                "label": "Name",
                "placeholder": "Enter your name",
                "isRequired": True,
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Next",
                "data": {"verb": "multi_step_1"},
            }
        ],
    }


def build_email_step_card(name: object) -> dict:
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "Step 2 of 2 - Your Email",
                "size": "Large",
                "weight": "Bolder",
            },
            {
                "type": "Input.Text",
                "id": "email",
                "label": "Email",
                "placeholder": "Enter your email",
                "isRequired": True,
                "style": "email",
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "Submit",
                "data": {"verb": "multi_step_2", "name": name},
            }
        ],
    }


def adaptive_card_attachment(content: dict) -> Attachment:
    return Attachment(
        content_type="application/vnd.microsoft.card.adaptive",
        content=content,
    )


def _launch_action(title: str, verb: str) -> dict:
    return {
        "type": "Action.Submit",
        "title": title,
        "data": {
            "msteams": {"type": "task/fetch"},
            "verb": verb,
        },
    }
