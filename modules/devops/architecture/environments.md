# Environments, config and promotion

How one build reaches every environment. Config in code (from env, checked at start, `.env.example`, safe defaults) — slot `patterns` (`code-config`); the server's startup check — slot `architecture` (`service`); here — where values live and how they reach the workload. A tag's finding level — `review-tags.md`.

---

## <a id="environments"></a>Environments

- A usual set: **local** (compose), **dev/preview** (per branch or MR, short-lived), **staging** (production-like data shape and size class), **production**. A project names its own set; this file uses these names.
- Each environment has its own accounts or namespaces, secrets and access: a staging credential does not open production.
- A preview environment per MR — created by the pipeline, deleted on merge or by TTL (`patterns/cost.md`).

## <a id="parity"></a>Parity

- Environments differ only by **config** (URLs, credentials, flags) and **size** (replicas, resources) (`environment-drift`). No `if env == "staging"` in code: a behavior difference is a named config value or a feature flag.
- The same chart or manifests with an overlay per environment: Helm values files (`values-staging.yaml`), Kustomize overlays, GitLab/GitHub environment variables. Not a copy of manifests per environment.
- A new variable — in the deploy config of every environment in the same change (core `approaches/process/impact-analysis.md`); a required variable without a value in some environment — a question before the merge.
- Backing services in local and CI — the same major versions as production (Postgres, Redis, the broker): containers in compose or CI services.
- A manual step in a deploy («then run X on the server») — moved into the pipeline or a documented job; until then — written in the README deploy section.

## <a id="config"></a>Config and secrets

- The image holds code and defaults safe for any environment; environment values come at run time: env variables, a ConfigMap, a mounted file (`config-baked-into-image`).
- Secrets — from the secret store at run time, not in values files or the image (`security.md#secrets`).
- Config change = deploy: a ConfigMap or secret change triggers a rollout (a checksum annotation on the pod template, or a hash suffix in the name), not a silent change the pods never read.
- Config for the client bundle (a web client): public values only (slot `patterns` (`code-config`), `#source`); set at run time — the framework's runtime config from env (Nuxt `NUXT_PUBLIC_*`) or a served `/config.json` — so one image serves every environment (`config-baked-into-image`). Set at build per environment — only a static bundle with no server to read env, recorded in the project rules.
- No hidden config source on a host (a file placed by hand): every value comes from the deploy config in git or the secret store.

## <a id="promotion"></a>Promotion

- Build once: the commit gets one image, tagged by the commit SHA (and by the version on a release tag) (`artifact-rebuilt-per-env`).
- Deploys reference the **digest** or the immutable SHA tag, not `latest` or a branch tag.
- Promotion order: dev → staging → production; production takes only a digest that passed staging.
- Production deploy — from the main branch or a release tag, by the pipeline; a production approval — the platform's environment protection (GitHub environments with reviewers, GitLab protected environments).
- <a id="gitops"></a>GitOps (for example Argo CD, Flux) — the default for Kubernetes: the desired state of each environment is in git; a pull-based controller in the cluster reconciles it and reports drift. The pipeline only writes the new digest into the environment's config repo or folder (an MR, auto-merged for dev, reviewed for production). No manual `kubectl apply`/`helm upgrade` to production: a hand change is drift — the controller reverts it, or it is repeated in git.
- CI reaches the cloud and the registry by OIDC federation with short-lived credentials, a role per job and environment (`security.md#ci`).
