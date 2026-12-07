# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Adaptive Card payloads used by the sample."""


def create_card_actions_card() -> dict:
    """Build the nested action card and required name form."""
    inner_card = {
        "type": "AdaptiveCard",
        "version": "1.5",
        "body": [
            {"type": "TextBlock", "text": "**Welcome To Your New Card**"},
            {
                "type": "TextBlock",
                "text": "This is your new card inside another card",
            },
        ],
    }
    middle_card = {
        "type": "AdaptiveCard",
        "version": "1.5",
        "body": [
            {
                "type": "TextBlock",
                "text": "This card's action will show another card",
            }
        ],
        "actions": [
            {
                "type": "Action.ShowCard",
                "title": "Action.ShowCard",
                "card": inner_card,
            }
        ],
    }
    name_form_card = {
        "type": "AdaptiveCard",
        "version": "1.5",
        "body": [
            {
                "type": "Input.Text",
                "id": "name",
                "label": "Please enter your name:",
                "isRequired": True,
                "errorMessage": "Name is required",
            }
        ],
        "actions": [
            {
                "type": "Action.Execute",
                "title": "Submit",
                "verb": "submit_name",
                "data": {},
                "associatedInputs": "auto",
            }
        ],
    }
    return {
        "type": "AdaptiveCard",
        "version": "1.5",
        "body": [{"type": "TextBlock", "text": "Adaptive Card Actions"}],
        "actions": [
            {
                "type": "Action.OpenUrl",
                "title": "Action Open URL",
                "url": "https://adaptivecards.io",
            },
            {
                "type": "Action.ShowCard",
                "title": "Action Submit",
                "card": name_form_card,
            },
            {
                "type": "Action.ShowCard",
                "title": "Action ShowCard",
                "card": middle_card,
            },
        ],
    }


def create_toggle_visibility_card() -> dict:
    """Build a card with its greeting initially hidden."""
    return {
        "type": "AdaptiveCard",
        "version": "1.5",
        "body": [
            {
                "type": "TextBlock",
                "text": "Click to show or hide the message",
            },
            {
                "type": "TextBlock",
                "id": "helloWorld",
                "isVisible": False,
                "text": "**Hello World!**",
                "size": "ExtraLarge",
            },
        ],
        "actions": [
            {
                "type": "Action.ToggleVisibility",
                "title": "Click me!",
                "targetElements": ["helloWorld"],
            }
        ],
    }


def card_attachment(card: dict):
    """Wrap an Adaptive Card in the attachment expected by Teams."""
    from microsoft_agents.hosting.core import CardFactory

    return CardFactory.adaptive_card(card)
