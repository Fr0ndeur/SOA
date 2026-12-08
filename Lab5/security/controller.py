import os
import re
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response

from token_auth import ISSUER, authenticate

router = APIRouter()
STATIC = Path(__file__).parent / "static"

# A scope authorizes access to a service resource, not arbitrary proxy URLs.
ROUTES = [
    ("GET", re.compile(r"users(?:/[0-9]+)?"), "profile:read", os.getenv("PROFILES_URL", "http://profiles:8000")),
    ("POST", re.compile(r"sessions"), "tracking:write", os.getenv("TRACKING_URL", "http://tracking:8000")),
    ("GET", re.compile(r"sessions/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"), "tracking:read", os.getenv("TRACKING_URL", "http://tracking:8000")),
    ("GET", re.compile(r"reports/[0-9]+"), "reports:read", os.getenv("REPORTING_URL", "http://reporting:8000")),
]


@router.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@router.get("/app.js")
def javascript():
    return FileResponse(STATIC / "app.js", media_type="text/javascript")


@router.get("/config")
def config():
    return {"issuer": ISSUER, "clientId": "soa-browser"}


@router.get("/health")
def health():
    return {"status": "ok", "service": "secured-gateway"}


@router.get("/auth/me")
async def me(request: Request):
    claims = await run_in_threadpool(authenticate, request.headers.get("authorization"))
    return {name: claims.get(name) for name in ("sub", "preferred_username", "iss", "aud", "scope", "exp")}


@router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(path: str, request: Request):
    route = next((row for row in ROUTES if row[0] == request.method and row[1].fullmatch(path)), None)
    if not route:
        raise HTTPException(404, "No public route")
    _, _, scope, upstream = route
    await run_in_threadpool(authenticate, request.headers.get("authorization"), scope)
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
            response = await client.request(
                request.method,
                f"{upstream}/{path}",
                params=request.query_params,
                content=await request.body(),
                headers={name: request.headers[name] for name in ("content-type", "authorization", "origin") if name in request.headers},
            )
    except httpx.RequestError as exc:
        raise HTTPException(502, "Upstream service unavailable") from exc
    # httpx decompresses the body; retain framework CORS headers, remove transport headers.
    blocked = {"content-length", "content-encoding", "transfer-encoding", "connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "upgrade"}
    headers = {key: value for key, value in response.headers.items() if key.lower() not in blocked}
    return Response(response.content, status_code=response.status_code, headers=headers)
