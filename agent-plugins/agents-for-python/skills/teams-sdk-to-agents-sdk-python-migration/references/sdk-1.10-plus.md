# Python SDK 1.10+ configuration and hosting

Select this reference from the caller's frozen package versions, not the latest
SDK checkout. Confirm signatures against the selected installed distributions;
these notes distinguish the 1.10 configuration flow from 1.11 additions.
Keep [the 1.9.0 recipe](sdk-1.9.md) for frozen 1.9.0 targets. SDK 1.10+ requires
Python >=3.11. Do not change package pins or synchronization inputs to adopt
newer APIs.

## SDK 1.10+: one application-root configuration

Load dotenv once in startup, then call `load_configuration_from_env(os.environ)`.
Reuse the returned root `Configuration` throughout the application:

- Construct `MsalConnectionManager(config=configuration)` in startup and pass it
  into `create_agent(configuration, connection_manager)`.
- Bind user authorization through `Authorization(..., config=configuration)`.
- Bind application options through `ApplicationOptions.from_config(configuration)`.
- Set aiohttp's `app["agent_configuration"]` to that same root, not the default
  service connection's authorization settings.

The loader marks its result as application-root configuration. Do not replace it
with a plain `Configuration(full_application_dictionary)` or unpack it into
constructor kwargs: component binders can otherwise miss nested settings.
Passing only `config=configuration` to `AgentApplication` does not bind its
application options.

Inside the existing factory, after constructing the scenario's storage:

```python
from microsoft_agents.hosting.core import AgentApplication, ApplicationOptions
from microsoft_agents.hosting.core.app.oauth import Authorization

authorization = Authorization(storage, connection_manager, config=configuration)
agent = AgentApplication(
    options=ApplicationOptions.from_config(configuration),
    storage=storage,
    authorization=authorization,
)
```

Return the agent after registering its handlers. Supply `authorization` or
`connection_manager`, not both, to `AgentApplication`. Preserve the existing
storage, programmatic options, injected services, and handler behavior; do not
replace durable storage or discard scenario-specific options during binding.

The loader retains SDK sections, not custom model, Graph, or telemetry settings.
Read those custom values separately. SDK section names ignore case but not
underscores: `TOKENVALIDATION` is recognized, `TOKEN_VALIDATION` is not.
Use typed getters such as `configuration.get_int("PORT", default=3978)`.
Settings bind at construction; later root mutations do not reload components.

## Hosting and readiness

Keep the adapter host-owned and pass it to
`start_agent_process(request, agent, adapter)`. Do not pass an adapter into
`AgentApplication` or read `agent.adapter`; use `context.adapter` during a turn.
Avoid deprecated default-connection accessors, `AgentAuthConfiguration`,
provider `.configuration`, and `AuthHandler` construction. Inspect typed provider
`.config` settings and use `AuthHandlerConfig` when configuring sign-in handlers.

Protect `POST /api/messages` with SDK JWT authorization exactly once, preserving
public readiness and dialog routes. Keep the existing credential-free readiness
contract: report missing connection settings, serve public routes, and return
503 from the message route. With configured credentials, verify anonymous
messages are rejected. Preserve the selected audiences, issuer/tenant policy,
authentication model, and administrative-route authorization.

## SDK 1.11+: outbound policy

In the HTTP host, bind the existing outbound policy from the same root:

```python
from microsoft_agents.hosting.aiohttp import CloudAdapter
from microsoft_agents.hosting.core import OutboundHostValidator

host_validator = OutboundHostValidator.from_config(configuration)
adapter = CloudAdapter(
    connection_manager=connection_manager,
    host_validator=host_validator,
)
```

Enforcement remains opt-in. Nonempty `Hosts` enables it when `Enabled` is
omitted; explicit `Enabled=false` disables it. Wiring the validator must not
silently introduce a restrictive policy or broaden an existing one. Obtain an
explicit decision if migration needs a policy change.

Enabled policy applies to supported SDK connector/user-token transports,
redirects, resolved addresses, and proactive service URLs. Share the validator
with supported SDK downloaders where the scenario uses them. It does not
automatically protect independently created Graph, model, or file HTTP clients.
SharePoint and Blob domains are no longer default allowed hosts; explicitly
select required tenant/account hosts when policy is enabled rather than adding
broad storage-domain exceptions.

## SDK 1.11+: caller policy and proactive delivery

`TokenValidationConfig.allowed_callers` optionally filters verified `azp` claims,
falling back to `appid` only when `azp` is absent. Matching ignores case. Empty
policy or `*` is unrestricted; public/government Bot Framework issuers are exempt
from this extra filter, not JWT validation. Preserve the application's policy;
do not invent caller restrictions or replace separate administrative-route
authorization as part of migration.

Proactive continuation requires a non-anonymous identity with incoming `aud`
or fallback `appid`, plus a complete reference including channel ID, agent ID,
service URL, and conversation ID. Retain the trusted identity/addressing needed
for background delivery from the incoming turn. Do not fabricate claims from
untrusted activity fields or bypass validation to keep an anonymous test passing.
If the source relies on anonymous proactive delivery, report an incompatibility
requiring a decision. Keep background-task cleanup and injected offline services.

## Verification

Run the selected sample's existing full validation after migration. Exercise
actual root-bound options and JWT policy, credential-free readiness, rejected
anonymous messages when configured, and the scenario's routes/invokes.
For enabled outbound policy, test an allowed and a rejected destination.
For proactive scenarios, test valid addressing/identity and rejected incomplete
or anonymous continuations without live token acquisition.
Use the synchronization validator when running within synchronization; do not
edit generated samples or replace protected contracts from a skill-maintenance
session. Separate local checks from live authentication and channel validation.
