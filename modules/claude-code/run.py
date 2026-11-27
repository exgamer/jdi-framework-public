#!/usr/bin/env python3
"""Claude Code under a JDI wrapper — the session restarts itself over the context threshold (`runtime.ops`, «restart with
resume»; `approaches/process/role-chain.md`, «Session restart»).

  run.py [claude arguments …]
      — starts `claude` (JDI_RUN_CLAUDE — another program, for tests) in a pseudo-terminal of its own and passes input,
        output and the window size through unchanged. The session gets `JDI_RUN_SIGNAL` — a file path: the `Stop` hook
        (`hooks.py stop`) writes {"next": "<line>"} there when the session ended its turn with a fresh restart mark
        (`resume.py ready`, `parallel.py restart-request`); the wrapper then types `/clear`, Enter, the line, Enter — a
        fresh context continuing from «Now». Typed only into its own child: nothing else on the machine is touched.

A shell alias for the main session: `alias cj='python3 .jdi/framework/modules/claude-code/run.py'` (from the project root);
stage sessions of `/jdi-parallel` are started through it by `launch.py`. Without the wrapper — the manual `/clear`.
Timing — JDI_RUN_DELAY (seconds before `/clear`, default 1.5; the line — 3 s after it, scaled the same way).
Exit: the code of the child.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "resume"))
from terminal import run  # noqa: E402


if __name__ == "__main__":
    sys.exit(run(os.environ.get("JDI_RUN_CLAUDE") or "claude", sys.argv[1:], "/clear", lambda line: line))
