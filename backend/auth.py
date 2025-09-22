"""
This module handles JWT-based authentication and user identification.

It provides Litestar dependencies for both required and optional authentication,
validating JWTs against the public keys provided by Supabase.
"""

import os
from typing import Any, Dict, Optional
from dataclasses import dataclass

import jwt
from litestar import Request
from litestar.exceptions import NotAuthorizedException

# --- Configuration ---
JWKS_URL = os.getenv("JWKS_URL")
if not JWKS_URL:
    raise RuntimeError("JWKS_URL is not set. Please add it to your .env file.")

# --- CORRECTED ISSUER DERIVATION ---
# The correct issuer is the JWKS URL without the final path component.
# We derive it here to ensure it's always in sync.
JWKS_URL_SUFFIX = "/.well-known/jwks.json"
if not JWKS_URL.endswith(JWKS_URL_SUFFIX):
    raise RuntimeError(f"JWKS_URL in .env file must be the full path ending with '{JWKS_URL_SUFFIX}'")
ISSUER = JWKS_URL.removesuffix(JWKS_URL_SUFFIX)


# This client efficiently fetches and caches the public keys.
jwks_client = jwt.PyJWKClient(JWKS_URL)

# --- User Data Model ---

@dataclass
class User:
    """Represents the authenticated user data extracted from the JWT."""
    id: str
    role: str
    email: Optional[str] = None

# --- Core Validation Logic ---

def _decode_and_validate_token(token: str) -> Dict[str, Any]:
    """
    Internal helper to perform the core JWT validation.
    """
    signing_key = jwks_client.get_signing_key_from_jwt(token).key
    
    return jwt.decode(
        token,
        signing_key,
        algorithms=["ES256"], # This is correct for your ECC key type
        audience="authenticated",
        # --- FIX: Use the correctly derived ISSUER variable ---
        issuer=ISSUER,
    )

# --- Litestar Dependencies (No changes needed below this line) ---

def get_current_user(request: Request) -> User:
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise NotAuthorizedException("Authorization header is missing")

    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise NotAuthorizedException("Invalid header format. Must be 'Bearer <token>'")

    token = parts[1]
    try:
        payload = _decode_and_validate_token(token)
        return User(
            id=payload["sub"],
            role=payload.get("role", "authenticated"),
            email=payload.get("email")
        )
    except jwt.ExpiredSignatureError:
        raise NotAuthorizedException("Token has expired")
    except (jwt.InvalidTokenError, jwt.exceptions.DecodeError) as e:
        raise NotAuthorizedException(f"Invalid token: {e}")

def get_optional_user(request: Request) -> Optional[User]:
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        return None

    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None

    token = parts[1]
    try:
        payload = _decode_and_validate_token(token)
        return User(
            id=payload["sub"],
            role=payload.get("role", "authenticated"),
            email=payload.get("email")
        )
    except Exception:
        return None