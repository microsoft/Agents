---
name: teams-sdk-to-agents-sdk-python-migration
description: Use when migrating a Python Microsoft Teams SDK application to Microsoft 365 Agents SDK, including automated Teams sample synchronization, Teams invokes, targeted messages, and proactive delivery.
---

# Teams SDK to Agents SDK for Python

Inventory handlers, precedence, payloads, response envelopes, state, external calls,
configuration, static pages, and manifests before editing. Preserve observable behavior,
including failure responses, authentication, storage and external service backends.
Distinguish inherited defects from port regressions; apply caller-approved corrections
instead of mechanically copying another language's limitations.
Use agent terminology for the migrated runtime while retaining platform names such as
Azure Bot and protocol keys such as `botId`. Honor read-only requests.

Choose the behavior source before using a sample recipe:

| Caller | Required policy source |
| --- | --- |
| Customer application | Inventory its authentication, storage, backend, retry and delivery-failure policies; retain them and apply only explicit caller changes. Unspecified policy is an inventory prerequisite, not a repository default. |
| Configured repository synchronization target | Apply the selected target's protected interfaces and approved policies in `references/behaviors.md`. |

## Runtime and packages

Use the caller's frozen SDK selection. For synchronization, declare every exact version
from `context.migration.packages`; the minimum is a floor, not the selected version.
Do not downgrade, remove a capability, or suppress diagnostics to obtain a passing build.

| Distribution | Import / responsibility |
| --- | --- |
| microsoft-agents-activity | `microsoft_agents.activity`: activity models and environment configuration |
| microsoft-agents-hosting-core | `microsoft_agents.hosting.core`: application, storage, context, authorization |
| microsoft-agents-hosting-aiohttp | `microsoft_agents.hosting.aiohttp`: CloudAdapter and HTTP processing |
| microsoft-agents-authentication-msal | `microsoft_agents.authentication.msal`: connection manager |
| microsoft-agents-hosting-msteams | `microsoft_agents.hosting.msteams`: TeamsAgentExtension and Teams context |

The 1.9.0 Teams extension requires Python >=3.11, although the other four distributions
declare >=3.10. Check the entire resolved dependency set and wheel availability for the
selected runtime. `microsoft-teams-api` is a legitimate extension dependency; do not ban
all Teams packages. Remove obsolete Teams application runtime imports and dependencies.
Do not substitute the older similarly named hosting-teams distribution.

## Application construction and hosting

For 1.9.x and 1.10.0, first read [released API pitfalls](references/sdk-1.9.md).
It records the constructor, injection, readiness, invoke and Graph failures found by real
synchronization contracts, with source locations inside the released distributions.
Do not guess repository directory layouts or release-tag URLs as substitutes for those APIs.

Read the maintained `canonicalSample` and the selected release's API notes. The host
loads dotenv/configuration once, constructs the connection manager and adapter, and
passes SDK configuration directly into a small application factory. Imports define
factories and handlers; an explicit entry point starts the server.

Use SDK-owned typed connection settings. Construct `MsalConnectionManager` and obtain
its default configuration during startup so a missing service connection fails there.
Validate required fields through that typed configuration when the SDK leaves partial
settings unchecked. Preserve the chosen authentication model.

Keep `CloudAdapter` in the host and pass it directly to `start_agent_process`.
For aiohttp, set `app["agent_configuration"]` to the typed default configuration,
JWT-protect `POST /api/messages`, and register readiness and dialog pages separately.
Use normal `web.run_app` lifecycle handling. A credential-free test fixture is not a
requirement for a production host that only returns message-route 503. Supply synthetic
configuration to offline readiness checks. If the caller explicitly requires an
anonymous/liveness mode, preserve the supported SDK mechanism and describe it accurately.

Give each background feature one small owner with explicit task ownership and cleanup.
The host constructs that owner, passes it to the factory as a named service, and calls
its idempotent `close()` from aiohttp cleanup. Keep domain operations and card builders
separate from thin SDK routes. A service owning reminders or uploads is not a generic
dependency container, and its lifecycle does not belong on dynamically added SDK
application attributes.
Application, extension and route construction stays identical for production and
injected `Connections`; only external credential/HTTP operations are substituted.
Keep SDK contexts and response serialization active in offline tests.

For a repository background-work target, the frozen migration plan has a required
**Ownership** entry: feature owner and its domain operations; one scheduled-work
registry; card-builder module; thin typed SDK route boundary; host cleanup wiring.
For reminders, `ReminderService` implements create/list/cancel/snooze/deliver as its own
methods and owns scheduling,
card builders live in a cohesive module, and routes delegate to those operations.
Complete this ownership entry as part of the migration, not merely a scheduler rename
with business operations and parallel scheduling state left in another wrapper.
For repository targets, finish the refactor by removing unused legacy scheduling
wrappers, duplicate card/formatting builders, and SDK-disabling helper flags. Keep one
SDK-backed send path and update its directly dependent call sites.

Use normal SDK model constructors for activities, attachments and suggested actions.
Keep JSON dictionaries for card content and genuinely untyped payload boundaries.
After construction, append SDK `Entity` instances to `Activity.entities`, not raw
dictionaries: mutating that list bypasses constructor validation and SDK targeting
expects each entry to expose typed entity fields.
Capture SDK `Conversation`/reference data, filtered authentication claims and the
incoming adapter for background work, not a completed `TurnContext`. Prefer the released
proactive API with an explicit adapter. A channel recipient such as `28:<GUID>` is not
the application-registration ID; preserve channel identity and authentication identity
separately. Verify real connection selection, not only an in-memory continuation.

For repository synchronization, read [sample contracts and behavior](references/behaviors.md)
for the seven targets' factory/service interfaces and approved reminder policy.
Those helper names, Wikipedia/OneDrive implementations and repository policies do not
replace a customer's existing interfaces, backend or delivery semantics.

Canonical inputs are fingerprinted synchronization inputs. Copy needed hosting code only
into the selected sample. Report missing/incompatible canonical helpers as prerequisites;
do not fetch unpinned replacements or modify sibling samples from a migration session.

## Teams route mapping

In the published 1.9.0 extension, `TeamsAgentExtension(app)` attaches route namespaces and
a before-turn hook. Python does not use the TypeScript registerExtension callback pattern.
Inspect the installed wheel for the selected release before using signatures or models.

| Behavior | Python surface to inspect |
| --- | --- |
| Teams-aware messages and activities | `teams.message`, `teams.activity`, typed `TeamsTurnContext` |
| Compose search | `teams.message_extensions.query(command_id)` |
| Link unfurl | `teams.message_extensions.query_link` |
| Dialog fetch and submit | `teams.task_modules.fetch`, `teams.task_modules.submit` |
| Adaptive Card execute | `app.adaptive_card.action_execute(verb)` and typed response models |
| Feedback submission / feedback dialog | `app.invoke('message/submitAction')` / `app.invoke('message/fetchTask')` |
| File consent | `teams.file_consent.accept`, `teams.file_consent.decline` |
| Meeting events | `teams.meetings.start`, `end`, `participants_join`, `participants_leave` |
| Teams API transport | `teams.get_teams_api_client(context)` |
| Graph transport | extension Graph client helpers, preserving delegated/app-only intent |
| Targeted delivery and prompt preview | `TeamsTurnContext.send_targeted_activity`, `TeamsActivity.is_recipient_targeted` |
| Proactive delivery | `Conversation.from_turn_context`, `ProactiveOptions`, `app.proactive` with an explicit adapter |

Use explicit import aliases, application/extension construction, and literal or constant
command selectors so trusted AST inspection can reconcile manifest capabilities. Report
unsupported dynamic registration instead of hiding it from validation.
Use the SDK's targeting, prompt-preview and Action.Execute response handling rather
than assembling equivalent protocol dictionaries. Suggested-action invokes are a
separate surface and still need their own registered route. For Graph primitive
content, check the selected Kiota signature: 1.16.0 uses the string `"bytes"`,
not the Python `bytes` class; no custom VTT parser registration is needed.

Teams wrappers deserialize typed invoke values and send responses returned by handlers.
The 1.9.0 Python message namespace has no dedicated feedback or fetch-task helper. Use
explicit invoke routes for these activities, validate the value payload, and send the
required invokeResponse activity explicitly; generic `app.invoke` does not convert a
returned dictionary into a Teams response. Preserve Python's custom feedback dialog and
`feedbackLoop.type = custom` when migrating the AI messages source.
Preserve each invoke's expected envelope and acknowledgement; sending an ordinary message
is not an invoke response. Test actual SDK dispatch, including route precedence, rather
than calling only application handlers.

## Assets and validation

Keep each sample independently runnable with dependency declarations, resolver-produced
hash locks, environment template, README, manifest, icons, and required web assets.
The README's reproducible setup must install the validated lock with
`python -m pip install --require-hashes -r requirements.lock`, not install floating
declarations from `requirements.txt`. Explain the Python runtime and platform used
to produce the lock; wheel hashes can be platform-specific. A different environment
needs its own trusted resolution and validation rather than a claim that the same
wheel lock is portable. Include fresh virtual-environment setup before installation.
Reuse the shared `teams-app-manifest` skill for schema/assets/capability reconciliation.
Check exact command IDs, slash/mention/dialog surfaces, link domains, file support,
meeting grants and setup instructions. Schema validity alone does not prove parity.
For these seven repository synchronization targets, read
[existing installation-scope evidence](references/manifest-scopes.md) before declaring
scopes unresolved. The same-family .NET and JS manifests provide repository parity
evidence; a generic handler alone does not establish intended installation scopes.

Within synchronization, follow the shared `sync-teams-samples-to-agents-sdk` skill and its
read-only planning, frozen plan, selected-sample confinement, self-audit, and bounded repair
protocol. Use the supplied `validate_sample` tool; trusted tooling owns dependency locking
and environment preparation. Never fabricate hashes, installed evidence, or successful checks.
Require current full validation after the last edit, including dependencies, compilation,
import, protected routing contracts, supplementary sample tests, manifest and configured
HTTP readiness/authentication. Test absent and partial startup configuration separately.
Call `validate_sample` sequentially and wait for each result before starting another
validation or editing files. Concurrent calls are rejected and edits make evidence stale.
Exercise SDK identity selection and Graph/Kiota deserialization with real SDK components;
mock only external credentials and HTTP transports. Green tests that replace those
boundaries do not validate them. Keep dependent tests consistent when factory interfaces
change, and cover meaningful error paths as well as successful responses.

Outside synchronization, use the project's documented environment setup, compile/import
checks, and behavior tests. Run each application in its own environment. Separate local
mocked-transport results from live installation/authentication, Graph permissions,
transcripts, file transfer and targeted delivery checks. Report pending checks explicitly.

Official SDK source: <https://github.com/microsoft/Agents-for-python>. The selected published
wheel is authoritative for release-specific APIs.
