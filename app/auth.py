import base64

import jwt
from cryptography.hazmat.primitives.serialization import load_der_public_key
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

public_key = load_der_public_key(base64.b64decode(settings.jwt_public_key))
bearer = HTTPBearer(auto_error=False)


def verified_token(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    if credentials is not None:
        try:
            jwt.decode(credentials.credentials, public_key, algorithms=["RS256"],
                       options={"require": ["sub", "exp"]})
            return credentials.credentials
        except jwt.InvalidTokenError:
            pass
    raise HTTPException(401, "Invalid or missing token", {"WWW-Authenticate": "Bearer"})