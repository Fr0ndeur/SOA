import os

import jwt
from fastapi import HTTPException
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError

ISSUER = os.getenv("JWT_ISSUER", "http://localhost:8180/realms/soa")
AUDIENCE = os.getenv("JWT_AUDIENCE", "soa-api")
JWKS_URL = os.getenv("JWKS_URL", f"{ISSUER}/protocol/openid-connect/certs")
jwks = PyJWKClient(JWKS_URL, cache_jwk_set=True, lifespan=300, timeout=5)


def authenticate(authorization: str | None, required_scope: str | None = None) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required", headers={"WWW-Authenticate": "Bearer"})
    token = authorization[7:]
    try:
        key = jwks.get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": ["exp", "iss", "aud", "sub", "iat"]},
        )
        if not isinstance(claims.get("scope", ""), str):
            raise jwt.InvalidTokenError("Invalid scope claim")
    except PyJWKClientConnectionError as exc:
        raise HTTPException(503, "Authorization server keys unavailable") from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(401, "Invalid or expired access token", headers={"WWW-Authenticate": 'Bearer error="invalid_token"'}) from exc
    if required_scope and required_scope not in claims.get("scope", "").split():
        raise HTTPException(
            403,
            f"Missing scope: {required_scope}",
            headers={"WWW-Authenticate": f'Bearer error="insufficient_scope", scope="{required_scope}"'},
        )
    return claims
