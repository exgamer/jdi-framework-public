# Security: the `/jdi-security` role

Two jobs a diff review does not cover: **a threat model before code** (`design` mode) and **a deep audit of the whole service** (`audit` mode). Rules are shared by all roles: process, shared tags and measures of any development — this file; the direction's measures and tags (for a server — record access, input, injections, authentication, callbacks, files, responses) — the direction's `security` slot, first layer; signs in the stack's code — the stack module's `security` slot, "Signs in code". This role applies them at a different moment, without duplicating them.

| Who | When | What it does with security |
|---|---|---|
| `/jdi-architect` | design | marks the task's sensitive areas in `design.md` |
| **`/jdi-security design`** | after the architect, if there are sensitive areas | threat model → `{TASKS}/<key>/threats.md`: threats, measures, layer, what to test |
| `/jdi-code` | code | implement the measures from `threats.md`; self-check by the measures below and the `security` slot |
| `/jdi-qa` | tests | negative cases from `threats.md` |
| `/jdi-review` | every diff | measures below and the stack's `security` slot + whether the `threats.md` measures are implemented |
| **`/jdi-security audit`** | periodically, before compliance | multi-agent audit of the repository/path — `security-audit.md` |

---

<a id="catalog"></a>
## Security tag catalog

A tag is the essence of a vulnerability; here — tags of any development, the direction's tags — its catalog (slot `security`, "Security tag catalog": for a server — injections, access, authentication, files, responses). Measure — "Measures by topic" (here or in the direction, the topic naming the tag); signs in code — the stack module's `security` slot, "Signs in code", the row with the same tag (chain files — language, framework, SDK — read in order, rows — in the direction catalog's order, a tag row from a file earlier in the chain — a pointer `→ language`; the "Measure" column — the direction topic's anchor, `#secrets`, `#logs` — core topics); the "Signs" column — stacks that describe them (none — search by essence and measure). Level — only in the catalog's "Level" column (O-24; other tags — `review-tags.md` and slot `review.tags`); level rules for all security catalogs: <a id="unconfirmed"></a>a confirmed finding — [SECURITY], always CRITICAL, in new and inherited code alike (`review.md`, "Order", item 3a); not unambiguously confirmed (no user input in the dangerous spot) — [WARNING] with a risk explanation, not [SECURITY]; covered by what stands in front — [INFO] ([#front](#front)).

| Tag | Level | Essence | Signs |
|---|---|---|---|
| `shared-secret-reused` | [SECURITY] | one secret authenticates every client, device or service of a link (all terminals, all partners share a key): one leak opens all and none can be revoked alone | — |
| `cross-service-auth-missing` | [SECURITY] | a route another service or app of the same system calls accepts requests without authentication (the service's other routes require it, or the link crosses a trust boundary): anyone who reaches the network calls it as that service; found on a system map edge (`tools/map/system.py`) or by reading both sides | — |
| `cross-service-permission-mismatch` | [SECURITY] | services or apps of one system read a role or a permission differently (a role allowed an action on one side, not on the other; one service trusts another's decision instead of checking with the data owner); a check only in a client's UI — `client-only-authorization`; rule — slot `checklist`, `#between-services-state` | — |
| `hardcoded-secret` | [SECURITY] | a secret as a literal in code or config instead of env/vault | Go, PHP |
| `secret-in-build-artifact` | [SECURITY] | CI bakes a secret into an artifact or image layer | Go, PHP |
| `weak-crypto` | [SECURITY] | weak password hash or a predictable token generator | Go, PHP |
| `sensitive-data-in-logs` | [SECURITY] | personal data and secrets in logs, traces, log tables | Go, PHP |
| `personal-data-plaintext` | [SECURITY] | a document number, financial or special personal data stored unencrypted, or personal data sent without TLS | — |
| `personal-data-overshared` | [WARNING] | a response, call, event or export carries personal fields the receiver does not use | — |
| `personal-data-retention-missing` | [WARNING] | personal data kept with no retention period or no deletion job | — |
| `dependency-risk` | [WARNING] | the lockfile is not committed or out of sync; a new dependency with known vulnerabilities (the ecosystem's audit) or an existing one with a vulnerability the code reaches (`tools/deps/audit.py`), unmaintained, or a near-name of a popular package (rule — slot `patterns` (`code-dependencies`)) | — |
| `dependency-confusion` | [SECURITY] | an internal package name can resolve from a public registry: no scope or namespace bound to the private registry, a fallback to the public index, the name not reserved publicly | — |
| `install-scripts-unrestricted` | [WARNING] | CI or a build installs packages with their lifecycle scripts on (npm/yarn `postinstall`) without an allowlist of packages that need them | — |
| `prompt-injection` | [SECURITY] | untrusted content (user input, a document, a web page, an email, a tool result, a retrieved chunk) reaches a model that calls tools or whose output drives an action, mixed with instructions and without limiting what it can trigger | — |
| `llm-excessive-agency` | [SECURITY] | an agent's tools have more rights than the task: no tool allowlist, service credentials instead of the user's, a destructive or money action without human confirmation | — |
| `llm-output-trusted` | [SECURITY] | model output goes into `eval`, SQL, a shell, HTML, a URL, a file path or a privileged call without the validation applied to user input | — |
| `llm-prompt-data-leak` | [SECURITY] | a secret or another user's data is put into a prompt or a system prompt, or prompts and completions with personal data are logged or sent to a provider without masking | — |
| `rag-access-unscoped` | [SECURITY] | retrieval (vector or keyword search) returns chunks without filtering by the actor's permissions and tenant: the model answers with someone else's documents | — |
| `llm-unbounded-consumption` | [WARNING] | a model call or agent loop without a per-user rate limit, token budget, step or tool-call limit and timeout | — |
| `llm-version-unpinned` | [WARNING] | a floating model alias in production, prompts not versioned in git, a change of model or prompt without an evaluation run; a model, weights or plugin from an unverified source | — |
| `dns-rebinding-host-unchecked` | [SECURITY] | a local server (`127.0.0.1`, `localhost`) answers a request with any `Host`: a site whose name resolves to the loopback address reads and calls its API | — |
| `local-port-impersonation` | [SECURITY] | a client (a desktop shell, an extension, a CLI) sends a secret to a local port without proof that its own server listens there: a process that took the port first gets the secret | — |
| `untrusted-repo-exec` | [SECURITY] | a local tool runs code or config it does not control: a script of an observed repository, a repository's git config naming a program (`core.fsmonitor`, a pager, `gpg.program`), a CLI startup file (`~/.sqliterc`) | — |
| `terminal-escape-injection` | [SECURITY] | data with control characters reaches terminal output or a shell command the user copies: escape sequences change the terminal (OSC 52 writes the clipboard), the end of bracketed paste (`ESC [201~`) runs the rest of a pasted line | — |

<a id="review-use"></a>
## How to apply in review

- Check regardless of component type: a vulnerability checklist, not an architecture rule.
- A confirmed finding — level per the catalog (here or in the direction), a separate report section (`review.md`, "Report") and **always** verdict **CRITICAL**, however many other findings there are.
- Not unambiguously confirmed — [#unconfirmed](#unconfirmed); covered in front of the service — [#front](#front); the direction and stack have no wording of their own.
- A catalog tag without a row in the stack's "Signs in code" — search by the tag's essence and the measure below.

<a id="front"></a>
## What stands in front of the service

A finding whose risk depends on who reaches the service over the network — rate limit and brute force, unauthenticated costly work, a route without authentication between services, TLS, security headers, body size and slow clients, IP filtering, API docs — is checked against what is in front and around it: Kubernetes ingress and its annotations, an API gateway, a WAF, a service mesh, a NetworkPolicy, the cloud load balancer, the network zones, the egress NAT. Source — the deploy files of the repository or of the system (Helm, manifests, gateway config), the infrastructure summary (`systems.py infra-show`, [systems.md#infra](systems.md#infra)) or the user's answer, not a guess. Both directions:

- A measure there covers exactly this risk — **[INFO]** with «covered at <where>» (the risk rests on the environment, the report shows it).
- The environment amplifies the risk — a higher level with «amplified by <where>». Example: a shared egress NAT is in others' allow lists — SSRF through it reaches their closed stands. Another — a flat network. The level stays inside the tag's catalog row. Above it — another tag or a `rules-log.md` row.

Nothing found and neither the deploy nor the summary in sight — a question in the shared list, not a finding; the level does not move. The environment does not lower access to others' data, business logic, injections and secrets: a WAF does not check whose record it is.

<a id="measures"></a>
## Measures by topic

A measure — what must be in the code of any stack; here — measures of any development (secrets, cryptography, build, logs, dependencies, LLM and agent features, local tools), the direction's — its "Measures by topic" (slot `security`). How a measure looks in a stack (which calls violate, which close it) — the stack module's `security` slot, "Signs in code", "Measure" column — the topic anchor. A measure's layer — slot `security`, "Measures by layer".

<a id="secrets"></a>
### Secrets, cryptography, build

- **Secret in code** (`hardcoded-secret`): key, password, token, private key, connection string — from env or vault, not a literal in code and config; also configs with keys generated once and committed.
- **One secret per client** (`shared-secret-reused`): each client, device or partner of a link has its own key or token, revocable alone; a key shared by all — a finding even when stored well.
- **Secret in the image** (`secret-in-build-artifact`): a secret CI puts into the build context (registry token, package manager auth file, key for private dependencies) is excluded by `.dockerignore` or removed before `COPY` — otherwise it stays in an image layer, even if not in git.
- **Cryptography** (`weak-crypto`): passwords — a slow password hash (bcrypt, argon2), not `md5`/`sha1`; tokens, sessions, passwords — a cryptographic random number generator. bcrypt uses only the first 72 **bytes** of a password: the maximum length is counted in bytes of the encoded string, not characters (a multibyte password reaches 72 bytes sooner), a longer one is rejected with 422, not silently cut.

<a id="logs"></a>
### Logs

- **Logs** (`sensitive-data-in-logs`): secrets in URLs count too — OAuth `code` and `state`, signed links and reset tokens in a query reach the reverse proxy's access log, mask them there; the whole request body, password, token, card number, photo and biometrics (base64 in a request field to an external integration, saved into a log table) — masked before writing to the log, trace and log table; personal data (license plate, phone, full name) in a new log line — a finding, even if neighboring logs do the same (`review.md`, item 3b). Cross-check: the neighboring integration for another provider masks the same field and this one does not — a strong signal. A secret in a function argument reaches the exception trace, then the log and error tracker — mark such parameters with the language's means of hiding the value in the trace. Free text of a partner or provider (an acquirer's error message, a status comment) — the same: before the log and the error tracker mask runs of 12 and more digits (card, IIN), phone numbers and control characters, and put it into the event's extra data, not its title. A journal of external calls masks phones in every string value of the body, not only in keys like `message` (a false hit in a journal is acceptable, a leak is not). A library middleware that logs or reports request headers and body is checked by its source for what it masks: a secret header it does not mask (CSRF token, API key, signature) — masked by own code before it, or the library is not used on that route.

<a id="personal-data"></a>
### Personal data

- Field names — `core/pd-fields.json`; a match is a candidate, confirm it by the code. Document numbers, financial and special data — encrypted at rest, a card number — not stored (`personal-data-plaintext`); sent only over TLS; only the fields the receiver uses (`personal-data-overshared`); a retention period and a deletion job per kind (`personal-data-retention-missing`); logs — [#logs](#logs).

<a id="dependencies"></a>
### Dependencies and registries

Choice, lockfile and updates — slot `patterns` (`code-dependencies`), tag `dependency-risk`.

- **Dependency confusion** (`dependency-confusion`): internal packages live under a scope or namespace bound to the private registry (npm `@org:registry=` in the committed `.npmrc`, a Composer repository with `canonical: true`, Python `--index-url` to the private index, not `--extra-index-url`); the build never falls back to the public registry for an internal name; an unscoped internal name — reserved in the public registry. Why: the resolver prefers the highest version, and anyone can publish one publicly.
- **Install scripts** (`install-scripts-unrestricted`): CI installs with lifecycle scripts off (`npm ci --ignore-scripts`, `ignore-scripts=true` in `.npmrc`) or with an allowlist of packages allowed to build (pnpm `onlyBuiltDependencies`); a package that needs its script — named in that list. Why: an install script runs with the job's token and secrets before any test.

<a id="llm"></a>
### LLM and agent features

Code that calls a model or runs an agent with tools, in any direction. Reference — OWASP Top 10 for LLM Applications 2025. A provider key is a server secret: never in a client (web, mobile, desktop) — calls go through own server, which applies the measures below (`hardcoded-secret`; client form — the client direction's slot `security`).

- **Untrusted content is data** (`prompt-injection`): user input, documents, web pages, emails, tool results and retrieved chunks are passed in a delimited data part, never concatenated into instructions or the system prompt; no prompt wording is a control — the model may follow injected text anyway, so what it can trigger is limited by the measures below. Indirect injection (a page or file the agent reads) counts as user input.
- **Tools with least privilege** (`llm-excessive-agency`): a fixed allowlist of tools per feature, each with a narrow typed schema; a tool acts with the user's identity and scope, not service credentials; arguments are validated by the tool like a request body; a destructive, money, sending or permission-changing action — only after the user confirms the exact action on screen. A step that read untrusted content does not then call such a tool without confirmation.
- **Output is untrusted** (`llm-output-trusted`): model output is input — no `eval`, no shell, SQL, HTML, URL, file path or redirect built from it without the same validation and escaping as user input; structured output — parsed against a schema, rejected on mismatch; links and images in rendered output — checked against an allowlist (markdown images exfiltrate data through the URL).
- **What goes into a prompt** (`llm-prompt-data-leak`): no secrets, keys or connection strings in prompts and system prompts (assume the system prompt leaks); only the current user's data; prompt and completion logs — masked like other logs (`#logs`), retention set, and the provider's data-use and retention terms decided in `design.md`.
- **Retrieval by permissions** (`rag-access-unscoped`): each indexed chunk carries its owner and access attributes; the retrieval query filters by the actor's tenant and permissions in the store query itself, not after generation; a revoked permission or a deleted document leaves the index.
- **Cost and abuse limits** (`llm-unbounded-consumption`): per-user and per-tenant rate limits, a token budget per request and per period, a cap on agent steps and tool calls, a timeout, an input size limit; exceeding a limit stops the run with a clear error.
- **Versions** (`llm-version-unpinned`): a pinned model version in production config; prompts in git next to the code; a change of model or prompt passes an evaluation set (including injection cases) before release; models, weights, plugins and MCP servers — from verified sources, pinned like dependencies.

<a id="local-tools"></a>
### Local tools: localhost servers, CLI, desktop shells

- **Host check** (`dns-rebinding-host-unchecked`): every request's `Host` is exactly a name of the listening address with its port (`127.0.0.1:<port>`, `localhost:<port>`), otherwise 403 before any work; no `Access-Control-Allow-*` in responses; `OPTIONS` refused. Binding to loopback does not stop a browser.
- **Own server on the port** (`local-port-impersonation`): the server listens on an explicit `127.0.0.1:<port>` without `SO_REUSEPORT`; after a successful listen it prints one readiness line with the actual address. The client sends no request and no secret before it reads that line from its own child process; no line in time — an error window.
- **Untrusted repository** (`untrusted-repo-exec`): a tool that reads repositories or folders it does not own runs no script from them until the user marks the root trusted (by id, not a path from the client); the framework's own host runners — by `untrusted_code` of `.jdi/settings.json` (`tools/guard/untrusted.py`: `lint.py`, `selfcheck.py` refuse a folder on the list; `lint.py --layers` — static, runs none of its code, allowed). Git — `--no-pager -c core.fsmonitor=false -c log.showSignature=false`, `GIT_TERMINAL_PROMPT=0`, `--` before paths; `diff`/`log -p` — `--no-ext-diff --no-textconv`; a filter driver from `.gitattributes` (`git check-attr filter`) runs its `clean`/`smudge`/`process` command on `status`, `diff`, `checkout` — each driver emptied: `-c filter.<drv>.clean= -c filter.<drv>.smudge= -c filter.<drv>.process=`. Other CLIs — without user startup files (`sqlite3 -init /dev/null` on every run, `-readonly`). An interpreter — by an absolute path, not from `PATH`.
- **Terminal output** (`terminal-escape-injection`): control characters (U+0000–U+001F, U+007F, U+0080–U+009F) and bidi characters are removed from every text field before terminal output. A command for the user to copy — each argument single-quoted (`'` → `'\''`); a value with control characters — no command is built.

---

## Sensitive areas (when `design` mode is needed)

The task touches at least one:
- authentication/authorization: new routes, permissions, roles, middleware, JWT, sessions, OTP;
- access to data with an owner/tenant (parking, organization, building, company…): a new list, search, dashboard or `show/update/delete` by ID, or a change to who sees or edits what (scope, ownership check, owner filter); an edit of such an endpoint that keeps its access logic (a response field, validation, formatting) — not a sensitive area for the route (the short path stays): on the full path — the short form of `threats.md` ([#threats-short](#threats-short)), on the short path — the reviewer checks in the diff that the scope, ownership check and owner filter are unchanged (changed — the full path); that the logic is kept is checked, not assumed;
- money: payment, refund, charge, autopayment, fiscalization, balance;
- incoming integrations: webhooks, gateway callbacks, hardware (parking equipment, access control), partner APIs;
- outgoing integrations with secrets, keys, signatures;
- personal data: phone, IIN, license plate, photo/biometrics, cards;
- files: upload, download, paths;
- config, secrets, CI/Dockerfile, deploy, publishing API docs; a script or test harness that drops or recreates databases;
- an LLM or agent feature: a model sees user or external content, calls tools, or retrieves documents;
- a local tool: a localhost server, terminal output, running code or config of other repositories;
- protocols: a GraphQL schema, WebSocket/SSE channels, OAuth/OIDC login or tokens, BaaS rules (Supabase, Firebase).

None — no `design`; the developer's self-check and review cover security.

<a id="threats-short"></a>**Short form of `threats.md`** — the only area is access to data with an owner (and new routes to it) via the existing scope and middleware of neighboring handlers, with no new permissions, roles or visibility rules: a line "Areas: … (short form)" and a measures table over the questions "Who can call?", "What limits the actor?", "Input references other records", for writing routes — "What is written to the DB from the request?" (mass assignment: changing `tenant_id`, `owner_id`, owner fields); no other questions and no "Decisions". Full form — with new permissions and roles, a visibility rule, money, webhooks, files, personal data, secrets.

A `/jdi-fix` bug fix within the contract — no `design`, even in a sensitive area: the developer and review check the fix by the measures above and the stack's `security` slot (`bugfix.md`, "Boundaries"). Restoring a check the contract already implies (record ownership, owner scope, an existing permission — `broken-access-control`, `tenant-scope-missing`) — a bug fix; new or different permissions, roles, middleware, a new visibility rule — a contract change: `/jdi` with `design`.

## `design` mode — threat model

**Input:** `{TASKS}/<key>/design.md`. Read: this file (tag catalog, "Measures by topic"), slot `security` (the direction's catalog and measures, the stack's "Signs in code" and "Measures by layer"), slot `architecture` (`integrations`), slot `patterns` (`idempotency`, `outbox`), slot `sdk.capabilities` (ready mechanisms: HMAC signature, JWT, rate limit…). Look how the project solved the same in a neighboring module/gateway — measures repeat its form.

**Pass over each endpoint / consumer / scenario of the task:**

| Question | Threats (catalog tags) | Measure (section "Measures by topic") |
|---|---|---|
| Who can call? Which middleware? | `missing-auth-middleware`, `fail-open-authorization`, `fail-open-external-check`, `authz-cache-stale`, `actor-from-client-header`, `client-routing-header-trusted`, `session-not-revoked`, `unauthenticated-costly-work` | neighboring handlers' middleware — "Authentication and permissions"; costly work before authentication — "Brute force, rate limit, account enumeration" |
| What limits the actor? Is the scope derived by the server or passed as a parameter? Does an import keep the source's restrictions? | `broken-access-control`, `tenant-scope-missing`, `import-visibility-widened` | "Record access and owner scope" |
| A link between services, apps or devices: which trust boundary does it cross (internet, partner, device network, internal), what proves each side — per link: spoofing, tampering, disclosure, denial, elevation? | `missing-auth-middleware`, `unverified-webhook`, `shared-secret-reused` | neighbouring links of the system; "Secrets, cryptography, build" |
| Incoming callback: what proves authenticity? What blocks a replay? | `unverified-webhook` | "Incoming callbacks"; form — as in the neighboring gateway |
| Money and limits: repeat, race, whose amount? | double charge, payment/limit bypass (slot `security`, "Measures by layer"; slot `patterns` (`concurrency`), slot `patterns` (`idempotency`)) | idempotency by external ID + unique index; amount from the server, not from the request; status transition with a check of the current one |
| Does input reference other records or resources by id (related object, attachments, files)? | `cross-scope-reference` | "Ids of other records in input" |
| What is written to the DB from the request? | `mass-assignment`, `dynamic-mass-assignment` | "Write from request" |
| What gets into logs, responses, Sentry? | `sensitive-data-in-logs`, `internal-details-leak` | "Leaks: logs and responses" |
| A gateway or proxy: which upstreams get the user's credentials? | `gateway-credential-scope-unbounded`, `client-routing-header-trusted` | "Outgoing requests: URLs from input, TLS, redirects"; routing headers — "Authentication and permissions" |
| Input into SQL / a command / a query text / a chat message / a path / a URL? | `sql-injection`, `command-injection`, `query-text-injection`, `chat-markup-injection`, `path-traversal`, `ssrf`, `credential-forwarding-on-redirect`, `open-redirect` | "Injection and deserialization", "HTML and chat markup output, CSRF", "Files and archives", "Outgoing requests: URLs from input, TLS, redirects" |
| Brute-forcing something guessable (login, OTP, reset, promo code, coupon, confirmation code, invite)? | `missing-rate-limiting`, `spoofable-rate-limit` | "Brute force, rate limit, account enumeration" |
| Does the response reveal whether an account exists (login, reset, registration)? | `user-enumeration` | "Brute force, rate limit, account enumeration" |
| Secrets and build? | `hardcoded-secret`, `secret-in-shared-cache`, `secret-stored-plaintext`, `secret-in-build-artifact`, `test-auth-backdoor` | "Secrets, cryptography, build"; test bypass — "Authentication and permissions" |
| Files? | `insecure-file-upload`, `path-traversal` | "Files and archives" |
| A script, stand or test harness drops or recreates a database, schema or volume? | `destructive-db-op` | "Destructive database operations" |
| What stands in front of the service (ingress, gateway, WAF, mesh, NetworkPolicy) — [#front](#front)? | the level of the network-dependent tags above | deploy files, the infrastructure summary or a question in «Decisions needed» |
| A public input or a callback with a response deadline: who holds the connection, what reads the body before us? | `missing-server-timeouts` | "Slow clients and request size" |
| API docs on prod? | `api-docs-exposed` | "API documentation" |
| A model sees untrusted content, calls tools or retrieves documents? | `prompt-injection`, `llm-excessive-agency`, `llm-output-trusted`, `llm-prompt-data-leak`, `rag-access-unscoped`, `llm-unbounded-consumption` | "LLM and agent features" |
| A localhost server, terminal output, code or config of other repositories? | `dns-rebinding-host-unchecked`, `local-port-impersonation`, `untrusted-repo-exec`, `terminal-escape-injection` | "Local tools: localhost servers, CLI, desktop shells" |
| GraphQL, WebSocket/SSE, OAuth/OIDC, BaaS rules? | `graphql-query-unbounded`, `graphql-field-authz-missing`, `realtime-channel-unauthorized`, `websocket-origin-unchecked`, `oauth-flow-weak`, `client-oauth-flow-weak`, `auth-callback-hijackable`, `baas-rules-missing`, `baas-privileged-function-unchecked` | the direction's "Measures by topic": GraphQL, Realtime channels, OAuth and OIDC, BaaS |

**Output — `{TASKS}/<key>/threats.md`:**

```markdown
# Threats and measures — <key>

Areas: <from the list above>

| # | Where (endpoint/scenario) | Threat | Tag | Measure (what exactly to do in code) | Layer | Test |
|---|---|---|---|---|---|---|
| Th1 | PUT /admin/tariffs/{id} | someone else's tariff by ID | broken-access-control | scope by the actor's parking_ids in the select by id | repository | 404 on a tariff of someone else's parking |

## Decisions needed from the user/product
- …
```

- The only `## ` heading — «Decisions needed…» (`result.py check` holds others).
- Threats are numbered `Th1…` — `S*` are taken by `requirements.md` scenarios, `T*` — by `plan.md` tasks.
- A measure is concrete and verifiable ("scope by the actor's `parking_ids` in the select by id"), not "ensure security".
- A measure — what to do and which test checks it; location — only the layer, no file, function or package: the architect picks the file by the layer's contents (slot `structure`).
- A measure's layer — per the stack's `security` slot, "Measures by layer" (Request — format only, no SQL; existence — service/workflow; uniqueness — index + service). A legacy measure is not carried over as is (`legacy-refactor.md`, "What carries over from legacy"); nor are measures "for later tasks".
- A measure absent from the rules/SDK that has to be invented — a gap: a question to the user (`core/principles.md`); in `/jdi` auto mode — into the shared Phase 2 question list.
- Product threats (e.g. repeat payment policy) — into "Decisions needed", not silently solved in code.
- Measures enter `plan.md` as part of tasks (or a separate wave 0 task for a shared mechanism — middleware, signature check); a mechanism task — without files, the architect assigns them (`skills/jdi-architect/SKILL.md`, Step 4, "Layer contents").

## New vulnerability classes

A threat not in the catalog above or in the stack's `security` slot (found in design or audit) — a line in `rules-log.md` (type `gap`, proposal "framework": tag and essence — the catalog above, measure — "Measures by topic", signs — the stack's `security` slot, "Signs in code"). Once decided at the log review, regular review catches it too.
