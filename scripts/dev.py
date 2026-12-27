"""Start the local API and web app, or verify both once with --check."""
import asyncio
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
import time
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / ".local" / "dev.log"
LOCAL = build_opener(ProxyHandler({}))
sys.path.insert(0, str(ROOT / "backend"))
stage = "bootstrap"


def report(service: str, message: str) -> None:
    global stage
    stage = service
    line = f"[{service}] {message}"
    print(line, flush=True)
    try:
        LOG.parent.mkdir(exist_ok=True)
        with LOG.open("a", encoding="utf-8") as out:
            print(datetime.now().isoformat(timespec="seconds"), line, file=out)
    except OSError:
        print("[Log] Cannot append .local/dev.log", file=sys.stderr)


class LaunchError(Exception):
    """Only fixed diagnostics and non-secret status values belong here."""


def database() -> None:
    report("Environment", "Validating API settings without displaying credentials...")
    from pydantic import ValidationError
    try:
        from app.core.db import engine, settings
    except ValidationError as exc:
        fields = ", ".join(str(e["loc"][0]).upper() if e["loc"] else "chunk limits"
                           for e in exc.errors(include_input=False))
        raise LaunchError(f"Invalid or missing .env settings: {fields}") from None
    if "--external" not in sys.argv and (
        engine.url.host not in ("127.0.0.1", "localhost") or engine.url.port != 55438
    ):
        raise LaunchError("DATABASE_URL does not target local port 55438. Use -ExternalDatabase for a separate database.")
    for label, path in [("BGE", settings.model_path), ("MiniLM", settings.reranker_path)]:
        if not (path / "model.safetensors").is_file():
            report("Environment", f"Warning: {label} model missing. See README setup before indexing or retrieval.")

    from sqlalchemy import text
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    async def query(sql: str):
        try:
            async with engine.connect() as conn:
                return await conn.scalar(text(sql))
        finally:
            await engine.dispose()

    report("PostgreSQL", "Testing authenticated connection...")
    if asyncio.run(asyncio.wait_for(query("SELECT 1"), 12)) != 1:
        raise LaunchError("Connection check failed.")
    report("Alembic", "Connected. Applying pending migrations...")
    config = Config("alembic.ini")
    head = ScriptDirectory.from_config(config).get_current_head()
    command.upgrade(config, "head")
    revision = asyncio.run(query("SELECT version_num FROM alembic_version"))
    if revision != head:
        raise LaunchError("Database revision differs from migration head.")
    report("Alembic", f"Verified revision {head} (head).")


def ready(url: str, alive, expected: str) -> None:
    deadline = time.monotonic() + 120
    next_report = time.monotonic() + 10
    reason = "no response"
    while time.monotonic() < deadline:
        alive()
        try:
            with LOCAL.open(url, timeout=5) as response:
                if response.status == 200 and expected in response.read().decode("utf-8"):
                    report(stage, f"HTTP 200 {response.url}")
                    return
                raise LaunchError("Unexpected service response. Check port ownership.")
        except HTTPError as exc:
            raise LaunchError(f"HTTP {exc.code} from {url}. Check the service output above.") from None
        except OSError as exc:
            reason = type(exc).__name__
        if time.monotonic() >= next_report:
            report(stage, f"Still waiting for {url} ({reason})...")
            next_report = time.monotonic() + 10
        time.sleep(0.3)
    raise LaunchError(f"Timed out waiting for {url} ({reason}).")


def run() -> None:
    database()
    report("FastAPI", "Importing API and opening the local Qdrant store...")
    import uvicorn
    from app.main import app

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000, access_log=False))
    # The supervisor owns console interrupts. No Click wrapper or shared stdin.
    worker = Thread(target=server.run, name="nexus-api", daemon=True)
    web = None

    def alive():
        if not worker.is_alive():
            raise LaunchError("FastAPI stopped. Check port 8000, Qdrant lock and startup output.")
        if web is not None and web.poll() is not None:
            raise LaunchError(f"Next.js exited with code {web.returncode}. Check port 3000 and the frontend dependencies.")

    worker.start()
    try:
        ready("http://127.0.0.1:8000/openapi.json", alive, '"NexusAI"')
        report("Next.js", "Starting the development server and compiling the login page...")
        env = {k:v for k,v in os.environ.items() if k.upper() not in
               {"JWT_SECRET", "DATABASE_URL", "GEMINI_API_KEY", "GOOGLE_API_KEY"}}
        env.update(NEXT_TELEMETRY_DISABLED="1", NEXUS_BACKEND="http://127.0.0.1:8000")
        web = subprocess.Popen(["node", "node_modules/next/dist/bin/next", "dev",
                                "-H", "127.0.0.1", "-p", "3000"],
                               cwd=ROOT/"frontend", env=env, stdin=subprocess.DEVNULL)
        ready("http://127.0.0.1:3000/", alive, "NexusAI")
        alive()
        report("NexusAI", "Ready at http://127.0.0.1:3000/  |  Ctrl+C to stop")
        if "--check" not in sys.argv:
            while True:
                time.sleep(0.5)
                alive()
    finally:
        server.should_exit = True
        if web is not None and web.poll() is None:
            web.terminate()
            web.wait(timeout=10)
        worker.join(timeout=15)


if __name__ == "__main__":
    try:
        run()
    except KeyboardInterrupt:
        report(stage, "Keyboard interrupt received. Stopping local services.")
        sys.exit(130 if stage != "NexusAI" else 0)
    except LaunchError as exc:
        report(stage, str(exc))
        sys.exit(1)
    except Exception as exc:
        hints = {"Environment": "Check .env format and Python dependencies.",
                 "PostgreSQL": "Check DATABASE_URL, server status and port.",
                 "Alembic": "Check database permissions and the migration revision.",
                 "FastAPI": "Check Python dependencies and Qdrant storage.",
                 "Next.js": "Check Node.js and frontend/node_modules."}
        report(stage, f"{type(exc).__name__}. {hints.get(stage, 'Check service output above.')}")
        sys.exit(1)
