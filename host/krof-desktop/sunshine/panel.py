"""Private Tailscale Serve backend. Socket activation only."""
import asyncio
import json
import os
from pathlib import Path
import secrets
import socket

from aiohttp import web


async def command(action):
    reader, writer = await asyncio.open_unix_connection("/run/sunshine-control.sock")
    try:
        writer.write((action + "\n").encode())
        await writer.drain()
        return json.loads(await reader.readline())
    finally:
        writer.close()
        await writer.wait_closed()


def application(owner, origin):
    if not owner or not origin.startswith("https://") or not origin.endswith(":8443"):
        raise ValueError("Set the panel owner and exact HTTPS origin")
    token = secrets.token_urlsafe()
    page = Path(__file__).with_name("panel.html").read_text().replace("TOKEN_HERE", token)

    @web.middleware
    async def authorize(request, handler):
        if request.headers.getall("Tailscale-User-Login", []) != [owner]:
            raise web.HTTPForbidden()
        if request.method == "POST" and (
                request.headers.getall("Origin", []) != [origin] or
                request.headers.getall("X-Display-Token", []) != [token]):
            raise web.HTTPForbidden()
        response = await handler(request)
        response.headers.update({
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
                                       "script-src 'unsafe-inline'; connect-src 'self'; "
                                       "frame-ancestors 'none'; base-uri 'none'",
            "X-Content-Type-Options": "nosniff",
        })
        return response

    async def index(request):
        return web.Response(text=page, content_type="text/html")

    async def api(request):
        action = request.match_info.get("action", "status")
        if request.method == "POST" and action not in (
                "remote", "local", "restart", "recover", "accept", "cancel"):
            raise web.HTTPNotFound()
        try:
            async with asyncio.timeout(105):
                result = await command(action)
        except (OSError, ValueError, TimeoutError):
            raise web.HTTPConflict(text="Controller busy or unavailable. Check status and retry.")
        return web.json_response(result)

    app = web.Application(middlewares=[authorize])
    app.router.add_get("/", index)
    app.router.add_get("/status", api)
    app.router.add_post("/action/{action}", api)
    return app


if __name__ == "__main__":
    web.run_app(application(os.environ["OWNER"], os.environ["ORIGIN"]),
                sock=socket.socket(fileno=3), access_log=None)
