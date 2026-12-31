# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

"""Supplementary checks for configured startup and HTTP authorization."""

import os
import unittest
from unittest.mock import patch

from aiohttp.test_utils import TestClient, TestServer

from src.start_server import create_web_app


SYNTHETIC_CONNECTION = {
    "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID": "11111111-1111-4111-8111-111111111111",
    "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTSECRET": "local-validation-placeholder",
    "CONNECTIONS__SERVICE_CONNECTION__SETTINGS__TENANTID": "22222222-2222-4222-8222-222222222222",
}


class HostTests(unittest.IsolatedAsyncioTestCase):
    def test_missing_service_connection_fails_at_startup(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                create_web_app()

    def test_partial_service_connection_fails_at_startup(self):
        client_id = SYNTHETIC_CONNECTION["CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID"]
        with patch.dict(
            os.environ,
            {"CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID": client_id},
            clear=True,
        ):
            with self.assertRaises(ValueError):
                create_web_app()

    async def test_configured_host_readiness_and_anonymous_message_rejection(self):
        with patch.dict(os.environ, SYNTHETIC_CONNECTION, clear=True):
            app = create_web_app()

        async with TestClient(TestServer(app, host="127.0.0.1")) as client:
            response = await client.get("/")
            self.assertEqual(response.status, 200)
            self.assertEqual(await response.text(), "Wikipedia Search agent is ready.")

            response = await client.post("/api/messages", json={"type": "message"})
            self.assertIn(response.status, (401, 403))
