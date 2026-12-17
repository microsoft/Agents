# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

from os import environ
from pathlib import Path

from aiohttp import web
from dotenv import load_dotenv
from microsoft_agents.activity import load_configuration_from_env
from microsoft_agents.authentication.msal import MsalConnectionManager
from microsoft_agents.hosting.aiohttp import (
    CloudAdapter,
    jwt_authorization_decorator,
    start_agent_process,
)
from microsoft_agents.hosting.core import AuthTypes

from .agent import create_agent


async def readiness(_request: web.Request) -> web.Response:
    return web.Response(text="Agent is ready.")


def create_web_app() -> web.Application:
    configuration = load_configuration_from_env(environ)
    connections = MsalConnectionManager(**configuration)
    settings = connections.get_default_connection_configuration()
    if settings.AUTH_TYPE == AuthTypes.client_secret and not (
        settings.client_id and settings.CLIENT_SECRET and settings.tenant_id
    ):
        raise ValueError("Configure CLIENTID, CLIENTSECRET and TENANTID for SERVICE_CONNECTION.")
    adapter = CloudAdapter(connection_manager=connections)
    agent = create_agent(configuration, connections)
    app = web.Application()
    app["agent_configuration"] = settings
    app.router.add_get("/", readiness)

    @jwt_authorization_decorator
    async def messages(request: web.Request) -> web.StreamResponse:
        return await start_agent_process(request, agent, adapter)

    app.router.add_post("/api/messages", messages)
    return app


def start_server() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    web.run_app(create_web_app(), port=int(environ.get("PORT", "3978")))
