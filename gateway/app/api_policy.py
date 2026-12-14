"""HTTP caller roles, rate limits and conversation scope."""

import hashlib
import hmac
import os
import re
from collections import OrderedDict
from contextvars import ContextVar
from time import monotonic
from uuid import uuid4

from fastapi.responses import JSONResponse

conversation = ContextVar("conversation", default="local")
caller = ContextVar("caller", default="local")
buckets = OrderedDict()
ROLES = ("admin", "operator", "viewer")


def bearer_role(request, mock):
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    token = token if scheme.lower() == "bearer" else ""
    for role in ROLES:
        secret = os.getenv(f"GATEWAY_{role.upper()}_TOKEN", "")
        if secret and hmac.compare_digest(token.encode(), secret.encode()):
            return role, hashlib.sha256(secret.encode()).hexdigest()
    remote = request.client.host if request.client else ""
    if mock and not any(os.getenv(f"GATEWAY_{role.upper()}_TOKEN") for role in ROLES):
        if remote in {"127.0.0.1", "::1", "testclient"} or (not remote and request.url.hostname == "testserver"):
            return "admin", "local"
    return None, "anonymous"


async def protect(request, call_next, mock):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    role, principal = bearer_role(request, mock)
    if not role:
        return JSONResponse({"detail": "Valid Bearer credentials required"}, 401)
    if request.method not in {"GET", "HEAD"}:
        config = request.url.path in {"/api/nodes/provision", "/api/tinyrag/scenes"}
        config |= request.url.path.startswith("/api/mock/")
        if role == "viewer" or (config and role != "admin"):
            return JSONResponse({"detail": "Insufficient role"}, 403)
    header = request.headers.get("x-session-id")
    if header and not re.fullmatch(r"[a-zA-Z0-9_-]{16,80}", header):
        return JSONResponse({"detail": "Invalid session identifier"}, 422)
    if request.method != "GET":
        size = request.headers.get("content-length")
        if request.headers.get("transfer-encoding") and size is None:
            return JSONResponse({"detail": "Content-Length required for API writes"}, 411)
        if size and (not size.isdecimal() or int(size) > 16384):
            return JSONResponse({"detail": "Body too large"}, 413)
        now = int(monotonic() // 60)
        key = (principal, request.client.host if request.client else "")
        window, count = buckets.get(key, (now, 0))
        count = count + 1 if now == window else 1
        if count > 90:
            return JSONResponse({"detail": "Too many requests"}, 429)
        buckets[key] = (now, count)
        buckets.move_to_end(key)
        while len(buckets) > 512:
            buckets.popitem(last=False)
    scope = f"{principal}:{header}" if header else ("local" if principal == "local" else uuid4().hex)
    reset = conversation.set(scope)
    reset_caller = caller.set(principal)
    try:
        return await call_next(request)
    finally:
        caller.reset(reset_caller)
        conversation.reset(reset)
