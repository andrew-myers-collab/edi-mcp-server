"""Optional bearer token check for HTTP mode, as a small pure-ASGI wrapper."""
import hmac

MIN_TOKEN = 32
REFUSED = b'{"error":"MCP009 missing or wrong bearer token"}'


def bearer_guard(app, token):
    """Return an ASGI app that passes a request to app only with 'Authorization: Bearer <token>'."""
    expected = f"Bearer {token}".encode("utf-8")

    async def guarded(scope, receive, send):
        if scope["type"] == "lifespan":
            return await app(scope, receive, send)
        given = dict(scope.get("headers") or []).get(b"authorization", b"")
        if scope["type"] == "http" and hmac.compare_digest(given, expected):
            return await app(scope, receive, send)
        if scope["type"] != "http":
            return await send({"type": "websocket.close", "code": 1008})
        await send({"type": "http.response.start", "status": 401,
                    "headers": [(b"content-type", b"application/json"), (b"www-authenticate", b"Bearer"),
                                (b"content-length", str(len(REFUSED)).encode())]})
        await send({"type": "http.response.body", "body": REFUSED})

    return guarded
