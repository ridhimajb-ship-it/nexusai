"""Run only inside the isolated test_backend.ps1 -Browser environment."""
import os
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
import subprocess
import sys
import time
from contextlib import ExitStack
from urllib.request import urlopen

if not os.environ.get("NEXUS_TEST_DATABASE") or os.environ["DATABASE_URL"] != os.environ["NEXUS_TEST_DATABASE"]:
    raise SystemExit("Use scripts/test_backend.ps1 -Browser")

web = Path(__file__).resolve().parents[1] / "frontend"
public = {k:v for k,v in os.environ.items() if k.upper() not in
          {"JWT_SECRET", "DATABASE_URL","NEXUS_TEST_DATABASE","GEMINI_API_KEY","GOOGLE_API_KEY","QDRANT_PATH"}}
public.update(NEXT_TELEMETRY_DISABLED="1", NEXUS_BACKEND="http://127.0.0.1:18000", NEXUS_BROWSER_TEST="1")


def start(stack, cmd, cwd, env, url):
    process = subprocess.Popen(cmd,cwd=cwd,env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    def shutdown():
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=15)
    stack.callback(shutdown)
    for _ in range(180):
        if process.poll() is not None:
            raise SystemExit("Test server stopped")
        try:
            with urlopen(url,timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(1)
    raise SystemExit("Test startup timed out")


pdf = Path(os.environ["QDRANT_PATH"]).with_suffix(".pdf")
canvas = Canvas(str(pdf))
canvas.drawString(60, 720, "Saturn orbits the Sun once every 29 Earth years.")
canvas.save()
public["DEMO_PDF"] = str(pdf)

# Cold model startup and a full benchmark can exceed the expiry fixture's TTL.
def suite(minutes, grep):
    with ExitStack() as stack:
        start(stack,[sys.executable,"-m","uvicorn","app.main:app","--port","18000","--host","127.0.0.1"],
              web.parent/"backend",dict(os.environ,GEMINI_ENABLED="false",JWT_EXPIRE_MINUTES=minutes),
              public["NEXUS_BACKEND"]+"/openapi.json")
        for port in (13000,13001):
            env = public if port == 13000 else dict(public,NEXUS_BACKEND="http://127.0.0.1:1")
            start(stack,["node","node_modules/next/dist/bin/next","start","-H","127.0.0.1","-p",str(port)],
                  web,env,f"http://127.0.0.1:{port}/login")
        return subprocess.call(["node","node_modules/@playwright/test/cli.js","test",grep,"expired signed session"],cwd=web,env=public)


regular = suite("10", "--grep-invert")
expiry = suite("1", "--grep")
sys.exit(regular or expiry)
