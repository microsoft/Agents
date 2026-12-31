# Released Python SDK 1.9/1.10 implementation notes

These notes capture API behavior from installed 1.9.0 and 1.10.0 distributions
and the protected contracts. Recheck relevant APIs when changing the frozen selection.
Source paths below are relative to the installed environment's site-packages,
not guessed paths in the SDK GitHub repository.

## Application construction and injected dependencies

`microsoft_agents/hosting/core/app/agent_application.py` accepts keyword-only
`connection_manager` or `authorization`. Supply one, not both. The public
`connection_manager` property has no setter. An adapter alone is insufficient.

```python
def create_agent(configuration, connection_manager):
    return AgentApplication(
        storage=MemoryStorage(),
        connection_manager=connection_manager,
        **configuration,
    )
```

The offline harness supplies a connection manager that rejects external credential
requests. It gives each TurnContext an in-memory adapter. Keep the adapter in the
host and pass it to `start_agent_process(request, agent, adapter)`. Capturing
`context.adapter` lets background work continue a conversation after the turn ends.
Both the AgentApplication `adapter=` constructor option and its `.adapter` property
are deprecated in 1.9.0.

SDK 1.10.0 looks up a Teams token provider while constructing its typed context,
before any token is acquired. An offline `Connections` implementation must return a
provider and reject unexpected `provider.get_access_token(...)` calls, not reject
provider lookup. Preserve unconditional extension/context construction; changing the
SDK route path according to the concrete connection-manager type bypasses the test.

## Configured startup and authenticated messages

Load dotenv once before reading the process environment. Construct the connection
manager and obtain its default typed configuration during startup. Missing service
configuration raises `ValueError`. Partial client-secret settings can still produce
a typed configuration with empty secret/tenant fields, so validate those required
typed fields before starting the listener. Keep other supported authentication models.

Use `connection_manager.get_default_connection_configuration()` to populate
`app["agent_configuration"]` with the SDK's typed authorization configuration.
Apply `jwt_authorization_decorator` to the message handler. The host can register
readiness and dialog pages directly, and aiohttp's `web.run_app` handles startup
and shutdown.

The protected smoke check supplies synthetic credentials, verifies public readiness
and requires anonymous messages to return HTTP 401 or 403. Separate host-construction
contracts require absent and partial settings to fail. Do not satisfy a credential-free
test fixture by introducing an otherwise unusable 503 operating mode.

## Teams context, models and resource ownership

`TeamsAgentExtension.activity(...)` and `.message(...)` wrap handlers with
`TeamsTurnContext`; its `activity` is a `TeamsActivity`. Use
`context.activity.is_recipient_targeted()` and `context.send_targeted_activity(...)`
for shared-chat targeting and prompt preview. Use an ordinary send for personal chats.
The SDK prompt-preview normalizer emits `targetedMessageInfo.messageId`, not
`targetedMessageId`. Assert the real SDK wire shape rather than preserving a manually
assembled field that the SDK does not emit. Pass the recipient explicitly to
`send_targeted_activity(activity, recipient)`; inference is deprecated in 1.10.0.

`app.adaptive_card.action_execute(verb)` selects `activity.value.action.verb`, passes
the action data and serializes an `AdaptiveCardInvokeResponse`. A duplicate
`data.action` dispatcher is unnecessary. Core adaptive handlers receive a core
TurnContext; wrap it with `TeamsTurnContext(context, app)` when Teams send helpers
are needed. `suggestedActions/submit` remains a separate invoke route.

Construct `Activity`, `Attachment`, `CardAction` and `SuggestedActions` normally.
`CardAction(type="Action.Submit", ...)` is supported; bypassing validation is not needed.
`Activity.entities` contains SDK `Entity` models. Constructor input is validated,
but appending a raw dictionary afterward bypasses that conversion and fails when
SDK targeting reads `entity.type`. Construct `Entity(...)` before appending.
Keep reminder/upload state in explicitly passed owners and close them from aiohttp
cleanup, not undeclared attributes on `AgentApplication`.

## Capturing and continuing conversations

The public imports are:

```python
from microsoft_agents.hosting.core.app.proactive import Conversation, ProactiveOptions
```

Construct the application with `proactive=ProactiveOptions()` when using `app.proactive`.
Capture `Conversation.from_turn_context(context)` and `context.adapter` before the
turn closes. Copy the reference before adjusting its user or conversation ID.
Later, `await app.proactive.send_activity(adapter, conversation, activity)` uses the
captured claims and the SDK continuation activity; the adapter remains host/turn-owned.
`app.proactive.continue_conversation(adapter, conversation, handler)` is available
when a full stateful callback is needed.

The adapter exposes both `continue_conversation(app_id, activity, callback)` and
`continue_conversation_with_claims(identity, activity, callback, audience=None)`.
Use an application-registration ID or captured SDK identity, never the channel's
`28:<GUID>` recipient ID. Test inherited SDK connection selection with audience mapping;
a fake that directly calls the callback cannot establish authentication parity.

## Literal feedback invoke registration

Register the AI sample's two protocol names directly inside `create_agent`:

```python
@app.invoke("message/submitAction")
async def on_feedback_submit(context, state):
    await handle_feedback_submit(context, state)

@app.invoke("message/fetchTask")
async def on_feedback_fetch(context, state):
    await handle_feedback_fetch(context, state)
```

The sample supplies these two handler functions and must send the appropriate
`invokeResponse` activity explicitly from each. Do not replace these literal
registrations with `app.add_route(predicate, handler, is_invoke=True)`; the trusted
AST inspector rejects predicate-based dynamic registrations because it cannot
reconcile their protocol names with manifest capabilities. The generic invoke
API supports both names in 1.9.0; unavailable feedback-specific namespace helpers
are not a reason to use dynamic registration or omit the dialogs.

## Repository no-results contract

For the configured repository message-extension target, an unregistered ID needs
the protected no-results response. Customer applications keep their own source
fallback policy. In the released core application,
`app.invoke()` with no selector registers a last-ranked invoke fallback. Filter
that fallback by `context.activity.name == "composeExtension/query"`, then send
one `invokeResponse` with status 200 and a `composeExtension` message containing
`{"type": "message", "text": "No results found for '<query>'"}`. Extract the query
from the invoke parameters, as the recognized command does for empty search results.
This preserves the pinned source's no-results message and the protected contract;
an empty result-list envelope is not equivalent. The source's unknown-command path
has an uninitialized variable, so extend the no-results behavior to that path.
Do not return a bare dictionary from a generic core invoke handler and assume it
will be serialized: unlike the Teams wrapper, that handler must send the response.
Specific registered commands must retain precedence over the fallback.

## Graph transcripts and manifest

In locked Kiota HTTP 1.16.0, primitive response types are string identifiers:

```python
content = await graph_client.request_adapter.send_primitive_async(
    request_information, "bytes", None
)
```

Passing the Python `bytes` class instead causes successful `text/vtt` content to enter
unsupported content-type deserialization. Use `"bytes"` or the generated content getter;
there is no need to register a VTT parser or build a replacement transport. Keep the
real request adapter and mock only HTTP responses in the regression.

The Graph client's request adapter exposes its base URL. Ensure transcript metadata
and content requests use that base URL and the complete users/onlineMeetings path.
A relative URL alone fails the protected transport contract. Preserve the configured
Graph API version and select the newest transcript before requesting content with
`Accept: text/vtt`. Verify the actual request URL through the protected test; using
the correct identifiers alone does not establish correct transport.

Every bot manifest requires `bots[].scopes`. Derive scopes from the source,
configured manifest policy, and sample behavior; do not omit the property when
uncertain. Resolve missing scope evidence in the frozen plan. Keep compose command
IDs and declared domains aligned with the actual registered routes.

Run the complete protected suite after repairs. Fixing factory construction only
removes the first blocker; attachment transfers, reminders, invokes and Graph
behavior still need to pass their individual assertions.
