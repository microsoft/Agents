# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

from microsoft_agents.hosting.core import (
    AgentApplication,
    Connections,
    MemoryStorage,
    TurnState,
)
from microsoft_agents.hosting.msteams import TeamsAgentExtension, TeamsTurnContext


def create_agent(configuration: dict, connection_manager: Connections) -> AgentApplication:
    agent = AgentApplication[TurnState](
        storage=MemoryStorage(), connection_manager=connection_manager, **configuration
    )
    teams = TeamsAgentExtension(agent)

    @teams.activity("message")
    async def on_message(context: TeamsTurnContext, _state: TurnState):
        await context.send_activity(f"You said: {context.activity.text or ''}")

    return agent
