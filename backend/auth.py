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
# Load Supabase configuration from environment variables.
JWKS_URL = os.getenv("JWKS_URL")
if not JWKS_URL:
    raise RuntimeError("JWKS_URL is not set. Please add it to your .env file.")

# This client efficiently fetches and caches the public keys.
jwks_client = jwt.PyJWKClient(JWKS_URL)

# --- User Data Model ---

@dataclass
class User:
    """Represents the authenticated user data extracted from the JWT."""
    id: str      # Corresponds to the 'sub' (subject) claim, which is the Supabase User ID.
    role: str    # Corresponds to the 'role' claim (e.g., 'authenticated').
    email: Optional[str] = None # Corresponds to the 'email' claim.

# --- Core Validation Logic ---

def _decode_and_validate_token(token: str) -> Dict[str, Any]:
    """
    Internal helper to perform the core JWT validation.
    
    This function decodes the token, verifies its signature against the JWKS,
    and checks critical claims like audience and issuer.

    Raises various `jwt` exceptions on failure.
    """
    signing_key = jwks_client.get_signing_key_from_jwt(token).key
    
    # Decode, verifying the signature, expiration, audience, and issuer.
    return jwt.decode(
        token,
        signing_key,
        algorithms=["RS256"],
        audience="authenticated",
        issuer=f"{JWKS_URL}/auth/v1",
    )

# --- Litestar Dependencies ---

def get_current_user(request: Request) -> User:
    """
    A required dependency that validates the JWT and returns a User object.
    
    If the token is missing, invalid, or expired, this will raise a
    NotAuthorizedException, immediately stopping the request with a 401 error.
    """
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
    """
    An optional dependency that returns a User object if a valid token is present,
    otherwise returns None. This function will never raise an authorization exception.
    
    This is useful for endpoints that have different behavior for anonymous vs.
    authenticated users (e.g., showing a "bookmark" button).
    """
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
        # If ANY error occurs during token validation (expired, invalid signature, etc.),
        # we simply treat the user as anonymous.
        return None