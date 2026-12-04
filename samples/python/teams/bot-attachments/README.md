# Agent Attachments

This sample receives a file shared with a Microsoft Teams agent, requests file
consent, and uploads the file to the supplied OneDrive upload URL.

## Prerequisites

- CPython 3.11.14
- An Azure Bot registration with its application ID, client secret, and tenant ID
- A public HTTPS endpoint for Teams to reach the agent

## Run locally

1. From this directory, create and activate a fresh virtual environment:

   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   ```

2. Install the pinned dependencies:

   ```bash
   python -m pip install --require-hashes -r requirements.lock
   ```

   The lock is generated for CPython 3.11.14 on Linux x86_64. Resolve and
   validate a platform-specific lock for other operating systems or Python
   versions rather than assuming wheel hashes are portable.

3. Copy `.env.TEMPLATE` to `.env` and set the service connection client ID,
   client secret, and tenant ID from the Azure Bot registration.

4. Configure the Azure Bot messaging endpoint as
   `https://<your-public-host>/api/messages`.

5. Start the agent:

   ```bash
   python -m src.main
   ```

The agent listens on port `3978` by default; set `PORT` to use another port.
`GET /` is a credential-free readiness endpoint, and `POST /api/messages`
requires SDK authorization.

For local development, expose port 3978 through a secure development tunnel
and use its HTTPS URL as the Azure Bot messaging endpoint.

## File transfer behavior

Send a supported Teams file attachment to the agent. The agent downloads the
attachment, requests permission using a file-consent card, and uploads the
original bytes only after acceptance. Declining discards the pending bytes.
Teams supplies a signed upload URL; the sample does not store or log it.
Background uploads are tracked and drained during server shutdown.

## Teams app package

The manifest in `manifest/` declares personal installation and file support;
the sample does not expose slash or mention commands. Before packaging, replace
`${{AAD_APP_CLIENT_ID}}` with the Azure Bot application's client ID and
`${{BOT_DOMAIN}}` in `manifest/manifest.json` with the public endpoint hostname
(without scheme or path). Keep `manifest.json`, `color.png`, and `outline.png`
at the root of the Teams app package.
