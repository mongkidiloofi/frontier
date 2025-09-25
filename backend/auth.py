"""
This module handles JWT-based authentication and user identification for the
asynchronous Litestar application.

It provides a chain of dependencies that:
1. Asynchronously and non-blockingly validate JWTs against Supabase's public keys (JWKS).
2. Extract a 'TokenUser' object with the raw token data.
3. Use the user ID from the token to fetch the corresponding 'Profile' ORM model
   from the database, leveraging Litestar's dependency injection for repositories.
"""
import asyncio
import os
from dataclasses import dataclass
from typing import Any, Dict, Optional
from uuid import UUID

import jwt
from dotenv import load_dotenv
from litestar import Request
from litestar.exceptions import NotAuthorizedException

from backend.model.profile import Profile
from backend.model.profile_repository import ProfileRepository

# --- Configuration ---
load_dotenv()
SUPABASE_URL = os.getenv("SUPABASE_URL")
if not SUPABASE_URL:
    raise ValueError("FATAL ERROR: SUPABASE_URL is not set in the environment or .env file.")

JWKS_URL = f"{SUPABASE_URL}/auth/v1/.well-known/jwks.json"
# The PyJWKClient caches keys automatically, reducing network overhead.
jwks_client = jwt.PyJWKClient(JWKS_URL)


# --- Data Models for Dependencies ---
@dataclass
class TokenUser:
    """Represents the raw, validated user data extracted from the JWT payload."""
    id: UUID  # Corresponds to the 'sub' (subject) claim.
    role: str  # Corresponds to the 'role' claim.
    email: Optional[str] = None  # Corresponds to the 'email' claim.
    raw_payload: Dict[str, Any] = None # Stores the full token payload for extra data


# --- Core Validation Logic ---
def _decode_and_validate_token_sync(token: str) -> Dict[str, Any]:
    """
    Internal SYNCHRONOUS helper. This contains the blocking I/O (on first call)
    and CPU-bound work that will be run in a separate thread.
    """
    try:
        # This can perform a blocking network request to fetch keys the first time.
        signing_key = jwks_client.get_signing_key_from_jwt(token).key
        # This is CPU-bound (cryptography).
        return jwt.decode(
            token,
            signing_key,
            algorithms=["RS256", "ES256"],  # Supabase uses asymmetric algorithms
            audience="authenticated",
            issuer=f"{SUPABASE_URL}/auth/v1",
        )
    except jwt.PyJWTError as e:
        # Re-raise to be caught by the async wrapper.
        raise NotAuthorizedException(str(e))


async def _decode_token_async(token: str) -> Dict[str, Any]:
    """
    Asynchronously decodes the token by running the synchronous, blocking
    validation logic in a separate thread. This prevents blocking the event loop.
    """
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,  # Use the default thread pool executor
        _decode_and_validate_token_sync,
        token
    )


# --- Litestar Dependencies ---
async def get_token_user(request: Request) -> TokenUser:
    """
    (Dependency) Validates the JWT and returns its payload as a TokenUser.

    This is the foundational auth dependency. It performs the pure "is this a valid token?"
    check without interacting with our application database. It raises an exception
    if authentication fails, protecting the endpoint.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise NotAuthorizedException("Authorization header is missing")

    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise NotAuthorizedException("Invalid header format. Must be 'Bearer <token>'")

    token = parts[1]
    try:
        payload = await _decode_token_async(token)
        return TokenUser(
            id=UUID(payload["sub"]),
            role=payload.get("role", "authenticated"),
            email=payload.get("email"),
            raw_payload=payload
        )
    except NotAuthorizedException as e:
        # Pass through exceptions from the decoding function
        raise e
    except (ValueError, KeyError):
        # Catches bad UUIDs in 'sub' or a missing 'sub' claim.
        raise NotAuthorizedException("Invalid token payload.")


async def get_current_profile(
    token_user: TokenUser, profile_repo: ProfileRepository
) -> Profile:
    """
    (Dependency) Gets the full user profile from the database for an authenticated user.

    This dependency chains from `get_token_user`. It assumes the token is already
    validated and focuses solely on fetching the corresponding Profile from the database.
    It raises an exception if the user has a valid token but no profile, which is
    a critical security check for protected endpoints.
    """
    profile = await profile_repo.get_by_id(token_user.id)
    if not profile:
        # A valid token for a non-existent profile is an authorization failure.
        raise NotAuthorizedException("User profile does not exist for this token.")
    return profile


async def get_optional_profile(
    request: Request, profile_repo: ProfileRepository
) -> Optional[Profile]:
    """
    (Dependency) Returns a user Profile if authenticated, otherwise returns None.

    This is for public endpoints that can optionally behave differently for logged-in
    users. It never raises an exception, making it safe for default use.
    """

    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ")[1]
    try:
        payload = await _decode_token_async(token)
        user_id = UUID(payload["sub"])
        return await profile_repo.get_by_id(user_id)
    except (NotAuthorizedException, ValueError, KeyError):
        # Any validation or parsing error means the user is not authenticated.
        return None