# Microsoft 365 .NET Agents SDK Samples list

|Name|Description|README|
|----|----|----|
|Production reference|Bounded Web Chat support intake with managed identity, Blob state, tests and operating guidance|[production-reference](production-reference/README.md)|
|QuickStart/Empty Agent|Simplest agent|[quickstart](quickstart/README.md)|
|Cards Agent|Agent that uses rich cards to enhance conversation design|[cards](cards/README.md)|
|AutoSignIn|Simple OAuth agent using Graph|[auto-signin](auto-signin/README.md)|
|OBOAuthorization|OBO to Copilot Studio Agent |[obo-authorization](obo-authorization/README.md)|
|Semantic Kernel | WeatherAgent which demonstrates a multi-turn AI interaction |[semantic-kernel-multiturn](semantic-kernel-multiturn/README.md)|
|Streaming Agent |Streams OpenAI responses|[azure-ai-streaming](azure-ai-streaming/README.md)|
|Copilot Studio Client|Console app to consume a Copilot Studio Agent|[copilotstudio-client](copilotstudio-client/README.md)|
|Copilot Studio Skill |Call the echo bot from a Copilot Studio skill |[copilotstudio-skill](copilotstudio-skill/README.md)|
|Copilot Studio + Slack Bridge + AIF|This is a broker / translator agent that brokers communications between MCS and Slack, using an Agent Framework orchestrator + prompt to translate activities into Slack Block messages|[copilotstudio_slack_aif_bridge](copilotstudio_slack_aif_bridge/README.md)|
|MultiAgent|Demonstrates multiple AgentApplication in the same host|[MultiAgent](multiagent/README.md)|
|GenesysHandoff|Demonstrates how a Microsoft Copilot Studio Agent (bot) can seamlessly **hand off a conversation to a live agent** in **Genesys Cloud**.|[GenesysHandoff](genesys-handoff/README.md)|
|OpenTelemetry Agent|Configures OTel tracing, metrics, and logging with OTLP export|[otel](otel/README.md)|
|Agent Framework|Weather agent built with Microsoft Agent Framework SDK|[Agent Framework](Agent%20Framework/README.md)|
|Copilot SDK|Dungeon Scribe RPG agent powered by the GitHub Copilot SDK|[copilot-sdk](copilot-sdk/README.md)|
|Named Pipe Agent|Pipe-only echo agent for the DirectLine App Service extension (DirectLineFlex)|[named-pipe-agent](named-pipe-agent/README.md)|
|Entra Agent ID Sidecar|Simple agent using the Microsoft Entra Agent ID sidecar for Agents SDK authentication|[entra-agent-id-sidecar](entra-agent-id-sidecar/README.md)|
|Build Genie Retrieval Agent|Retrieves SharePoint content with the signed-in user's delegated permissions. |[Build Genie Retrieval Agent](retrieval-agent/README.md)|
|Proactive|Sends messages to existing conversations from in-code and HTTP triggers|[proactive](proactive/README.md)|

## Securing your agent

HTTP samples use an explicit `AGENTSSDK_ALLOW_ANONYMOUS=true` launch profile for
local Playground testing and a `-AzureBot` profile with the flag set to `false`
for JWT token validation. Development mode alone does not disable authentication.
Configure the bot's client ID and tenant ID before using the authenticated profile.
Outbound host validation is opt-in: enable `OutboundHostValidator` and review its
host allowlist before deployment; leave `AllowPrivateNetworkAddresses=false`.
The production-reference sample keeps its stricter production controls enabled.
Named-pipe and client-only samples have different authentication boundaries;
see each sample's README.

See [Prepare an agent for production](https://learn.microsoft.com/en-us/microsoft-365/agents-sdk/production-ready-agent/production-ready-agent?pivots=dotnet).
