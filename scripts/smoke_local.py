"""Start real local servers, probe health, then stop them. No job search or model download."""
from __future__ import annotations
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="jobcopilot-smoke-") as directory:
        env = os.environ | {"USE_LOCAL_MODELS": "false", "HF_HUB_OFFLINE": "1",
            "DATABASE_URL": "sqlite:///" + (Path(directory) / "tracker.db").as_posix()}
        for name in ("api", "streamlit"):
            port = free_port()
            args = ([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                     "--port", str(port), "--no-proxy-headers", "--no-access-log"] if name == "api" else
                    [sys.executable, "-m", "streamlit", "run", "app/ui/streamlit_app.py",
                     "--server.address", "127.0.0.1", "--server.port", str(port), "--server.headless", "true"])
            route = "/health" if name == "api" else "/_stcore/health"
            with (Path(directory) / (name + ".log")).open("w+", encoding="utf-8") as log:
                process = subprocess.Popen(args, cwd=root, env=env, stdout=log, stderr=log,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
                try:
                    deadline = time.monotonic() + 30
                    while time.monotonic() < deadline:
                        if process.poll() is not None:
                            break
                        try:
                            with urlopen(f"http://127.0.0.1:{port}{route}", timeout=1) as response:
                                if response.status == 200:
                                    print(f"{name}: GET {route} -> 200", flush=True)
                                    break
                        except OSError:
                            time.sleep(0.2)
                    else:
                        raise RuntimeError(f"{name}: startup timed out")
                    if process.poll() is not None:
                        log.seek(0)
                        raise RuntimeError(f"{name}: server exited: " + log.read()[-2000:])
                finally:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
