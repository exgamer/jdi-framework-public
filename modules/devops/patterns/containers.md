# Container images and compose

Dockerfile, `.dockerignore`, compose — any language; the language's build commands — the stack module. Runtime hardening — `security.md#runtime`; pinning and scanning — `patterns/supply-chain.md`. A tag's finding level — `review-tags.md`.

---

## <a id="build"></a>Dockerfile

- **Multi-stage**: a build stage with compilers and dev dependencies; a runtime stage with only the artifact and runtime libraries — distroless, `-slim` or `alpine` where the stack supports it (`image-build-inefficient`).
- **Layer order** — rarely changing first: the lockfile copy and dependency install before `COPY . .`, so a code change does not reinstall dependencies.
- **`.dockerignore`** next to every build context: `.git`, `node_modules`, build output, `.env*`, local secrets, test data, `docs/tasks` (core `secret-in-build-artifact`).
- **Base image** — a fixed version (`node:22.11-alpine3.20`, `golang:1.23.4-bookworm`), not `latest` (`image-not-pinned`).
- **User**: a numeric non-root user in the runtime stage (`USER 10001`; a distroless `:nonroot` image — its `65532`); files the process writes — owned by that user (`COPY --chown`) (`container-runs-as-root`).
- **One process** per container; the process is PID 1 or under a tiny init (`tini`, `--init`), so signals reach it and the service drains on `SIGTERM`. `CMD` / `ENTRYPOINT` in exec form (`["app"]`), not shell form — shell form swallows signals.
- Package installs: one `RUN` with the cache cleanup (`apt-get install -y --no-install-recommends … && rm -rf /var/lib/apt/lists/*`); BuildKit cache mounts (`--mount=type=cache`) for package managers.
- Secrets at build — `RUN --mount=type=secret,id=…`, never `ARG`/`ENV` (`secret-in-build-arg`).
- A private registry token — a BuildKit secret too; the committed `.npmrc` (or the package manager's auth file) holds only a reference `${NPM_TOKEN}`, never the token (`hardcoded-secret`).
- Labels: OCI `org.opencontainers.image.source`, `.revision`, `.version` from CI build args.
- No cron, supervisor or sshd inside a service image: scheduled work — a platform `CronJob` or a scheduler service; health — the platform probes.
- `HEALTHCHECK` in the Dockerfile — for compose and plain Docker; Kubernetes ignores it and uses probes.

```dockerfile
# good — Go
FROM golang:1.23.4-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/app ./cmd/app

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/app /app
USER 65532
ENTRYPOINT ["/app"]
```

```dockerfile
# bad
FROM node:latest
COPY . .                      # code before deps: every change reinstalls; .env and .git go in
RUN npm install               # not the lockfile install
ARG NPM_TOKEN                 # stays in the image history
CMD npm start                 # shell form, npm as PID 1: SIGTERM is lost; runs as root
```

## <a id="web-client-image"></a>Web client image

- Build stage — the bundle; runtime — an nginx (or another static server) image with only the built files and the server config (`patterns/proxy.md`).
- Run-time config for one image across environments — a `config.json` written at start from env (an entrypoint template), not a rebuild per environment (`architecture/environments.md#config`).
- An unprivileged server image (`nginxinc/nginx-unprivileged`) listening on a port above 1024.

## <a id="compose"></a>Compose

- Compose is for local work and CI services; production runs on the platform, unless the project deploys compose on purpose (then the same rules as manifests apply).
- Image versions pinned like in production (`architecture/environments.md#parity`).
- `depends_on` with `condition: service_healthy` and a `healthcheck` on dependencies, not `sleep`. A manual `docker compose run` of a tool service (migrations, a dump) in README or runbook commands — with `--no-deps`, or it starts the whole dependency chain.
- Secrets — from a git-ignored `.env` (`env_file`), `.env.example` committed (`security.md#secrets`); ports published on `127.0.0.1` (`security.md#network`).
- Named volumes for data; `docker compose down -v` deletes them — stated in the README.
- Overrides per use: `compose.yaml` + `compose.override.yaml` (local) or profiles, not two diverging full files.
