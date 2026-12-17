# Proactive

This sample shows how an agent sends a message when no user activity starts the turn. A scheduler, webhook, or background job can use this pattern to notify an existing conversation.

## Patterns demonstrated

| Pattern | Command or endpoint |
|---|---|
| Store a conversation reference | `-s` |
| Continue the current conversation | `-c` |
| Continue a stored conversation | `-c <conversation-id>` |
| Export conversation data | `-convo` |
| Echo through a custom continuation activity | Any other message |
| Send an activity to a stored conversation | `POST /proactive/sendActivity/{conversationId}` |
| Continue from supplied conversation data | `POST /proactive/continue` |

## Prerequisites

- [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0)
- An Azure subscription
- An [Azure Bot](https://github.com/microsoft/Agents/blob/main/docs/HowTo/azurebot-create-single-secret.md) with a client ID, client secret, and tenant ID
- [Dev tunnels](https://learn.microsoft.com/azure/developer/dev-tunnels/get-started) for local channel testing
- A tool that can send HTTP requests, such as `curl`

## Azure Bot configuration

1. Create an Azure Bot with one of these authentication types:
   - [Single tenant and client secret](https://github.com/microsoft/Agents/blob/main/docs/HowTo/azurebot-create-single-secret.md)
   - [Single tenant and federated credentials](https://github.com/microsoft/Agents/blob/main/docs/HowTo/azurebot-create-fic.md)
   - [User-assigned managed identity](https://github.com/microsoft/Agents/blob/main/docs/HowTo/azurebot-create-msi.md)
2. For local testing, start an anonymous tunnel:

   ```bash
   devtunnel host -p 3978 --allow-anonymous
   ```

3. In the Azure Bot configuration, set the messaging endpoint to:

   ```text
   https://<tunnel-host>/api/messages
   ```

Federated credentials and managed identity do not work through a local tunnel. Deploy the agent when you use these authentication types.

The `appManifest` directory contains a Microsoft Teams app manifest. Replace `AAD_APP_CLIENT_ID` and `BOT_DOMAIN` through your provisioning process before you package and upload it to Teams.

## Local configuration

Open `appsettings.json`. Replace:

- `{{ClientId}}` with the Azure Bot client ID.
- `{{ClientSecret}}` with the client secret.
- `{{TenantId}}` with the tenant ID.
- `{{CallerClientId}}` with the application ID permitted to call proactive HTTP routes.

Do not store production secrets in this file. Use [.NET configuration providers](https://learn.microsoft.com/aspnet/core/fundamentals/configuration/) or a managed identity.

## Install and run

From the repository root:

```bash
dotnet run --project samples/dotnet/proactive
```

The agent listens on `http://localhost:3978`.

## Test in Web Chat

Open **Test in Web Chat** in the Azure Bot resource. Use these commands:

1. Send `-s`. Save the returned conversation ID.
2. Send `-c`. The agent sends `This is OnContinueConversation` from a proactive turn.
3. Send `-c <conversation-id>`. The stored conversation gets the same message.
4. Send `-convo`. Save the returned JSON for the continue endpoint.
5. Send any other text. The agent echoes it from a proactive turn.

## Test proactive HTTP routes

Proactive HTTP routes always require an authenticated caller in SDK 1.10.90,
including in Development and when anonymous message testing is enabled.
Run with the `Proactive-AzureBot` launch profile and supply a valid bearer token
for an application allowed by `TokenValidation:AllowedCallers`. Anonymous
Playground testing can still exercise the message commands, but not these HTTP routes.

### Send an activity to a stored conversation

First send `-s`. Then run:

```bash
curl -X POST "http://localhost:3978/proactive/sendActivity/<conversation-id>" \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  -d '{"type":"message","text":"Your job finished successfully."}'
```

The stored conversation receives the supplied activity.

### Continue from conversation data

Send `-convo`. Save the returned JSON as `conversation.json`. Then run:

```bash
curl -X POST "http://localhost:3978/proactive/continue" \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  --data-binary @conversation.json
```

The conversation receives `This is OnContinueConversation`.

### HTTP responses

| Status | Meaning |
|---|---|
| `200` | The activity was sent or the conversation was continued. |
| `400` | The JSON or conversation data is invalid. |
| `401` | The JWT is missing or invalid; proactive HTTP routes never accept anonymous callers. |
| `403` | The caller application ID is not allowed. |
| `404` | The stored conversation does not exist. |
| `500` | The adapter or channel operation failed. |

## Authentication and caller authorization

The proactive HTTP routes always require JWT authentication. Use `Proactive-AzureBot` to register JWT middleware even in Development. `TokenValidation:AllowedCallers` limits non-Azure Bot callers by application ID. Do not use `*` in production.

For local testing only, the default launch profile explicitly sets `AGENTSSDK_ALLOW_ANONYMOUS=true`. Use `Proactive-AzureBot` for authenticated local testing; never enable anonymous access in a deployed service.

## Production storage

This sample uses `MemoryStorage`. Stored conversation references are lost after restart and are not shared across service instances. Use durable shared storage in production.

Conversation references contain service and participant identifiers. Apply your data retention and access-control requirements.

## Troubleshooting

- **Conversation not found:** Send `-s` again. Memory storage was empty or the process restarted.
- **401 response:** Verify the bearer token, Azure Bot client ID, tenant ID, and `AGENTSSDK_ALLOW_ANONYMOUS` setting.
- **403 response:** Add the caller application ID to `AllowedCallers`.
- **No proactive message:** Verify the conversation is still valid and the channel service URL is reachable.

## Further reading

- [Proactive messages](https://learn.microsoft.com/azure/bot-service/bot-builder-howto-proactive-message)
- [Microsoft 365 Agents SDK](https://github.com/microsoft/Agents)

## Securing your agent

The default launch profile sets `AGENTSSDK_ALLOW_ANONYMOUS=true` for local
Agents Playground testing only. Use the `-AzureBot` launch profile
(`AGENTSSDK_ALLOW_ANONYMOUS=false`) to enable JWT token validation, including in
Development. Configure `TokenValidation:Audiences` and `TokenValidation:TenantId`
with your Azure Bot client ID and tenant ID. Outside launch profiles, authentication
is required unless anonymous access is explicitly enabled; never enable anonymous
access on a deployed agent.

Outbound host validation is opt-in in this sample (`OutboundHostValidator:Enabled` is
`false`). Before deployment, set `Enabled` to `true`, review
`IncludeDefaultMicrosoftHosts` and the `Hosts` allowlist, and keep
`AllowPrivateNetworkAddresses` set to `false`.

See [Prepare an agent for production](https://learn.microsoft.com/en-us/microsoft-365/agents-sdk/production-ready-agent/production-ready-agent?pivots=dotnet).
