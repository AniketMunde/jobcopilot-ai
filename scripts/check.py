"""Reproducible, fail-fast local/CI checks: python -m scripts.check."""
from __future__ import annotations
import os
from pathlib import Path
import subprocess
import sys


def main() -> int:
    os.chdir(Path(__file__).resolve().parents[1])
    env = os.environ | {"USE_LOCAL_MODELS": "false", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                        "LANGCHAIN_TRACING_V2": "false"}
    # Runtime data may contain private uploads or externally owned audit caches.
    # Compile every application source subtree without walking that data tree.
    app_sources = sorted(str(path) for path in Path("app").iterdir()
        if path.name not in {"data", "__pycache__"} and (path.is_dir() or path.suffix == ".py"))
    commands = [
        [sys.executable, "-m", "compileall", "-q", *app_sources, "scripts", "tests"],
        [sys.executable, "-m", "ruff", "check", "--exclude", "app/data", "app", "scripts", "tests"],
        [sys.executable, "-m", "pip", "check"],
        [sys.executable, "-m", "scripts.safety_check"],
        [sys.executable, "-m", "pytest", "-q"],
    ]
    for command in commands:
        print("+ " + " ".join(command), flush=True)
        result = subprocess.run(command, env=env)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
