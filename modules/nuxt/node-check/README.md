# node-check — running the Nuxt reference example (nuxt module stand)

Runs `modules/nuxt/examples/tariff` in a Node container (`node:24.22.3-slim`, pnpm 12.19.0), one step after another: install from `pnpm-lock.yaml`, `nuxt prepare`, eslint, `nuxi typecheck`, vitest; `--build` — also `nuxt build`. Run after every edit of the example or its configs.

## Run

```bash
modules/nuxt/node-check/run.sh            # checks; exit 0 — all passed, 1 — a check failed, 2 — no docker / no lock
modules/nuxt/node-check/run.sh --build    # + nuxt build (server/, nuxt.config.ts, app/plugins/ changed)
modules/nuxt/node-check/run.sh --lock     # after a package.json edit: resolve and write pnpm-lock.yaml back
modules/nuxt/node-check/run.sh --serve    # dev server with the mock API on http://localhost:3000 (foreground)
DF_CPUS=4 modules/nuxt/node-check/run.sh  # CPUs of the container and vitest workers (default a quarter of the cores)
DF_NUXT_PROJECT=<folder> modules/nuxt/node-check/run.sh  # the same checks on another Nuxt project (A/B copies), own volume jdi_nuxt-check-<folder name>
```

- Sources are copied into the docker volume `jdi_nuxt-check` (labels `jdi.run`, `jdi.shared`; `modules/software/run_env.py volume`) on every run; `node_modules`, the pnpm store and pnpm stay there; the volume is removed only by `python3 modules/software/run_env.py prune <volume>` (one exact name). Every container is `--rm`. Install runs only when `package.json`, `pnpm-lock.yaml` or `pnpm-workspace.yaml` changed (`--frozen-lockfile`, install scripts off).
- Network — only in the install step; the checks run with `--network none`. Checks run under `nice`.
- Nothing is written to the repository except `pnpm-lock.yaml` by `--lock`.
- Screens: `run.sh --serve` in one terminal, then the `ui-look` check (`look.py`) on `modules/nuxt/examples/tariff` with `--url http://localhost:3000 --path /login` (or a scenario that signs in as `admin@example.com` / `admin`). `modules/frontend/app.py` on the example gives `pnpm run dev` on port 3000 — the same app on the host when `node_modules` are installed there.

Not checked: the `Dockerfile` image (built separately, `docker build`), e2e.
