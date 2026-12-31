# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Serve the sample's public pages and authenticated Teams messages."""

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
from microsoft_agents.hosting.core.authorization import AuthTypes

from .agent import create_agent
from .uploads import UploadService


async def readiness(_request: web.Request) -> web.Response:
    return web.json_response({"status": "ready", "agent": "attachments"})


def create_web_app() -> web.Application:
    configuration = load_configuration_from_env(environ)
    connection_manager = MsalConnectionManager(**configuration)
    auth_configuration = connection_manager.get_default_connection_configuration()
    if auth_configuration.AUTH_TYPE == AuthTypes.client_secret and not (
        auth_configuration.client_id
        and auth_configuration.CLIENT_SECRET
        and auth_configuration.tenant_id
    ):
        raise ValueError("Configure CLIENTID, CLIENTSECRET and TENANTID for SERVICE_CONNECTION.")

    adapter = CloudAdapter(connection_manager=connection_manager)
    uploads = UploadService()
    agent = create_agent(configuration, connection_manager, uploads=uploads)
    app = web.Application()
    app.router.add_get("/", readiness)

    @jwt_authorization_decorator
    async def messages(request: web.Request) -> web.StreamResponse:
        response = await start_agent_process(request, agent, adapter)
        return response if response is not None else web.Response(status=202)

    app["agent_configuration"] = auth_configuration
    app.router.add_post("/api/messages", messages)

    async def cleanup(_app: web.Application) -> None:
        await uploads.close()

    app.on_cleanup.append(cleanup)
    return app


def start_server() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    web.run_app(
        create_web_app(),
        host=environ.get("HOST", "localhost"),
        port=int(environ.get("PORT", "3978")),
    )
