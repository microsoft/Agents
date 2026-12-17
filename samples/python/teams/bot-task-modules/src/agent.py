# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

import os

from microsoft_agents.activity import Activity
from microsoft_agents.hosting.core import (
    AgentApplication,
    MemoryStorage,
    TurnContext,
    TurnState,
)
from microsoft_agents.hosting.core.authorization import Connections
from microsoft_agents.hosting.msteams import TeamsAgentExtension

from .cards import adaptive_card_attachment, build_launcher_card
from .task_modules import register_task_modules


def create_agent(
    configuration: dict,
    connection_manager: Connections,
    *,
    endpoint: str | None = None,
) -> AgentApplication:
    app = AgentApplication[TurnState](
        storage=MemoryStorage(),
        connection_manager=connection_manager,
        **configuration,
    )
    teams = TeamsAgentExtension(app)
    form_url = (endpoint or os.getenv("BOT_ENDPOINT", "http://localhost:3978")).rstrip("/") + "/customform"
    register_task_modules(teams, form_url=form_url)

    @app.activity("message")
    async def on_message(context: TurnContext, _state: TurnState) -> None:
        await context.send_activity(
            Activity(
                type="message",
                attachments=[adaptive_card_attachment(build_launcher_card())],
            )
        )

    @app.error
    async def on_error(context: TurnContext, error: Exception) -> None:
        report_error(context, error)

    return app


def report_error(context: TurnContext, error: Exception) -> None:
    print(f"Agent error: {error}")
    if context:
        print(f"Activity: {context.activity.type}")
