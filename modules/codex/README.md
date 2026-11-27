# Codex

Install this runtime into the target project with
`./install.sh --yes --runtime codex <project>`.
Open a new Codex session in that project.
Select `$jdi` and add the task text or tracker key.
To continue a task in a fresh session, select `$jdi` and pass its task key.

The installer puts the shared JDI skills in `.agents/skills/`.
Codex reads the project rules from `AGENTS.md`.
See [environment operations](ops.md) for role execution and permission handling.

For automatic context restart in local Codex, start it from the project root:

```sh
python3 .jdi/framework/modules/codex/run.py
```

Trust the project and review the JDI hooks in Codex. The hook checks the context
at role launch. The terminal wrapper opens a fresh thread when JDI saves a ready
mark at the end of a turn. In an existing app session, use the saved task key to
continue in a fresh thread. The installer adds project hooks and native role
profiles under `.codex/`.

For per-role models, set assignments in the project's `.jdi/models.json`.
Use a JDI model card with `provider: "runtime"` and `id: "codex:<model>"`,
where `<model>` is a model available in your Codex session. Update the
installation to regenerate the profiles. Roles without a Codex card
inherit the session model. Use `qa-cases` and `qa-tests` for separate QA phase assignments.

The wrapper reports local stage liveness and whether a turn is active.
Task usage reports include the measured coordinator and named role
transcripts available locally. An automatic restart preserves the
coordinator's measured usage across threads. Automatic recording
requires approved project hooks.
