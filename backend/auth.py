# File: backend/auth.py

import os
from typing import Any, Dict

import jwt
from litestar import Request
from litestar.exceptions import NotAuthorizedException

# 1. Load the Supabase URL from your .env file.
JWKS_URL = os.getenv("JWKS_URL")
if not JWKS_URL:
    raise RuntimeError("JWKS_URL is not set in the environment. Please add it to your .env file.")

# 2. This is the public URL where Supabase lists its signing keys.
#    It's a standard called a JSON Web Key Set (JWKS).
JWKS_URL = JWKS_URL

# 3. Create a client that can fetch and cache the public keys.
#    This is efficient because it won't re-download the keys on every request.
jwks_client = jwt.PyJWKClient(JWKS_URL)

def get_current_user_from_token(request: Request) -> Dict[str, Any]:
    """
    This is a Litestar "dependency". It's a reusable function that will:
    1. Extract the JWT from the "Authorization: Bearer <token>" header.
    2. Verify the token is valid using Supabase's public keys.
    3. Return the token's contents (the "payload") if it's valid.

    If any step fails, it raises an exception, and Litestar automatically
    stops the request and sends an appropriate error to the client.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise NotAuthorizedException("Authorization header is missing")

    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise NotAuthorizedException("Invalid authorization header format. Must be 'Bearer <token>'")

    token = parts[1]
    try:
        # Get the specific public key that was used to sign this token
        signing_key = jwks_client.get_signing_key_from_jwt(token).key

        # Decode and validate the token. The audience and issuer checks are
        # crucial security steps to ensure the token is for your app.
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            audience="authenticated",
            issuer=f"{SUPABASE_URL}/auth/v1",
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise NotAuthorizedException("Token has expired")
    except (jwt.InvalidTokenError, jwt.exceptions.DecodeError) as e:
        # Catches all other validation errors (bad signature, wrong issuer, etc.)
        raise NotAuthorizedException(f"Invalid token: {e}")