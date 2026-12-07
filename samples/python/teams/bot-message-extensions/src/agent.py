# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

from collections.abc import Awaitable, Callable
from typing import Any

from microsoft_agents.activity import Activity
from microsoft_agents.activity.teams import AppBasedLinkQuery
from microsoft_agents.hosting.core import AgentApplication, MemoryStorage, TurnContext, TurnState
from microsoft_agents.hosting.core.authorization import Connections
from microsoft_agents.hosting.msteams import TeamsAgentExtension
from microsoft_teams.api.models import MessagingExtensionQuery

from .message_extension_cards import link_preview, search_attachment
from .wikipedia import search_wikipedia

SEARCH_COMMAND_ID = "wikipediaSearch"


def _unknown_query_text(value: object) -> str:
    """Read a query when the SDK did not match it to a registered command."""
    if not isinstance(value, dict):
        return ""
    parameters = value.get("parameters")
    if not isinstance(parameters, list) or not parameters:
        return ""
    first_parameter = parameters[0]
    return str(first_parameter.get("value") or "") if isinstance(first_parameter, dict) else ""


def _extension_result(attachments: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "composeExtension": {
            "type": "result",
            "attachmentLayout": "list",
            "attachments": attachments,
        }
    }


def _no_results(query: str) -> dict[str, Any]:
    return {
        "composeExtension": {
            "type": "message",
            "text": f"No results found for '{query}'",
        }
    }


def create_agent(
    configuration: dict,
    connection_manager: Connections,
    *,
    search: Callable[[str], Awaitable[list[dict[str, Any]]]] = search_wikipedia,
) -> AgentApplication:
    app = AgentApplication[TurnState](
        storage=MemoryStorage(),
        connection_manager=connection_manager,
        **configuration,
    )
    teams = TeamsAgentExtension(app)

    @teams.message_extensions.query(SEARCH_COMMAND_ID)
    async def handle_query(
        _context: TurnContext, _state: TurnState, payload: MessagingExtensionQuery
    ) -> dict:
        parameters = payload.parameters or []
        query = str(parameters[0].value or "") if parameters else ""
        if payload.command_id != SEARCH_COMMAND_ID:
            return _no_results(query)

        results = await search(query)
        attachments = [search_attachment(result) for result in results]
        if not attachments:
            return _no_results(query)
        return _extension_result(attachments)

    @teams.message_extensions.query_link
    async def handle_link(
        _context: TurnContext, _state: TurnState, payload: AppBasedLinkQuery
    ) -> dict:
        url = payload.url or ""
        attachment = {
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": link_preview(url),
        }
        return _extension_result([attachment])

    @app.activity("message")
    async def handle_message(context: TurnContext, _state: TurnState) -> None:
        text = context.activity.text or ""
        if "help" in text.lower():
            await context.send_activity(
                "Hi! I'm the Wikipedia Search agent!\n\n"
                "Use me in the compose area to search for Wikipedia articles.\n"
            )
        else:
            await context.send_activity(
                f"You said: {context.activity.text}\n\nType 'help' to learn more."
            )

    @app.invoke()
    async def handle_unknown_invoke(context: TurnContext, _state: TurnState) -> None:
        if context.activity.name != "composeExtension/query":
            return
        query = _unknown_query_text(context.activity.value)
        response = Activity(
            type="invokeResponse",
            value={"status": 200, "body": _no_results(query)},
        )
        await context.send_activity(response)

    return app
