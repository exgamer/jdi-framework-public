# Supply chain

What goes into the build and the image from outside: base images, CI actions and templates, tools, packages. Measures and tags — `security.md#supply-chain`. A tag's finding level — `security.md`.

---

## <a id="pinning"></a>Pinning

- **Base images**: a full version tag (`python:3.12.7-slim-bookworm`); release builds — by digest (`image: repo@sha256:…`, a tag next to it as a comment) (`image-not-pinned`).
- **Deploy images**: by digest or an immutable SHA tag, set by CI (`architecture/environments.md#promotion`).
- **GitHub Actions**: third-party — full commit SHA with the version in a comment (`uses: owner/action@<40-char sha> # v4.2.1`); never `@main`, `@master` (`ci-dependency-unpinned`).
- **GitLab CI**: `include: project:` with `ref:` a tag or SHA; `include: remote:` — only with `integrity:` (a hash); `image:` of jobs pinned like base images.
- **Tools** downloaded in a job or a Dockerfile: a fixed version and a checksum (`sha256sum -c`) or a signed package source; `ADD <url>` with `--checksum`; no `curl … | sh` of a moving URL (`remote-script-unverified`).
- **Package managers**: the lockfile — slot `patterns` (`code-dependencies`), `#lockfile`; in jobs and images also `pip install --require-hashes` or `uv sync --locked`, `go mod download` with `go.sum`.
- **Helm** chart dependencies — `Chart.lock`; Terraform — `.terraform.lock.hcl`.

## <a id="updates"></a>Updates

- A bot (for example Renovate, Dependabot) opens update MRs, grouped (one MR for patch updates of a kind, one per major) and on a schedule, for images, actions, charts, providers, packages; digests and SHAs are updated with the version comment.
- Updates pass the same pipeline; patch updates may auto-merge on green when the project decided so.
- <a id="release-age"></a>**Release age**: install a package version only some days after its release. A hijacked release is usually found and pulled within hours.
  - pnpm — `minimumReleaseAge: 1440` (minutes) in `pnpm-workspace.yaml`, exceptions in `minimumReleaseAgeExclude`;
  - npm 11.10+ — `min-release-age=1` (days) in the project `.npmrc`;
  - Yarn 4.10+ — `npmMinimalAgeGate: 1d` in `.yarnrc.yml`;
  - the update bot — the same wait (Renovate `minimumReleaseAge`, Dependabot `cooldown`).
  - A security fix needed at once — a one-time exception with a reason in the change.
- A base image on a supported release line; an end-of-life line — a task to move (core `approaches/process/review.md`, «Beyond the diff» — runtime and base image versions).

## <a id="scanning"></a>Scanning and SBOM

- Every built image is scanned in CI (Trivy, Grype, the registry's scanner); `CRITICAL` and `HIGH` vulnerabilities fail the pipeline: each one is fixed or accepted in an ignore file with a ticket and an expiry date (`image-not-scanned`).
- Config scanning: Dockerfile, manifests, Terraform (Trivy config, Checkov, kube-linter) — in the same stage.
- Secret scanning on push (gitleaks, the platform's push protection).
- A released image has an SBOM (Syft, `docker buildx --sbom`, Trivy) stored with the image as an attestation.
- Provenance and signature: a target SLSA build level (L2 — a hosted build with signed provenance; L3 — an isolated, hardened builder); build provenance attested by CI (`docker buildx --provenance`, the platform's attestation action); the image signed by the CI identity with Sigstore `cosign` (keyless OIDC). The cluster admits only signed images with provenance from the project registry (an admission policy, `security.md#runtime`).

## <a id="registry"></a>Registry

- Images come from the project registry or a pull-through cache, not straight from public hubs in production (rate limits, availability, takeover of a name).
- Tags in the release repository are immutable (registry setting); cleanup keeps the images of the last releases (`patterns/release.md#rollback`).
