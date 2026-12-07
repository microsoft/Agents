# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Agents SDK application and Teams AI message routes."""

from microsoft_agents.activity import Activity
from microsoft_agents.hosting.core import (
    AgentApplication,
    MemoryStorage,
    TurnContext,
    TurnState,
)
from microsoft_agents.hosting.core.authorization import Connections
from microsoft_agents.hosting.msteams import TeamsAgentExtension

from .cards import build_feedback_dialog_activity
from .message_features import (
    build_ai_label_activity,
    build_citation_activity,
    build_feedback_activity,
    build_sensitivity_activity,
    format_feedback_submission,
)

HELP_TEXT = (
    "Welcome to the AI agent! Try sending messages with keywords like "
    "'label', 'sensitivity', 'feedback', or 'citation' to see different AI features."
)


async def _handle_feedback_submit(context: TurnContext, _state: TurnState) -> None:
    response = format_feedback_submission(context.activity.value)
    # Generic invoke handlers must explicitly send an invokeResponse.
    await context.send_activity(Activity(type="invokeResponse", value={"status": 200}))
    await context.send_activity(response)


async def _handle_feedback_fetch(context: TurnContext, _state: TurnState) -> None:
    await context.send_activity(build_feedback_dialog_activity())


def create_agent(
    configuration: dict,
    connection_manager: Connections,
) -> AgentApplication:
    app = AgentApplication(
        storage=MemoryStorage(),
        connection_manager=connection_manager,
        **configuration,
    )
    TeamsAgentExtension(app)

    @app.activity("message")
    async def handle_message(context: TurnContext, _state: TurnState) -> None:
        message_text = (context.activity.text or "").lower()
        if "label" in message_text:
            response = build_ai_label_activity()
        elif "sensitivity" in message_text:
            response = build_sensitivity_activity()
        elif "feedback" in message_text:
            response = build_feedback_activity()
        elif "citation" in message_text:
            response = build_citation_activity()
        else:
            await context.send_activity(HELP_TEXT)
            return
        await context.send_activity(response)

    @app.invoke("message/submitAction")
    async def on_feedback_submit(context: TurnContext, state: TurnState) -> None:
        await _handle_feedback_submit(context, state)

    @app.invoke("message/fetchTask")
    async def on_feedback_fetch(context: TurnContext, state: TurnState) -> None:
        await _handle_feedback_fetch(context, state)

    return app
