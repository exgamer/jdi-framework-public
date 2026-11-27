"""Open a wrapped Codex session for a JDI stage."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "resume"))
from launch import launch  # noqa: E402


if __name__ == "__main__":
    sys.exit(launch(Path(__file__).resolve().with_name("run.py"), "resume --last", "CODEX_HOME"))
