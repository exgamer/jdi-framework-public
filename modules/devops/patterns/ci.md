# CI/CD pipelines

Same rules for GitHub Actions, GitLab CI and other runners; examples show both. Tool names in this module are examples, not requirements. Security of jobs and tokens — `security.md#ci`; pinning — `patterns/supply-chain.md`. A tag's finding level — `review-tags.md`.

---

## <a id="stages"></a>Stages

Order: **lint and static checks → build → unit tests → image build and scan → integration/e2e → deploy to dev/preview → staging → production**. A stage runs only if the previous passed.

- The build artifact (binary, bundle, image) is made once and passed to later stages as an artifact or by digest, not built again (`artifact-rebuilt-per-env`).
- A job is reproducible: pinned tool versions, a lockfile install (`npm ci`, `go mod download`, `composer install --no-dev` from `composer.lock`), no reliance on runner state.
- Fast feedback: checks on changed parts first; caches keyed by the lockfile hash.

## <a id="gates"></a>Gates

- A deploy job **needs** the test jobs of the same pipeline (`needs:` in both GitHub Actions and GitLab CI) (`pipeline-gate-missing`).
- `allow_failure: true` / `continue-on-error: true` — only for an informational job, with a comment why; never on tests, lint, scan or migrations.
- Lint fails on existing code — run it on changed files or against a saved baseline of current findings; never switch it off (`pipeline-gate-missing`).
- A merge request runs the build, lint and test jobs; the main branch is protected: merge only with that pipeline green and a review (`pipeline-gate-missing`).
- A flaky test — slot `patterns` (`code-testing`), `#flaky`; a job is not retried until green by default (`retry:` only for infrastructure failures: `runner_system_failure`, `stuck_or_timeout_failure`).

```yaml
# GitHub Actions — good
jobs:
  test: { runs-on: ubuntu-24.04, steps: [ … ] }
  deploy:
    needs: [test]
    if: github.ref == 'refs/heads/main'
    environment: production        # approval and protected secrets
```

```yaml
# GitLab CI — good
deploy:
  stage: deploy
  needs: [test, image]
  rules: [{ if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH' }]
  environment: { name: production }
  when: manual                      # or an environment approval rule
```

## <a id="deploy-jobs"></a>Deploy jobs

- Deploy is a pipeline job, not a command from a laptop; the job prints what it deploys (commit, digest, environment).
- One deploy at a time per environment: GitHub `concurrency: { group: deploy-prod, cancel-in-progress: false }`, GitLab `resource_group: production`.
- The deploy waits for the rollout result (`kubectl rollout status --timeout`, `helm upgrade --wait --rollback-on-failure` (Helm 3 `--atomic`), the GitOps tool's health) and fails the pipeline on a failed rollout.
- Rollback is a job too (`patterns/release.md#rollback`).

## <a id="pipeline-code"></a>Pipeline as code

- Repeated jobs — a reusable workflow, a composite action, a GitLab `include`/`extends` template, not copies per job.
- Shell steps start with `set -eu` (`-o pipefail` in bash); a variable in a path for `rm` or `find -delete` is checked non-empty first (`${DIR:?}`) — an empty one deletes from `/` or the workdir.
- Timeouts on every job (`timeout-minutes`, `timeout:`); a hung job does not block the runner for hours.
- Scheduled pipelines (nightly scans, drift checks) — written in the same files, with a named owner of their failures.

## <a id="golden-path"></a>Golden path

- A new service starts from the project's template (paved road): Dockerfile, chart or manifests, pipeline, dashboards and alerts, README deploy section — copied from the template, not assembled by hand. The service code scaffold — the architect's wave 0 task (`skills/jdi-architect/SKILL.md`, item 10); the delivery part of that task follows this module.
- No template in the project — the first service done by these rules becomes it; a proposal to the user, not on its own.

## <a id="local-check"></a>Local check of an ops change

Before the result, run what the project has (`ops-change-not-verified`); not installed — "not run" in the result, with the command:

| Change | Check |
|---|---|
| Dockerfile | `docker build` (or `docker buildx build --check`), `hadolint Dockerfile` |
| compose | `docker compose config -q` |
| GitHub workflow | `actionlint` |
| GitLab CI | the CI Lint API or `glab ci lint` |
| Helm chart | `helm lint`, `helm template … \| kubeconform -strict -summary` |
| Kubernetes manifests | `kubeconform -strict`, `kubectl apply --dry-run=server` / `kubectl diff` (only with access to a non-production cluster) |
| Terraform | `terraform fmt -check`, `terraform validate`, `tflint`, `terraform plan` |
| nginx config | `nginx -t` (in the image: `docker run --rm -v …:/etc/nginx/conf.d nginx:<version> nginx -t`) |
| shell in jobs | `shellcheck` |

An analyzer the project does not have (hadolint, actionlint, kubeconform) — proposed to the user as a question, not added on its own.
