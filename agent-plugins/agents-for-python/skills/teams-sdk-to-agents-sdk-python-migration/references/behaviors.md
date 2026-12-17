# Behavior preservation by sample family

Use the union of pinned source behavior and the caller's parity requirements. Record each
behavior's source symbol, destination symbol, protected test, and manifest/setup impact.
An unresolved SDK gap needs exact evidence and options; omission is not parity.
The named helpers and policies below describe the seven repository synchronization
targets. Customer applications keep their own backends, public interfaces, storage
and caller-approved policies.

## Repository application interfaces

Each target exports `src.agent.create_agent(configuration, connection_manager, ...)`
returning an SDK `AgentApplication`, and import-safe `src.start_server.create_web_app()`.
The latter loads SDK environment configuration and constructs the normal configured host.

| Target | Explicit service/test seam |
| --- | --- |
| agent-targeted-messages | Host-owned `src.reminders.ReminderService(*, now=time.time, schedule=None)` passed as `reminders=`; optional async `reaction(context, operation, message_id, type)` |
| bot-attachments | Host-owned `src.uploads.UploadService(*, download=download_attachment, upload=upload_to_onedrive)` passed as `uploads=` |
| bot-message-extensions | Optional async `search(query)`; default `src.wikipedia.search_wikipedia(query)` |
| bot-meetings | Optional async `meeting_info(context, id)`, `transcript(context, resource, user)`, and `wait(seconds)` |
| bot-task-modules | Optional `endpoint` for served dialog URLs |

Both resource owners expose idempotent async `close()` and are wired directly into
host cleanup. `UploadService.wait()` drains its tracked work for contracts. The
protected harness owns these instances too; keep their state/cleanup off SDK application
objects. The reminder scheduling override accepts an async callback and seconds and
returns a cancellation callable; the normal implementation uses asyncio.
The reminder owner implements creation, lookup/listing, cancellation, snooze,
delivery and shutdown; the application factory only composes SDK objects and thin
routes. Put card builders in their own cohesive module. Use one authoritative
scheduled-handle registry rather than parallel task/cancellation sets plus a
cancellation field on every reminder. Split feature modules before any source file
reaches 500 physical lines; the trusted project check rejects oversized files.
Retain native tasks in that registry until they finish, including after a public
cancel request. `close()` must await already-cancelling delivery work and its async
cleanup; requesting cancellation is not completion. Make cancellation idempotent
so shutdown does not interrupt an already-running cleanup with another cancellation.

## Cards

Preserve card-action and toggle-visibility commands, matching order, nested forms, initially
hidden elements and visibility IDs. Cover name submission, missing names, invoke status/body,
and fallback help advertising both commands. Align manifest titles and README surfaces.

## AI messages

Preserve AI labels, sensitivity and feedback metadata, and complete citation fields including
claim/source URL, keywords and card. Test overlapping keyword precedence. Feedback must retain
both reaction and feedback content. Unknown input returns stable help.

## Message extensions

Preserve Wikipedia command IDs, adaptive results, sanitized snippets, thumbnail previews and
empty/unknown-command responses. Unfurl the requested URL. Match supported link domains,
including en.wikipedia.org where configured. Preserve query/link response envelopes, compose
instructions, help and command contexts.
The default Wikipedia helper uses HTTPX, validates root/query/search shapes, and returns
an empty list for HTTP/JSON failures. Keep SDK query dispatch and serialization active
when injecting the search service. Unknown commands return the source no-results message.

## Task modules

Preserve adaptive input, custom form and multi-step launch actions. Fetch must return the right
card or custom/fallback URL, and the server must actually serve the custom page. Carry the
name into the email step and preserve completion messages and submission envelopes. Describe
dialog actions accurately rather than presenting them as slash commands.
The released task-module selectors read `activity.value.data.verb`; keep action IDs
`adaptive_card`, `custom_form` and `multi_step_form` there, alongside submitted values.
Serve `/customform` and align its fallback URL.

## Attachments

Retain downloaded bytes, names, sizes and consent context. Acknowledge acceptance before slow
upload, then continue proactively and send file info. Keep required upload headers and error
handling; clear pending data on decline/failure. Track background work for shutdown. Preserve
help, file manifest flags and configuration requirements.
Keep `src.files.download_attachment(url)` and `upload_to_onedrive(url, content)` async.
Retain Content-Type, Content-Length and Content-Range headers. A real SDK continuation
with audience-mapped credentials and a `28:<GUID>` channel recipient must complete the
upload and file-info response using the configured application's identity.

## Meetings

Retain titles, timestamps, join actions and participant roles. Ignore agent-only participants
without AAD user IDs. Preserve Graph identifiers through typed conversion; cover missing
metadata and join-URL/resource fallback. Keep transcript delay/retry, newest selection, Graph
route, VTT parsing and unavailable fallback. Document subscriptions and reflect required RSC
permissions and webApplicationInfo in the manifest. Mock Graph transport without replacing
the real Teams SDK route wrappers.
Keep `get_meeting_transcript(graph_client, resource_id, user_id)` and `parse_vtt(text)`
in `src/transcripts.py`. Use the source beta users/onlineMeetings/transcripts route,
newest metadata and `Accept: text/vtt`. Preserve the 30-second initial delay, 10-second
retries and three attempts. The transport contract uses real Graph/Kiota with HTTPX
responses, not a replacement for primitive deserialization.

## Targeted messages

Preserve mentioned reminder creation, private confirmation and delayed delivery to the captured
recipient/conversation. Scope lists and cancellation ownership to the user. Card cancel,
dismiss and snooze must acknowledge invokes and cancel timers. Suggested-action invokes share
text routing; help retains suggestions, AI labels and targeted prompt-preview metadata.

Reaction commands choose quoted-message ID, reply ID, then current-message ID. Preserve slash
restrictions, actual Teams transport, added-reaction acknowledgement and removal behavior.
Reject invalid/overflow times without scheduling. Separate application instances must not share
reminder state. Cancel background tasks on shutdown and document in-memory restart limitations.

Use thin Teams-aware message/reaction routes and SDK Action.Execute handlers. Keep the
separate suggested-action invoke route and supported `Action.Submit` suggested-action
type. Use normal model construction rather than `model_construct()`.

The approved repository policy is `0 < delay <= 2_592_000` seconds (30 days) for new
reminders and snooze; snooze minutes must be a positive integer no greater than 43_200.
Reject zero, booleans, invalid and overflowing values without scheduling. Remove only
the matched scheduling expression, preserving later time expressions in the description.
Bound or catch numeric-string conversion failures for creation and snooze, including
strings beyond CPython's integer-conversion limit; do not raise the interpreter's
global limit to accommodate an invalid reminder duration.

Use the same confirmation/rollback policy for initial creation and snooze: failed
confirmation leaves no newly active reminder or uncancelled timer. Delivery is one-shot,
best-effort and in memory; log failures with exception context, remove the completed/failed
entry and document no automatic retry. Do not introduce a durable queue for this sample.
Rollback also runs if the confirmation task is cancelled, then cancellation propagates.
`asyncio.CancelledError` is not caught by `except Exception`; preserve cancellation-safe
cleanup, for example with `finally`, without cancelling an unrelated existing reminder.
Only pending reminders appear in the active list. Remove active entries after both
successful and failed delivery. If a snooze action names a still-pending reminder,
validate ownership before replacing it. If its entry is gone after delivery, use the
delivered card's text and duration to create a new reminder for the invoking user;
keeping a delivered reminder active is not needed for card actions.

Preserve normal sends in personal chats and private targeted sends in shared conversations,
including ordinary mention replies. Keep quoted-message/reply/current-message reaction
precedence and the Python removal acknowledgement; use an available sender name before
falling back to `Someone`. Reaction add/remove failures need explanatory user responses.
Dismissal of an already-delivered card is an acknowledgement, not proof that the card was
deleted. Cover delivered-card actions and native scheduler firing, cancellation and shutdown,
not only injected timer callbacks.
