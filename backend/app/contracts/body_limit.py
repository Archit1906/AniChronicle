"""Bound authenticated mutation bodies before parsing them."""

import asyncio

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.contracts.errors import error_response

MAX_BOOTSTRAP_BYTES = 16_384
BOOTSTRAP_READ_TIMEOUT = 5.0


class ProfileBodyLimit:
    def __init__(
        self,
        app: ASGIApp,
        max_bytes: int = MAX_BOOTSTRAP_BYTES,
        read_timeout: float = BOOTSTRAP_READ_TIMEOUT,
    ) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self.read_timeout = read_timeout

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or not scope["path"].startswith("/v1/")
            or scope["method"] not in ("POST", "PATCH", "DELETE")
        ):
            await self.app(scope, receive, send)
            return

        limit = self.max_bytes if scope["path"] == "/v1/me/bootstrap" else 65536
        request = Request(scope, receive)
        declared = request.headers.getlist("content-length")
        if declared:
            if len(declared) != 1 or not declared[0].isascii() or not declared[0].isdecimal():
                await error_response(request, 400)(scope, receive, send)
                return
            if len(declared[0]) > 10 or int(declared[0]) > limit:
                await error_response(request, 413)(scope, receive, send)
                return

        buffer = bytearray()
        try:
            async with asyncio.timeout(self.read_timeout):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    chunk = message.get("body", b"")
                    if len(buffer) + len(chunk) > limit:
                        await error_response(request, 413)(scope, receive, send)
                        return
                    buffer.extend(chunk)
                    if not message.get("more_body", False):
                        break
        except TimeoutError:
            await error_response(request, 408)(scope, receive, send)
            return

        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(buffer), "more_body": False}

        await self.app(scope, replay, send)
