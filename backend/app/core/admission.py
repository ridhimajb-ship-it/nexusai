"""Single-worker admission controls. Never trust client forwarding headers."""
from collections import deque
from time import monotonic

from fastapi import HTTPException
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.core.db import settings


class Admission:
    def __init__(self, app):
        self.app = app
        self.recent = {"auth": deque(), "api": deque()}
        self.uploads = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def reject(code, reason, headers=None):
            return await JSONResponse({"detail": reason}, code, headers)(scope, receive, send)

        path = scope["path"].rstrip("/")
        auth = path.startswith("/auth/")
        queue = self.recent["auth" if auth else "api"]
        now = monotonic()
        while queue and queue[0] <= now - 60:
            queue.popleft()
        if len(queue) >= (settings.auth_per_minute if auth else settings.api_per_minute):
            return await reject(429, "Request limit reached", {"Retry-After": str(int(queue[0]+60-now)+1)})
        queue.append(now)

        headers = Headers(scope=scope)
        upload = scope["method"] == "POST" and path.endswith("/documents")
        limit = (settings.max_upload_mb * 1024**2 if upload else 0) + 65536
        length = headers.get("content-length", "0")
        if len(length) > 12 or not length.isascii() or not length.isdecimal():
            return await reject(400, "Invalid content length")
        if int(length) > limit:
            return await reject(413, "Request too large")
        if upload:
            if not headers.get("authorization", "").lower().startswith("bearer "):
                return await reject(401, "Sign in again")
            if self.uploads >= 2:
                return await reject(429, "Upload capacity reached", {"Retry-After": "5"})
            self.uploads += 1

        async def bounded():
            nonlocal limit
            message = await receive()
            limit -= len(message.get("body", b""))
            if limit < 0:
                raise HTTPException(413, "Request too large")
            return message

        try:
            await self.app(scope, bounded, send)
        finally:
            if upload:
                self.uploads -= 1
