# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Thin Teams SDK task-module routes and their dialog operations."""

from microsoft_agents.hosting.core import TurnContext, TurnState
from microsoft_agents.hosting.msteams import TeamsAgentExtension

from .cards import (
    build_adaptive_input_card,
    build_email_step_card,
    build_name_step_card,
)


def register_task_modules(teams: TeamsAgentExtension, *, form_url: str) -> None:
    @teams.task_modules.fetch("adaptive_card")
    async def fetch_adaptive_card(
        _context: TurnContext, _state: TurnState, _request: object
    ) -> dict:
        return _card_task_response(
            "Adaptive Card: Inputs",
            400,
            200,
            build_adaptive_input_card(),
        )

    @teams.task_modules.fetch("custom_form")
    async def fetch_custom_form(
        _context: TurnContext, _state: TurnState, _request: object
    ) -> dict:
        return {
            "task": {
                "type": "continue",
                "value": {
                    "title": "Custom Form",
                    "width": 510,
                    "height": 450,
                    "url": form_url,
                    "fallbackUrl": form_url,
                },
            }
        }

    @teams.task_modules.fetch("multi_step_form")
    async def fetch_multi_step_form(
        _context: TurnContext, _state: TurnState, _request: object
    ) -> dict:
        return _card_task_response(
            "Multi-step Form",
            400,
            300,
            build_name_step_card(),
        )

    @teams.task_modules.submit("adaptive_card_submit")
    async def submit_adaptive_card(
        context: TurnContext, _state: TurnState, _request: object
    ) -> dict:
        data = _invoke_data(context)
        await context.send_activity(f"You submitted: {data.get('usertext')}")
        return _message_task_response("Thanks for submitting!")

    @teams.task_modules.submit("custom_form_submit")
    async def submit_custom_form(
        context: TurnContext, _state: TurnState, _request: object
    ) -> dict:
        data = _invoke_data(context)
        await context.send_activity(
            f"Hi {data.get('name')}, thanks for submitting! "
            f"Your email is {data.get('email')}"
        )
        return _message_task_response("Form submitted successfully")

    @teams.task_modules.submit("multi_step_1")
    async def submit_name(
        context: TurnContext, _state: TurnState, _request: object
    ) -> dict:
        name = _invoke_data(context).get("name")
        return _card_task_response(
            "Multi-step Form: Step 2",
            400,
            300,
            build_email_step_card(name),
        )

    @teams.task_modules.submit("multi_step_2")
    async def submit_email(
        context: TurnContext, _state: TurnState, _request: object
    ) -> dict:
        data = _invoke_data(context)
        await context.send_activity(
            f"Hi {data.get('name')}, thanks for submitting! "
            f"Your email is {data.get('email')}"
        )
        return _message_task_response("Multi-step form completed!")


def _invoke_data(context: TurnContext) -> dict:
    activity_value = context.activity.value
    if not isinstance(activity_value, dict):
        return {}
    data = activity_value.get("data")
    return data if isinstance(data, dict) else {}


def _card_task_response(title: str, width: int, height: int, content: dict) -> dict:
    return {
        "task": {
            "type": "continue",
            "value": {
                "title": title,
                "width": width,
                "height": height,
                "card": {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": content,
                },
            },
        }
    }


def _message_task_response(message: str) -> dict:
    return {"task": {"type": "message", "value": message}}
