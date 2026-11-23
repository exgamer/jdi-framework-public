# Direction devops security

Delivery and platform measures and tags on top of the core process (`approaches/process/security.md`: threat model, modes, level rules, secrets, cryptography, logs). The pipeline and the cluster hold the keys to production: whoever changes a pipeline, an image or a manifest can run code with production secrets. The job here — no secret in git, images or logs; least privilege for jobs, containers and tokens; only pinned and checked third-party code; nothing internal open to the internet. A module does not weaken core measures.

<a id="catalog"></a>
## Security tag catalog

Level — only in column «Level» (O-24); level rules — the core catalog header (`approaches/process/security.md`, «Security tag catalog»). Core tags apply as well: `hardcoded-secret` (a literal in compose, values files, CI files), `secret-in-build-artifact` (a secret in the build context or an image layer), `sensitive-data-in-logs` (CI job output, proxy access logs).

| Tag | Level | Essence | Signs |
|---|---|---|---|
| `secret-in-manifest` | [SECURITY] | a real secret in a committed Kubernetes `Secret`, Helm values, compose file or CI variable file instead of a secret store or an encrypted form | `lint/greps.json` (candidate) |
| `secret-in-build-arg` | [SECURITY] | a secret passed as `ARG` or `ENV` in a Dockerfile: it stays in the image history and metadata | `lint/greps.json` (candidate) |
| `ci-secret-exposure` | [SECURITY] | CI gives secrets to untrusted code: `pull_request_target` or a fork pipeline that checks out the PR head; a secret printed or `set -x` around it; a protected variable available on unprotected branches | `lint/greps.json` (candidate) |
| `container-privileged` | [SECURITY] | `privileged: true`, `allowPrivilegeEscalation: true`, the Docker socket mounted, host namespaces or a host path with write access without a reason | `lint/greps.json` |
| `tls-verification-off` | [SECURITY] | TLS checks off: `curl -k`, `--insecure`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `GIT_SSL_NO_VERIFY`, `insecureSkipVerify`, `sslmode=disable` to a remote host | `lint/greps.json` |
| `admin-surface-exposed` | [SECURITY] | a DB, cache, broker, metrics, debug or admin port reachable from the internet: published on all interfaces, a public load balancer, an ingress route to `/metrics` or an admin UI | Go |
| `iac-state-exposed` | [SECURITY] | infrastructure state (it holds secrets) committed to git or kept in storage without encryption and access control | `lint/greps.json` |
| `container-runs-as-root` | [WARNING] | the container process runs as root: no `USER` in the Dockerfile and no `runAsNonRoot`; a writable root filesystem without need | `lint/greps.json` (candidate) |
| `ci-token-overprivileged` | [WARNING] | a CI job token with more rights than the job needs: no `permissions:` in a GitHub workflow, a deploy key with write access, a long-lived cloud key instead of OIDC | `lint/greps.json` (candidate) |
| `ci-dependency-unpinned` | [WARNING] | a third-party CI action, include, orb or template referenced by a branch or a mutable tag instead of a commit SHA or a fixed version | `lint/greps.json` |
| `image-not-pinned` | [WARNING] | a base or deploy image without a tag or with `latest` | `lint/greps.json` |
| `remote-script-unverified` | [WARNING] | a script or binary downloaded and run without a checksum or signature: `curl … \| sh`, `ADD https://…` without `--checksum` | `lint/greps.json` (candidate) |
| `image-not-scanned` | [WARNING] | images reach the registry without a vulnerability scan; no SBOM for a released image | — |
| `weak-tls-config` | [WARNING] | TLS 1.0/1.1 or SSLv3 enabled; a certificate without automatic renewal | `lint/greps.json` |
| `proxy-security-headers-missing` | [WARNING] | the proxy serving a web client sets no HSTS, `X-Content-Type-Options`, `Referrer-Policy`, CSP or `frame-ancestors`; an `add_header` in a `location` drops the server-level headers | — |
| `edge-limits-missing` | [WARNING] | the edge in front of public routes has no rate limit, no request body size limit or no explicit client and upstream timeouts: one client exhausts the service | — |
| `cors-set-twice` | [WARNING] | CORS headers set both by the edge and by the service, or by the edge for some routes and the service for others: duplicate `Access-Control-Allow-Origin` fails in the browser, an edge rule widens the service's policy | — |
| `network-not-restricted` | [WARNING] | any pod or host can reach the DB and internal services: no network policy or security group limit | — |
| `backup-unprotected` | [WARNING] | backups without encryption, or deletable with the same credentials as production | — |
| `writable-data-mount` | [WARNING] | a service container (backup, export, metrics, sidecar) mounts the user-data volume read-write while it only reads | — |
| `disk-exhaustion` | [WARNING] | a background job (backup, export, dump, log) writes to the partition holding the database data with no free-space check or quota — a full disk stops the database | — |
| `pii-file-permissions` | [SECURITY] | a file with personal data (dump, export, backup, log) readable by other users of the host: created with the default umask, not `0600`/`0700` | — |
| `unsafe-delete-in-script` | [WARNING] | a script deletes by a path built from a variable that may be empty or unset: `rm -rf "$DIR/"*` without `${DIR:?}`, no `set -u`, no `--` before the path | — |

<a id="measures"></a>
## Measures by topic

<a id="secrets"></a>
- **Secrets** (`secret-in-manifest`, `secret-in-build-arg`, `hardcoded-secret`): a secret lives in one store (Vault, cloud secret manager, CI protected variables) and reaches the workload at run time — External Secrets, Sealed Secrets, SOPS-encrypted files, or CSI mounts. Committed: only templates and encrypted values. Build-time secrets — BuildKit `RUN --mount=type=secret`, never `ARG`/`ENV`. Local compose — a git-ignored `.env`, the repository keeps `.env.example` with empty values. A leaked secret — rotated, not only deleted from git (history and forks keep it).

<a id="ci"></a>
- **CI** (`ci-secret-exposure`, `ci-token-overprivileged`, `sensitive-data-in-logs`): untrusted code (forks, PRs from outside) runs without secrets and without write tokens; `pull_request_target` never checks out the PR head. GitHub: `permissions:` at the workflow top, `contents: read` by default, more only per job. GitLab: deploy variables are protected and masked, deploy jobs run only on protected branches and tags, environments with required approval for production. Cloud access — OIDC federation with short-lived credentials, not a stored key. No `set -x`, `env`, `printenv` in a job with secrets. GitHub Actions: `${{ github.event.* }}` reaches `run:` only through `env:` (inline it is script injection); `actions/checkout` with `persist-credentials: false`. Dump and PII files a job writes — mode 0600 (`umask 077`).

<a id="runtime"></a>
- **Container runtime** (`container-privileged`, `container-runs-as-root`): Dockerfile `USER` with a numeric UID; Kubernetes `securityContext`: `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true` (a writable `emptyDir` for temp files), `capabilities: drop: [ALL]`, `seccompProfile: RuntimeDefault`. The namespace enforces the Pod Security Standard `restricted` (or `baseline` with a reason). Policy as code at admission (for example Kyverno, OPA Gatekeeper) enforces the same rules plus probes, resources, the project registry and image signatures; the policies live in git and are tested in CI. No Docker socket mount; a build inside CI — rootless BuildKit, Kaniko or the CI runner's isolated service.

<a id="network"></a>
- **Network** (`admin-surface-exposed`, `network-not-restricted`): only the entry point (ingress, load balancer) is public. Compose for local work publishes service ports on `127.0.0.1`. Kubernetes: a default-deny NetworkPolicy per namespace, then allow rules per need; the DB has no public address. Metrics, health and debug endpoints — on an internal port or blocked at the ingress. TLS checks stay on (`tls-verification-off`): an internal CA is trusted by adding it to the trust store, not by turning checks off.

<a id="tls"></a>
- **TLS** (`weak-tls-config`): TLS 1.2+ only (1.3 preferred), certificates renewed automatically (cert-manager, ACME), expiry watched by an alert; HSTS on HTTPS hosts.

<a id="headers"></a>
- **Proxy headers** (`proxy-security-headers-missing`): set once at the server level with `always`; nginx `add_header` in a `location` replaces every inherited header — repeat them there or use an include file. The policy contents for a web client (CSP sources, `frame-ancestors`) — the web client direction's rules, slot `security`; here — that the proxy sets them on every response, errors included. `server_tokens off;`, no version headers.

<a id="edge"></a>
- **Edge** (`edge-limits-missing`, `cors-set-twice`): limits, timeouts and CORS of the edge in front of public routes — `patterns/proxy.md#edge`.

<a id="supply-chain"></a>
- **Supply chain** (`image-not-pinned`, `ci-dependency-unpinned`, `remote-script-unverified`, `image-not-scanned`): base images — a fixed version (a digest for release builds), updated by a bot (Renovate, Dependabot) through a reviewed change. Third-party CI actions — by full commit SHA with the version in a comment; first-party (`actions/*`, the organization's own) — at least a fixed major. A downloaded tool — a pinned version with a checksum check. CI scans every built image (Trivy, Grype) and fails on `CRITICAL` and `HIGH` vulnerabilities: each one is fixed or accepted in an ignore file with a ticket and an expiry date; a released image has an SBOM and, where the platform supports it, a signature (cosign) checked at deploy. Details — `patterns/supply-chain.md`.

<a id="iac"></a>
- **Infrastructure state** (`iac-state-exposed`): remote state in encrypted storage with access by role and a lock; `*.tfstate` and `.terraform/` — in `.gitignore`; secrets in state — marked sensitive, and the state access is treated as secret access.

<a id="backups"></a>
- **Backups** (`backup-unprotected`): encrypted at rest; a copy in another account or with object lock (immutable), so a compromised production credential cannot delete them; restore credentials are separate.
- **Service mounts and disk** (`writable-data-mount`, `disk-exhaustion`): a container that only reads user data mounts it `:ro` (a CI check over compose/manifests keeps it so); a backup or export goes to another partition or a volume with a quota, checks free space before it starts and rotates old copies.
- <a id="jq-in-scripts"></a>**JSON in shell scripts** (`sensitive-data-in-logs`, `command-injection`): read a value with `jq -e` and check its exit code (`v=$(jq -er '.k' f 2>/dev/null) || { echo "settings: .k missing or invalid" >&2; exit 1; }`): a missing key, `null` or `false` fail instead of an empty string (`// empty` swallows `false`), and a parse error does not print the path and the values (settings, secrets) into the log; values go into a filter only by `--arg`/`--argjson`, never spliced into its text; `$(…)` cuts trailing newlines — a value where they matter goes through a file.
- **Scripts on data** (`pii-file-permissions`, `unsafe-delete-in-script`): files with personal data are created under `umask 077` (`0600`, directories `0700`); a script starts with `set -euo pipefail`, deletes only by `"${DIR:?}"/…` with `--`, never by a bare variable.
