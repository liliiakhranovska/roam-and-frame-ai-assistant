import base64

import uuid
from dataclasses import dataclass

import jwt
from cryptography.hazmat.primitives.serialization import load_der_public_key
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

public_key = load_der_public_key(base64.b64decode(settings.jwt_public_key))
bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Caller:
    customer_id: uuid.UUID
    token: str
    is_admin: bool = False


def current_caller(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> Caller:
    if credentials is not None:
        try:
            claims = jwt.decode(credentials.credentials, public_key, algorithms=["RS256"],
                                options={"require": ["sub", "exp"]})
            return Caller(uuid.UUID(claims["sub"]), credentials.credentials,
                          "ADMIN" in claims.get("roles", []))
        except (jwt.InvalidTokenError, ValueError):
            pass
    raise HTTPException(401, "Invalid or missing token", {"WWW-Authenticate": "Bearer"})