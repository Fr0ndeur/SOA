"""JWT validation and routing for the local taxi API."""
import os
import re
import time

import httpx
import jwt
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest


ISSUER = os.environ["JWT_ISSUER"]
AUDIENCE = "taxi-api"
DISPATCH = "http://dispatch:8000"
jwks = PyJWKClient(os.environ["JWKS_URL"], lifespan=300, timeout=3)
RIDE = r"rides/[0-9a-fA-F-]{36}"
ROUTES = [
    ("GET", re.compile("vehicles"), "list_vehicles"),
    ("POST", re.compile("vehicles"), "register_vehicle"),
    ("POST", re.compile("rides"), "order_ride"),
    ("GET", re.compile(RIDE), "get_ride"),
    ("POST", re.compile(RIDE + "/complete"), "complete_ride"),
    ("GET", re.compile(r"loyalty/[a-zA-Z0-9_-]{1,40}"), "get_loyalty"),
]

REQUESTS = Counter("taxi_gateway_requests", "Requests at the taxi gateway", ["operation", "status"])
LATENCY = Histogram("taxi_gateway_duration_seconds", "Gateway request duration", ["operation"])

app = FastAPI(title="Taxi secured gateway", docs_url=None, openapi_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware, allow_origins=["http://localhost:8044"],
    allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"],
    expose_headers=["WWW-Authenticate"],
)


def authenticate(authorization, scope):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required", headers={"WWW-Authenticate": "Bearer"})
    token = authorization[7:]
    try:
        key = jwks.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=AUDIENCE, issuer=ISSUER,
                            options={"require": ["exp", "iss", "aud", "sub", "iat"]})
        scopes = claims.get("scope", "")
        if not isinstance(scopes, str):
            raise jwt.InvalidTokenError("Invalid scope")
    except PyJWKClientConnectionError as error:
        raise HTTPException(503, "Authorization server keys unavailable") from error
    except jwt.PyJWTError as error:
        raise HTTPException(401, "Invalid or expired access token",
                            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'}) from error
    if scope not in scopes.split():
        raise HTTPException(403, f"Missing scope: {scope}",
                            headers={"WWW-Authenticate": f'Bearer error="insufficient_scope", scope="{scope}"'})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.api_route("/{path:path}", methods=["GET", "POST"])
async def proxy(path: str, request: Request):
    operation = next((name for method, pattern, name in ROUTES
                      if method == request.method and pattern.fullmatch(path)), None)
    if operation is None:
        raise HTTPException(404, "No public route")
    scope = "taxi:read" if request.method == "GET" else "taxi:write"
    started = time.perf_counter()
    status = 500
    try:
        await run_in_threadpool(authenticate, request.headers.get("authorization"), scope)
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            upstream = await client.request(
                request.method, f"{DISPATCH}/{path}", content=await request.body(),
                headers={"Content-Type": request.headers.get("content-type", "application/json")},
            )
        status = upstream.status_code
        return Response(upstream.content, status_code=status, media_type=upstream.headers.get("content-type"))
    except HTTPException as error:
        status = error.status_code
        raise
    except httpx.RequestError as error:
        status = 503
        raise HTTPException(status, "Dispatch unavailable") from error
    finally:
        REQUESTS.labels(operation, status).inc()
        LATENCY.labels(operation).observe(time.perf_counter() - started)
