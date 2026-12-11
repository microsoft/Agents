# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Build the custom feedback dialog response."""

from microsoft_agents.activity import Activity


def build_feedback_dialog_activity() -> Activity:
    card = {
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {"type": "TextBlock", "text": "Tell us more about your feedback:"},
            {
                "type": "Input.Text",
                "id": "feedbackText",
                "placeholder": "Enter your feedback here...",
                "isMultiline": True,
            },
        ],
        "actions": [{"type": "Action.Submit", "title": "Submit"}],
    }
    return Activity(
        type="invokeResponse",
        value={
            "status": 200,
            "body": {
                "task": {
                    "type": "continue",
                    "value": {
                        "title": "Feedback",
                        "card": {
                            "contentType": "application/vnd.microsoft.card.adaptive",
                            "content": card,
                        },
                    },
                }
            },
        },
    )
