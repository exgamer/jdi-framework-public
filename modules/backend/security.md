# Direction backend security

Server measures and tags on top of the core process (`approaches/process/security.md`: threat model, modes `design` and `audit`, level rules, «How to apply in review», measures of any development — secrets, cryptography, build, logs). Here — any server stack: record access and owner scope, input, injection, outgoing requests, HTML output, authentication, brute force, callbacks, files, destructive database operations, responses, API docs, GraphQL, realtime channels, OAuth/OIDC, BaaS rules. Signs in code — the stack module's slot `security`, «Signs in code», column «Measure» — the topic anchor below. A module does not weaken core measures.

<a id="catalog"></a>
## Security tag catalog

Tag — the vulnerability. Level — only in column «Level» (O-24); level rules, incl. for an unconfirmed finding, — the core catalog header (`approaches/process/security.md`, «Security tag catalog», `#unconfirmed`). Measure — «Measures by topic» below; column «Signs» — stacks that already describe them.

| Tag | Level | Essence | Signs |
|---|---|---|---|
| `sql-injection` | [SECURITY] | input is concatenated into SQL instead of placeholders | Go, PHP |
| `command-injection` | [SECURITY] | an OS command is built from input without escaping and an allowlist; a shell arithmetic `$(( ))` over an unchecked variable (a value `a[$(cmd)]` runs `cmd`) | Go, PHP |
| `query-text-injection` | [SECURITY] | a value (input, a stored value, another system's data) goes into the text of a query language — JQL, CQL, a search syntax, a filter of another system, a query translated between languages — without the target's quoting and escaping | — |
| `ldap-injection` | [SECURITY] | an LDAP filter or DN is built from input without escaping (filter values — RFC 4515, DN parts — RFC 4514), or a bind with an empty password is accepted as a login (an unauthenticated bind succeeds) | — |
| `argument-injection` | [SECURITY] | input passed as a separate command argument can start with `-` and is read as an option (`git`, `curl`, `tar`, `ssh`, `find`, `rsync`): no `--` before positional arguments, no check of the leading character | — |
| `header-injection` | [SECURITY] | input with CR/LF goes into a response or mail header (`Content-Disposition` file name, `Subject`, `To`) — a forged header or a split response | — |
| `tls-client-insecure` | [SECURITY] | service code connects to a service or directory with TLS checks off (`InsecureSkipVerify`, any certificate accepted), allows a version below TLS 1.2, or falls back to plaintext when StartTLS (SMTP, LDAP) or LDAPS fails or is not offered; a DB client mode that falls back to plaintext or skips server verification (libpq `allow`, `prefer`, `require`) outside local | — |
| `ssrf` | [SECURITY] | outgoing request to a URL/host from input without checking scheme, host and the address actually connected (DNS rebinding, `0.0.0.0/8`, a proxy from the environment, a redirect) | Go, PHP |
| `credential-forwarding-on-redirect` | [SECURITY] | an outgoing request follows a redirect to another host with `Authorization`, a cookie or a secret header (API key, token) | Go |
| `gateway-credential-scope-unbounded` | [SECURITY] | a gateway or proxy attaches the user's credentials (a token from a cookie or the session) to a request to any upstream, not only to upstreams from an explicit per-route list | — |
| `chat-markup-injection` | [SECURITY] | user text goes into a chat or messenger message (Slack, Mattermost, Teams, Telegram) without escaping its markup: a mention of everyone (`@channel`, `<!here>`), a link to a foreign site in the service's name, a broken message | — |
| `path-traversal` | [SECURITY] | a file path from input (incl. an archive entry name) escapes the base directory | Go, PHP |
| `open-redirect` | [SECURITY] | redirect to a URL from the request without checking it is relative or in an allowlist | Go |
| `insecure-deserialization` | [SECURITY] | untrusted data is deserialized into an arbitrary type | Go, PHP |
| `xss` | [SECURITY] | input is output into HTML without escaping | PHP |
| `csrf` | [SECURITY] | a state-changing route without CSRF protection; a pre-session token tied only to a server record, not to the browser | PHP |
| `mass-assignment` | [SECURITY] | a model is written from the raw request bypassing the allowed field list | PHP |
| `dynamic-mass-assignment` | [SECURITY] | the model or field name to write is taken from the request without an allowlist | Go, PHP |
| `put-resets-privileged-flag` | [SECURITY] | a generic `update` resets or grants a permission flag bypassing a separate operation | PHP |
| `role-self-escalation` | [SECURITY] | an actor edits their own role, grants permissions they lack or edits a user above their level | — |
| `broken-access-control` | [SECURITY] | a resource by ID is read or changed without checking it belongs to the actor | Go, PHP |
| `tenant-scope-missing` | [SECURITY] | owner scope is an optional client parameter instead of derived by the server; incl. a scope parameter in a signature with an "unrestricted" default reachable by input (without input — `scope-param-defaults-unrestricted`, level — `review-tags.md`) | Go, PHP |
| `import-visibility-widened` | [SECURITY] | an import or sync from an external system drops a visibility restriction there (security level, comment or worklog visibility, a private flag): restricted data becomes visible to all members | — |
| `cross-scope-relation-sync` | [SECURITY] | relation sync affects links outside the actor's scope | PHP |
| `cross-scope-reference` | [SECURITY] | an id of another record or resource in input (single `*_id`, a list of ids — attachments, images, files, related objects) is accepted without checking existence and the actor's scope: a foreign object is linked and read through the link | Go, PHP |
| `personal-link-oracle` | [SECURITY] | a personal link (favorite, subscription, watch) is added to a resource the actor cannot access, or its add or delete answers differently for an existing and a missing resource or link — an existence oracle | — |
| `soft-deleted-membership-grants-access` | [SECURITY] | a soft-deleted membership still grants access | PHP |
| `missing-auth-middleware` | [SECURITY]; a new route with no reason in the MR, incl. service-to-service, — the question "deliberate?" with the answer in the MR; an action administrative by name or description (`cancel`, `force-*`, `refund`…) in a client group with no authentication at all — a direct finding, no question | a new route without authentication where siblings require it | Go, PHP |
| `fail-open-authorization` | [SECURITY] | the permission check allows the request if there is no permission record | Go, PHP |
| `fail-open-external-check` | [SECURITY] | an access, payment or limit check against an external service lets the request through on its error or timeout | — |
| `authz-cache-stale` | [SECURITY] | permissions or roles in a shared cache outlive their change or revocation: no invalidation, long TTL | — |
| `jwt-validation-weak` | [SECURITY] | a JWT is accepted without checking algorithm (an allowlist, never `none`), signature, expiry, issuer or audience | Go |
| `actor-from-client-header` | [SECURITY] | the actor or their scope (user id, company, tenant, IIN) is taken from a request header the client can set, not from the verified session or token | Go |
| `client-routing-header-trusted` | [WARNING] | a header the client can set (canary, version, shard, upstream choice) selects where the service routes its internal calls before the request is authenticated, or is passed on to them as is | — |
| `unauthenticated-costly-work` | [SECURITY] | an unauthenticated request makes the service do costly work — a call to an external service (token check, antifraud), a DB write (journal, audit) — with no limit per client or IP and no cache of the answer | — |
| `test-auth-backdoor` | [SECURITY] | a test authentication bypass (fixed OTP, test logins) is active outside `local`/`testing` | PHP |
| `session-not-revoked` | [SECURITY] | after a password change or reset, a block or a role revocation the account's other sessions and refresh tokens stay valid; an SSO session over an external IdP or directory is reused or refreshed without re-checking the account (disabled, expired, password changed since login) | — |
| `session-fixation` | [SECURITY] | the session id is kept across login or a privilege change; the session cookie lacks the `__Host-` prefix (with it — `Secure`, `Path=/`, no `Domain`), so a sibling subdomain can plant it; with several cookies of the session's name in one request one of them is taken (first or last) | — |
| `missing-rate-limiting` | [SECURITY] | a guessable value is checked without rate limiting: login, OTP, password reset, signup, also promo code, coupon, confirmation code, invite, short token | Go, PHP |
| `external-lockout-dos` | [SECURITY] | login checked against an external directory with account lockout (LDAP, AD, IdP) without own limit below its threshold in its window and a per-account counter — an attacker locks out real accounts | — |
| `user-enumeration` | [SECURITY] | login, password reset or signup answer differently (text, code, size, timing) for an existing and a nonexistent account | Go, PHP |
| `spoofable-rate-limit` | [SECURITY] | the limit is bypassed by IP spoofing or does not count attempts | Go, PHP |
| `cors-misconfigured` | [SECURITY] | CORS allows any origin (`*` or a reflected `Origin`), the `null` origin or a plain `http://` origin together with credentials or for an API with cookie authentication | Go, PHP |
| `unverified-webhook` | [SECURITY] | an external system callback changes state without authenticity verification | Go, PHP |
| `secret-in-shared-cache` | [SECURITY] | a secret (signing key, JWT secret, credentials) in shared Redis — plain or encrypted, incl. inside an entity cached whole (`patterns/cache.md`) | Go, PHP |
| `secret-stored-plaintext` | [SECURITY] | an integration secret (webhook secret, partner token, API key) is stored in the database in plain text, not encrypted | — |
| `destructive-db-op` | [SECURITY] | a drop, truncate, schema recreate or volume removal reaches a database other than the checked one: the checked value differs from the used one, a match by name prefix, a name cut at 63 bytes, a live owner read as dead | Go |
| `service-credential-overprivileged` | [WARNING] | a service's credential to shared infrastructure grants more than it needs: a shared Redis without a per-service ACL user, a mail account reaching all mailboxes, a database owner for runtime | — |
| `internal-details-leak` | [SECURITY]; Go: a technical error (Postgres/Redis driver) as text in `message` via the SDK's `ErrorResponse` — [WARNING] | internal details reach the client: technical error text, trace, paths | Go, PHP |
| `insecure-file-upload` | [SECURITY] | a file is saved under the client's name or extension without checking; type not matched against content; HTML, JS or XML accepted; SVG served inline from the app domain (Stored XSS) | Go, PHP |
| `api-docs-exposed` | [SECURITY] | Swagger UI or the OpenAPI schema is available in prod without authentication | Go, PHP |
| `decompression-bomb` | [SECURITY] | unpacking without a limit on the actual volume | PHP |
| `symlink-following` | [SECURITY] | packing or unpacking follows symlinks | PHP |
| `csv-injection` | [WARNING] | an export cell (CSV, XLSX) starts with `=`, `+`, `-`, `@`, tab or CR from user data — a formula runs in the spreadsheet | — |
| `missing-server-timeouts` | [SECURITY] | a slow client holds a connection or worker: the server has no read timeouts for headers and body, the body is read before its size limit, the response deadline starts in the handler, after middleware that already read the body | Go |
| `graphql-query-unbounded` | [SECURITY] | a GraphQL endpoint without depth and complexity (cost) limits, with an unbounded page size, or unlimited aliases and batched operations per request | — |
| `graphql-field-authz-missing` | [SECURITY] | authorization only at the endpoint or the root query: a nested resolver or a field returns records or sensitive fields outside the actor's rights | — |
| `graphql-introspection-exposed` | [WARNING] | introspection or field suggestions are on in production without authentication | — |
| `query-language-unbounded` | [SECURITY] | a user query language or rule (filter tree, search syntax, recurrence rule) without limits on depth, size, value ranges, expansion count, time or export memory | — |
| `realtime-channel-unauthorized` | [SECURITY] | a WebSocket or SSE connection is accepted without authentication on connect, a subscription to a channel or topic is not authorized per channel, a client message is not authorized per message, or rights are not re-checked on a long connection | — |
| `websocket-origin-unchecked` | [SECURITY] | a WebSocket handshake authenticated by a cookie is accepted from any `Origin` (cross-site WebSocket hijacking) | — |
| `realtime-limits-missing` | [WARNING] | no message size, message rate or connections-per-user limit on a WebSocket or SSE endpoint | — |
| `notification-amplification` | [WARNING] | one operation of a participant with write access (mention, invite, bulk edit, watcher add) sends notifications or emails to many recipients or many times, with no limit per actor and target | — |
| `oauth-flow-weak` | [SECURITY] | the server handles OAuth 2 / OIDC unsafely: as a client — the code exchange without PKCE, `state` or `nonce` not checked, the ID token not validated; as an authorization server — implicit flow allowed, PKCE not enforced for public clients, `redirect_uri` matched by prefix or pattern, a refresh token of a public client not rotated, a client not authenticated, `issuer` taken from `Host`/`X-Forwarded-Host`, the authorize → login → callback chain not tied to the browser, a reused code not revoking the tokens issued from it (the browser side — the web client's `client-oauth-flow-weak`) | Go |
| `oauth-account-linking-unverified` | [SECURITY] | an external login is linked to an existing local account by email without `email_verified` (or by an email a provider does not own) — account takeover; also a placeholder account of an import (its authorship, roles) claimed by an email the source system did not confirm | — |
| `sso-linked-local-login` | [SECURITY] | an account managed by SSO still logs in with a local password left from before the link | — |
| `break-glass-lost-on-link` | [WARNING] | linking by email or a data migration silently removes the local password of the emergency (break-glass) administrator | — |
| `oidc-subject-without-issuer` | [WARNING] | the external identity is stored as `sub` alone, without `iss` — collisions across providers and after a provider change | — |
| `baas-rules-missing` | [SECURITY] | a table, collection or storage bucket reachable by a client SDK with the public key has no row-level security or security rules, or the rules allow more than the owner (`true`, signed-in only for owned data) | — |
| `baas-privileged-function-unchecked` | [SECURITY] | a function with elevated rights (a `SECURITY DEFINER` database function, a server function on the service-role or admin key) acts without checking the caller's identity and rights | — |

<a id="measures"></a>
## Measures by topic

A measure — what must be in any server stack's code; in the stack — slot `security`, «Signs in code»; the measure's layer — same place, «Measures by layer».

<a id="access"></a>
### Record access and owner scope

- **Record by ID** (`broken-access-control`): a resource by ID from path or body is read and changed only with the actor's scope. Scheme — `architecture/layers.md`, «Record ownership by scope — two cases»: owner id from the request — 403 in middleware; by record ID — scope from the context as a service argument and a condition in the repository query, foreign — 404; for update and delete — a scoped read before the write or scope in the write's own condition; cache by ID — scope check after read. Check **each** resource handler separately: often list and read are scoped while update, cancel, delete rely only on a valid ID.
- **List scope** (`tenant-scope-missing`): a list, search, dashboard, report takes the owner entity id as an optional request parameter instead of a mandatory scope the server derives from the actor's permissions. Without the parameter — all owners' data, with a foreign id — foreign data. The field name varies (`tenant_id`, `company_id`, `building_id`, `organization_id`…) — what matters is the role "what the actor is limited by": first find how the service expresses "which entities the actor manages", check against it. The owner parameter is mandatory and checked on the server, not "if passed — filter".
  Forms seen: a list of users or employees by object — no owner filter in input at all, the model has no owner field (compare with the end-to-end field of a sibling model); dashboard and analytics (revenue, turnover) — optional owner id in the report filter; the same hole discloses banking details (account, BIC) via the response, not just service fields. Frequent in multi-tenant services — look for it first.
  Same fail-open in code: a scope parameter in a service or repository signature with an "unrestricted" default — a call forgetting the argument gets everything. Scope — a mandatory argument, super-admin's "unrestricted" is passed explicitly. Not reachable by input — another tag: `scope-param-defaults-unrestricted` (level — `review-tags.md`).
- **Relation sync** (`cross-scope-relation-sync`): "delete all links, insert the set" in a scoped actor operation deletes or changes links to entities outside its scope (admin of building A unlinks an organization from building B). With scope, only links inside the scope are deleted and updated.
- **Personal links** (`personal-link-oracle`): adding a favorite, subscription or watch reads the target in the actor's scope first — inaccessible answers 404 like missing; delete answers the same whether the link exists or not.
- **Role edits** (`role-self-escalation`): not the actor's own role or account, only permissions the actor holds, no user above the actor's level.
- **Bulk operations** (`broken-access-control`): an operation over many records checks access per record inside it (each id in the actor's scope), not once for the request.
- **Summary to a recipient** (`broken-access-control`): a notification or email over objects of several owners — access is checked per object for the recipient; the count in the subject and «and K more» — only accessible objects.
- **Related rows in a predicate** (`tenant-scope-missing`): a list or search condition over related records (links, children — `IS EMPTY`, `=`, counts) counts only related records the actor sees and that are not deleted; otherwise it discloses hidden ones.
- **Soft-deleted membership** (`soft-deleted-membership-grants-access`): membership (organization employee, participant) is checked via a join or subquery to a soft-delete table without the "not deleted" condition — a fired employee keeps access. The "not deleted" condition — explicit in every such query (a low-level query does not apply the model filter).
- **Import from another system** (`import-visibility-widened`): the source's restriction fields are always requested and parsed (Jira `security`, comment and worklog `visibility`); a restriction of any kind, or a field that failed to parse, — restricted (fail-closed). A restricted object with its children and attachments is not imported by default; importing it — an explicit setting, with counts in the preview and the report.

<a id="input-ids"></a>
### Ids of other records in input

`cross-scope-reference`: create or update input carries an id of another record or resource (single `*_id`, parent, a list — images, files, attachments, related objects), and the service writes the link without looking these ids up in the actor's scope — a foreign file gets linked and served in the response; a deleted record's link dangles. Measure — in the service or workflow: each id — a lookup in the actor's scope, a list — one query for the set with scope (`WHERE id IN (…) AND {owner}_id IN (…)`), fewer found than passed — 422 on the field, one text for "missing" and "foreign"; for hierarchies — a cycle check; visibility first, then state (archived, status) — the reverse order discloses a foreign record's state. The scope owner id (`{owner}_id`) is not here: 403 in middleware (`architecture/layers.md`, «Record ownership by scope — two cases»).

<a id="write-from-request"></a>
### Write from request

- **Field list** (`mass-assignment`): only an explicit list of columns from validated input is written — a DTO along the whole write chain, not the raw request or "everything except". A sensitive field (role, admin flag, balance, block, OTP confirmation) is not in a generic write's allowed list. Protection disabled on a shared model ancestor is disabled for all models without their own list.
- **Dynamic name** (`dynamic-mass-assignment`): a model or column name from path or body, a whole map decoded from the request into a write — only via an allowlist of models and fields; otherwise the client passes extras (status, access flag, balance).
- **Permission flag** (`put-resets-privileged-flag`): an access flag (`is_admin`, `can_*`, employee access) in a generic create or update DTO with a "no" default — any save silently revokes it, and the generic update sets "yes" bypassing the role-checked operation. The flag is absent from the generic write's input and columns; a separate operation under its own permission writes it.

<a id="injection"></a>
### Injection and deserialization

- **SQL** (`sql-injection`): input — only via driver or ORM placeholders and bindings, not concatenation or formatting. An identifier cannot be bound (sort column, direction, table): input picks it from an allowlist map (`"created" → "created_at DESC"`), never goes into `ORDER BY` as is. Full-text input (`to_tsquery`) — parsed into plain terms (`plainto_tsquery`, `websearch_to_tsquery`), never operator syntax from the user. Input inside a `LIKE`/`ILIKE` pattern — `%`, `_` and the escape character escaped (with an explicit `ESCAPE` where the database needs it): otherwise `%` matches every row and turns a search into a full scan.
- **LDAP** (`ldap-injection`): a filter value from input — escaped per RFC 4515 (`*`, `(`, `)`, `\`, NUL), a DN part — per RFC 4514, by the library's escape function, not by hand; a bind with an empty password is rejected before the call (the server treats it as an anonymous bind and returns success).
- **OS command** (`command-injection`): a command is not built from input by concatenation and does not go through a shell; the program and values from input — from an allowlist, arguments — as separate parameters. A shell script: a variable from the environment or an argument is checked as digits (`case`) before arithmetic `$(( ))` and numeric tests — a value `a[$(cmd)]` runs `cmd`.
- **Query text of another language** (`query-text-injection`): every value in JQL, CQL, a search syntax or a filter of another system goes through one quoting function of the module (the target's quotes and escape character); a value it cannot express — rejected. A test builds the text from hostile values (a quote, a backslash, an operator word) and parses it back: each value stays one literal.
- **Argument as an option** (`argument-injection`): a value from input passed as a separate argument still becomes an option if it starts with `-` (`--upload-pack=…` for `git`, `-o` for `curl`, `--checkpoint-action` for `tar`): `--` before positional arguments where the program supports it, a value starting with `-` rejected, values from an allowlist or a strict pattern. Why: separate arguments stop shell injection, not option injection.
- **Headers** (`header-injection`): a value from input in a response or mail header — CR/LF rejected; a file name in `Content-Disposition` — `filename*` (RFC 5987) with an ASCII fallback.
- **User query language** (`query-language-unbounded`): a filter tree, search syntax or recurrence rule (RRULE) from the user — limits on depth, node count, value ranges (overflow), expansion count and period, a statement timeout, export streamed with a row cap; a user `OR` — inside parentheses with the scope condition outside.
- **Deserialization** (`insecure-deserialization`): untrusted data is parsed into a known structure (JSON into a type), not into an arbitrary type or the language's native object serialization format followed by a dynamic call.

<a id="outbound-url"></a>
### Outgoing requests: URLs from input, TLS, redirects

- **SSRF** (`ssrf`): an outgoing request to a URL or host from input — only after checking scheme and domain against an allowlist.
  - The host — compared as a parsed part (scheme, host, port), exact and lower-case, no suffix match; a URL with userinfo (`user@host`) — rejected.
  - Every resolved address is checked: loopback, link-local (cloud metadata `169.254.169.254`), the whole `0.0.0.0/8`, unspecified, multicast, broadcast — refused; IPv4-mapped IPv6 reduced to IPv4 first; private networks — by a decision in `design.md`.
  - The check runs again on every connection, in the dialer (DNS rebinding between the check and the connection).
  - A proxy from the environment is off for this client: with `HTTPS_PROXY` the check sees the proxy, not the target.
  - Redirects are off; a needed redirect — each hop checked like the first, `https` only, at most 3 hops.
- **Credentials on a redirect** (`credential-forwarding-on-redirect`): `Authorization`, cookies and secret headers go only to the configured origin. A redirect to another host — without them, and only to an allowlisted host, otherwise not followed. A redirect URL with a one-time token is not logged.
- **Credentials at a gateway** (`gateway-credential-scope-unbounded`): a gateway or proxy attaches the user's credentials only to upstreams from an explicit per-route list. Credentials — e.g. a token from a cookie or the session. Other upstreams get the request without them. The list is in config or code, not built from the request.
- **Limits on a partner's response**: a number that drives behavior (`Retry-After`, poll interval, retry delay, limit, amount, `total`) — lower and upper bounds checked before conversion (overflow), out of bounds — the default, not the value; `total` is not used to allocate memory. Pagination stops on an empty page, on the last-page flag, on a cursor or offset that did not move, and past the expected page count. The response body has a size limit.
- **TLS to other services** (`tls-client-insecure`): certificate and host checks stay on (no `InsecureSkipVerify` or its equivalent), minimum version TLS 1.2; a private CA — a CA file from config added to the client's pool; StartTLS or LDAPS that fails — an error, never a retry in plaintext; a server not offering StartTLS — an error too, not a plaintext session; a DB over a network — `verify-full` (libpq), not `require`.
- **Open redirect** (`open-redirect`): a redirect to a URL from the request — only a relative path or an allowlisted address. A URL from a partner's response handed to the client (a receipt, a payment page) — `https://` only, the partner's host when it is known.

<a id="html-output"></a>
### HTML and chat markup output, CSRF

- **XSS** (`xss`): input and external API data is output into HTML escaped by default; unescaped — only with an explicit reason and sanitization.
- **Messages to chats** (`chat-markup-injection`): user text in a chat message is escaped for that format (HTML for Telegram; `& < >`, `* _ ~`, the backtick, `[ ] ( )` for Slack and Mattermost); a mention is neutralized (a zero-width character after `@`); links and actions — only built from the service's base URL, never from data. A split into parts keeps entities and tags whole.
- **CSRF** (`csrf`): a state-changing route — with CSRF protection; an exemption — with justification. Login and logout too (login CSRF signs the victim into the attacker's account): a route without a session yet, hence without a token, — protected by accepting only `Content-Type: application/json` (other types — 415; a cross-site form cannot send it without a CORS preflight the server refuses) or by a pre-session token; a form-encoded login is not protected by `SameSite` alone. A pre-session token is tied to the browser — a double-submit cookie or an HMAC of a cookie value — not only to a server record (a token fetched by the attacker fits the victim otherwise).

<a id="auth"></a>
### Authentication and permissions

- **No authentication** (`missing-auth-middleware`): a new route without authentication where the domain's sibling routes require it; the "deliberate?" question and the admin action in a client group — the catalog row. Middleware that only formats the response or sets the locale is not authentication.
- **Fail-open** (`fail-open-authorization`): the permission check denies by default — no permission or role record for the route — refusal, not pass. Review walks the chain from route middleware to where access is decided (permission service, policy, DB query) and checks the "no record" branch: middleware answering 403 on "no" does not mean the check returns "no" without a record. Also check the permission generator or seeder: a route name off its convention never gets a permission record — fail-open becomes permanent; especially dangerous for payment, refund, debit (the permission cannot be granted explicitly, and middleware does not block). An external check (permission service, limit, antifraud) failing or timing out — refusal too (`fail-open-external-check`); a deliberate pass for availability — with the reason in code and `design.md`.
- **Cached permissions** (`authz-cache-stale`): permissions and roles in a shared cache are invalidated when changed or revoked (or have a TTL of minutes); otherwise a revoked user keeps access.
- **JWT** (`jwt-validation-weak`): the algorithm is fixed by an allowlist (`alg: none` and a foreign algorithm are rejected), signature, expiry, issuer (`iss`) and audience (`aud`) are checked; keys from the issuer's JWKS by `kid`, cached with refresh.
- **Actor from the session** (`actor-from-client-header`): the actor, their roles and scope come only from the verified session or token; a header with a user, company or tenant id (`User-Id`, `Company-Id`, `X-User-*`) is client input. A trusted gateway may set such a header only if it overwrites the client's copy and the service is reachable only through it — recorded in `design.md`.
- **Routing headers from the client** (`client-routing-header-trusted`): a header that chooses an internal route (canary, version, shard) is honored only after authentication and only on routes where the design allows it; before it — the token check and other pre-auth calls go to the default route, and the header is not passed on. An unchecked value — dropped, not forwarded.
- **Sessions after a credential change** (`session-not-revoked`): a password change or reset revokes the account's other sessions and refresh tokens (the current one — kept or reissued), a block or role revocation — all of them; a server-side session store or a token version in the account makes it possible. A session over an external IdP or directory (SSO, LDAP) re-checks the account there on reuse and refresh — disabled, expired, password changed since login — at most a configured interval apart.
- **Session fixation** (`session-fixation`): login and a privilege change issue a new session id and drop the old one; the session cookie — `__Host-` prefix (`Secure`, `Path=/`, no `Domain`), `HttpOnly`, `SameSite`. Several cookies with the session's name in one request — treat it as no session cookie, never take the first one. This closes a cookie planted from a sibling subdomain when `__Host-` is not possible (a restricted `Path`).
- **Test bypass** (`test-auth-backdoor`): test logins and phones, fixed OTP and similar bypasses are enabled only by an explicit dev/test environment check.

<a id="brute-force"></a>
### Brute force, rate limit, account enumeration

- **Rate limit** (`missing-rate-limiting`): checking a guessable value (login, OTP, password reset, signup, promo code, coupon, confirmation code, invite, short token) — rate-limited per user or number and per IP; a failed attempt increments the counter; numbers — in `design.md`. A password checked in another operation (password change, confirming a sensitive action) — the same per-account counter as login: a wrong current password counts as a failed login, otherwise the change form brute-forces the password without the login limit.
- **Expensive partner operations** (a reservation, a hold, an SMS) a user triggers without a guessable value — also limited per user (`missing-rate-limiting`); no limit — a risk the user accepts in `design.md`, not a silent gap.
- **Costly work before authentication** (`unauthenticated-costly-work`): a request without a verified identity that costs the service an external call or a DB write (a token check against an IdP, a call journal) — a limit per IP or client before that work, a short cache of the external answer (a negative one too, for the token's lifetime or less), a journal row for an unauthenticated call — sampled or with a retention period; otherwise one client loads the partner and grows the table.
- **External lockout** (`external-lockout-dos`): login checked against a directory with lockout (LDAP, AD, IdP) — own limit stays below its threshold within its window: a sliding window, or a fixed-window threshold ≤ ½ of the external one; plus a per-account counter across IPs, so own limit trips first and an attacker cannot lock real accounts.
- **Limit bypass** (`spoofable-rate-limit`): a per-client-IP limit is correct only if the IP from proxy headers (`X-Forwarded-For`, `X-Real-IP`) is accepted from a restricted list of trusted proxies; otherwise changing the header bypasses it. The limiter actually increments the counter, not only reads it.
- **Notification fan-out** (`notification-amplification`): notifications and emails caused by a user action — a limit per actor and per recipient over a window, repeats folded into a digest; a bulk operation sends one summary, not one per item.
- **Account enumeration** (`user-enumeration`): login, password reset and signup answer the same for an existing and a nonexistent account — same text, code, size and timing: "code or email sent", for a nonexistent one — the same work in time (hashing, sending), no early return; the owner of an existing account gets a notification. The product deliberately discloses "taken" — a decision in «Decisions needed» of `threats.md`.

<a id="webhook"></a>
### Incoming callbacks

`unverified-webhook`: an external system callback (payment gateway, hardware, partner webhook) changes state only after authenticity verification per the provider protocol — signature or secret, constant-time comparison; status and amount from the body are not trusted without it. Especially dangerous for financial state (paid, successful). Check each gateway and provider separately — gateways copied from each other diverge (compare with the project's sibling gateway); a sequential transaction id is enumerable, so without a signature any callback can be forged.

- **An optional second key** (for rotation) that is empty is skipped, not used: an HMAC with an empty key is computable by anyone. The second key is the next one (agreed before the switch); the log names which key passed.
- **A signature that does not cover the path** — a signed body moved to another route passes: every route checks its own mandatory fields and the event type in the body.
- **The answer to a disputed callback** (`success=false`) — one body for every reason, the reason only in our log (`internal-details-leak`).
- **A signed outgoing webhook** — a canonical body per the partner's contract (key order, escaping); the exact bytes on the wire are the signed bytes — a test compares them (a JSON encoder that escapes HTML or drops the body on error breaks the signature).
- **Replay of a signed call**: in a protocol we define on both sides (our outgoing calls, our own services), the sender creates the nonce (a request id) and the timestamp. Both are in the signed bytes. The receiver rejects a timestamp outside the time window. The receiver rejects a repeated nonce within that window. A correlation id the client sets is not a nonce. A third-party provider's protocol: its timestamp window, if it has one, and idempotency by its event id (a unique index).
- **Key rotation of a webhook signature** without an overlap window (old and new keys accepted for a while) — a rejected callback with the right partner and time window is otherwise invisible: a throttled alert to the error tracker on every signature mismatch, not only a 401.
- **An action at a partner by a non-unique key** (a phone, not an order id) in a retry branch — a strict allowlist of the statuses that allow the retry and exactly one retry, no loop: a second action may hit another record of the same key.

<a id="files"></a>
### Files and archives

- **Path** (`path-traversal`): a file path from input (read, write, download) and an archive entry name are input. Reject `..`, `.`, empty segments, absolute paths, `\0` and control characters; split by both `/` and `\`; the final canonical path — inside the base directory (for a nonexistent path — the canonical path of the nearest existing ancestor). Check — before filesystem calls; before writing, the target is not a symlink and does not exist. Packing and unpacking — one name validator.
- **Upload** (`insecure-file-upload`): the file is saved under own name, not the client's; type — by content (magic bytes) from an allowlist and matched against the extension, the client-declared type and extension do not count; HTML, JS, XML are not accepted — unless the product needs any type: then every file is served only as `attachment`, `application/octet-stream`, `nosniff` and CSP `sandbox`. Image metadata (EXIF: location, device) — stripped on upload, or the risk accepted in `threats.md`. Serving — `X-Content-Type-Options: nosniff` and `Content-Disposition: attachment` or from a separate domain or storage; SVG — only this way (inline from the app domain `nosniff` does not neutralize it — Stored XSS), otherwise SVG is not accepted.
- **Export** (`csv-injection`): a cell from user data starting with `=`, `+`, `-`, `@`, tab or CR — prefixed with `'` or quoted as text.
- **Zip bomb** (`decompression-bomb`): the limit — by actually read bytes, not the size declared in the archive directory; stream reading in chunks with own length counter, CRC check and per-operation total; limits (entry count, total, one entry in memory) finite and above zero by default; entry count — before building the list.
- **Symlinks** (`symlink-following`): directory traversal for packing does not follow symlinks (otherwise a foreign file, `/etc/...`, gets into the archive); on unpacking a symlink or hardlink entry is rejected — by application code extracting an archive from input; an operator command on the service's own archive (GNU `tar -x`, which defers unsafe links) is outside this rule.

<a id="destructive-db"></a>
### Destructive database operations

`destructive-db-op`: a test harness, a stand or a script that drops, truncates or recreates a database, schema or volume.
- The checked value is the used value: the script passes the host, name and user it checked to every tool (compose, `psql`, migrations). A tool that reads its own `.env` — its resolved config is compared first (`docker compose config`).
- Delete only by an exact owner mark (a database comment, a label) plus the name rule. A database without the mark is not deleted. No `DROP … WITH (FORCE)` by a name prefix: `app_test_s5` also matches `app_test_s5_events`.
- A built name over 63 bytes — refusal: Postgres truncates the name (only a NOTICE), and the cut name can be another's.
- The owner process is dead only on `ESRCH` from `kill(pid, 0)`; `EPERM` means alive.
- A compose project or volume set — an explicit project name (`-p`) checked by pattern, never the default from the folder name.

A guard on a non-test database name — `approaches/process/testing.md`, «Rules», test data.

<a id="server-limits"></a>
### Slow clients and request size

`missing-server-timeouts`: the HTTP server sets timeouts for reading headers, reading the whole request, writing the response and keeping an idle connection — finite, from config with a default; without them a client sending headers or a body byte by byte (slowloris) holds a connection and a worker for as long as it likes. The body size is limited before reading (413 above the limit). The response deadline (a callback answered within the partner's time) starts in the first middleware, before any middleware that reads the body (metrics, logging, signature): a library middleware reading the whole body ahead of the service — a finding, even when the service's own code is right; a measure in the library (an option not to read the body) or own routing. The numbers (timeouts, limit) — in `design.md`.

<a id="leaks"></a>
### Leaks: headers, responses, shared cache

- **Headers** (`internal-details-leak`): no server, language or framework versions in the response (`Server` with a version, `X-Powered-By`). **CORS** (`cors-misconfigured`): allowed origins — an allowlist from config; `*` and reflecting the sent `Origin` — only for a public API without credentials and cookies. With credentials — an exact match of scheme, host and port: no `null` (sandboxed iframes and local files send it), no `http://` outside local development, no suffix or regex match; the list format is checked at startup (the config check, `architecture/service.md`).
- **Debug output in responses** (`internal-details-leak`): a debug middleware or block that returns outgoing headers, bodies or SQL is enabled only in local and testing environments — checked by the startup config check (`architecture/service.md`).
- **Responses** (`internal-details-leak`): the client gets a generic message; no technical error text, trace, absolute paths, temp file names, secrets in the response text or client error details. DTO serialization into the response masks secret fields. A filesystem function warning turned into an exception with a path — a pre-check or translation into own exception without the path.
- **Shared cache** (`secret-in-shared-cache`): a secret is not put into shared Redis — `patterns/cache.md`.
- **Secret in the database** (`secret-stored-plaintext`): encrypted — `architecture/integrations.md`, integration secrets.
- **Service credentials** (`service-credential-overprivileged`): each service — its own Redis ACL user limited to its key and channel patterns (`~svc:*`, `&svc:*`), a mail account limited to its mailboxes, a database user without owner rights at runtime.

<a id="api-docs"></a>
### API documentation

`api-docs-exposed`: the UI and schema route is enabled by an explicit setting (variable, config), unset or unrecognized — off; not an "environment is not prod" check (an empty or new environment opens the route); not enabled in prod; needed in prod — behind authentication. A route the library registers before the service middleware is closed in prod by a switch or at the ingress/gateway: an ingress/gateway config in the diff without closing the docs prefix with authentication — a finding; no config in the diff — an unconfirmed finding (level — core catalog header) with a question in the MR whether the path is closed in prod.

<a id="graphql"></a>
### GraphQL

- **Query cost** (`graphql-query-unbounded`): depth and complexity (cost) limits checked before execution; every list field paginated with a maximum page size; a cap on aliases, root fields and operations in one batched request; a timeout per request. Persisted queries (an allowlist of operation hashes) for own clients where possible — then arbitrary queries are rejected. Why: one nested or aliased query costs as much as thousands of requests and bypasses a per-request rate limit.
- **Authorization per field** (`graphql-field-authz-missing`): each resolver that returns records or sensitive fields checks the actor's scope itself (the same owner scope as `#access`), not only the endpoint or the root query; a data loader keys its cache per request and actor. Why: a graph reaches the same record through many paths.
- **Introspection** (`graphql-introspection-exposed`): off in production, or behind authentication; field suggestions in error messages off with it.

<a id="realtime"></a>
### Realtime channels: WebSocket and SSE

- **Authentication and authorization** (`realtime-channel-unauthorized`): authenticate on connect — a short-lived single-use ticket from an authenticated HTTP call, or the session cookie with an `Origin` check, never a long-lived token in the URL (it reaches proxy logs); each subscription to a channel or topic is authorized for the actor (owner scope as in `#access`), each client message — as a request; a publish after an operation over several projects (groups) — channel keys only from the committed objects, one frame per project; on a long connection rights are re-checked (on token expiry, logout, role revocation — the server closes the connection or drops the subscription).
- **Origin** (`websocket-origin-unchecked`): the handshake checks `Origin` against an allowlist when the connection is authenticated by a cookie — browsers send cookies on a cross-site WebSocket and CORS does not apply.
- **Limits** (`realtime-limits-missing`): a maximum message size, a message rate per connection, a connection count per user, an idle timeout; a slow consumer is dropped, not buffered without bound.

<a id="oauth"></a>
### OAuth 2 and OIDC

Practice — OAuth 2.0 Security BCP (RFC 9700).

- **As a client** (`oauth-flow-weak`): authorization code flow, with PKCE (`S256`) for every client, mandatory for public ones (SPA, mobile, desktop); no implicit or password grant; `state` bound to the user's session and checked on the callback; OIDC `nonce` checked in the ID token; the ID token validated as a JWT (`jwt-validation-weak`: signature, `alg` allowlist, `iss`, `aud` = own client id, `exp`); the minimum scopes; the code exchange and the client secret — on the server. A browser app — tokens kept by the server or a BFF behind an httpOnly cookie (web client direction, slot `security`).
- **As a relying party, more** (`oauth-flow-weak`): the provider's discovery `issuer` equals the configured one; no redirects followed on the token and JWKS calls; JWKS refetched on an unknown `kid` at most once per interval (a flood of fake `kid`s must not hammer the provider); a back-channel `logout_token` — signature, `iss`, `aud`, `iat`, `events` with the back-channel logout event, `sid` or `sub`, **no** `nonce`, `typ` `logout+jwt` when present, `jti` not reused; claims saved to the database (`sub`, `sid`, `email`) checked for length before writing — a too long one is an invalid token, not a database error.
- **Identity** (`oauth-account-linking-unverified`, `oidc-subject-without-issuer`): an external account is linked to a local one by email only when `email_verified` is true and the provider is trusted for that domain; the external identity is the pair (`iss`, `sub`) — `sub` alone collides across providers and after a provider change. A placeholder account of an import gets its email from the source system, unverified there: login claims it by email only under the same check, with one conditional update (still a placeholder, not linked, inactive); its stored role is not taken — the role comes as on a normal login; the accepted risk — a decision in `threats.md`.
- **Secrets of the flow in logs** (`sensitive-data-in-logs`): `code`, `state`, `id_token_hint`, `logout_token`, tokens — masked in the service's logs and traces and in the reverse proxy's access log (the callback query; slot `security` of the infrastructure direction).
- **Linked accounts** (`sso-linked-local-login`, `break-glass-lost-on-link`): linking clears the local password and ends local sessions (existing linked accounts — a data migration), local login refuses a linked account the same way as a wrong password; the emergency administrator is excluded from linking by email or kept by a separate decision, a migration does not touch it silently.
- **Roles from the IdP** (`session-not-revoked`): roles taken from claims refresh only at login — a privileged role gets a short session or a directory sync that revokes it.
- **Refresh tokens** (`oauth-flow-weak`): for a public client — rotated on every use, a reused old token revokes the whole family; sender-constrained (DPoP, mTLS) where the provider supports it; revoked on logout and on a credential change (`session-not-revoked`).
- **As an authorization server** (`oauth-flow-weak`): `redirect_uri` — exact string match against the registered list (no prefix, wildcard or pattern; a loopback port may vary for native apps); confidential clients authenticate (private key JWT or mTLS preferred over a shared secret); PKCE enforced for public clients; consent shows the client and the scopes; codes single-use and short-lived, a reused code revokes the tokens issued from it; `issuer` and metadata URLs — a static config value, never built from `Host`/`X-Forwarded-Host`; the authorize → login → callback chain is tied to the browser by a cookie (a request started in one browser cannot be finished in another). Prefer a maintained server product or library over own code.

<a id="baas"></a>
### BaaS: direct-to-database clients

Supabase, Firebase and similar: the client talks to the database or storage directly with a public key.

- **Rules are the only protection** (`baas-rules-missing`): the anon or public key ships in every client — assume everyone has it. Every table, view, collection and storage bucket the client can reach — row-level security on (Postgres RLS enabled and forced) or security rules, deny by default, then explicit policies per operation (select, insert, update, delete) by the owner or membership (`auth.uid()`, `request.auth.uid`); a write policy also checks the written owner fields (no `owner_id` of another user). A view or function exposed to the client — no bypass of RLS (`security_invoker` views). Rules are tested: an emulator or test suite with another user's and an anonymous session must be denied; a new table or collection in a change without its policy — a finding.
- **Admin keys** (`baas-rules-missing`, `hardcoded-secret`): the service-role or admin SDK key bypasses all rules — only on the server, never in a client or a public build variable (client form — the client direction's slot `security`).
- **Elevated functions check the caller** (`baas-privileged-function-unchecked`): a `SECURITY DEFINER` function, an edge or cloud function on the service-role or admin key verifies the caller's token and rights before acting, has a fixed `search_path`, and is not exposed to the anon role unless designed. Storage — bucket policies by owner path; private buckets serve signed URLs with a short expiry.
