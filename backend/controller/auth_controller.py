"""
This module defines the controller for public authentication-related actions.
It handles endpoints that do not require a user to be pre-authenticated,
such as the registration of a new anonymous user.
"""

from litestar import Controller, post
from pydantic import BaseModel, Field

from backend.services.auth_service import AuthService


# --- Data Transfer Objects (DTOs) ---

class AnonRegisterData(BaseModel):
    """
    Defines the shape of the data required to register a fully anonymous user.
    Validation rules are enforced by Pydantic.
    """
    username: str = Field(
        ...,
        min_length=3,
        max_length=25,
        description="The unique username for the anonymous account."
    )
    password: str = Field(
        ...,
        min_length=8,
        description="The password for the anonymous account."
    )


# --- Controller ---

class AuthController(Controller):
    """
    Handles public-facing authentication actions.
    This controller is the entry point for creating new user identities
    that are not managed through a third-party OAuth provider.
    """
    path = "/auth"

    @post("/register-anonymous", summary="Register a Full Anonymous User", status_code=201)
    async def register_anonymous(
        self,
        auth_service: AuthService,
        data: AnonRegisterData,
    ) -> dict:
        """
        Handles registration for users providing only a username and password.

        This endpoint is public and delegates the complex registration logic
        (checking for username conflicts, creating the user in Supabase,
        and creating the local profile) to the AuthService.
        """
        await auth_service.register_anonymous_user(
            username=data.username, password=data.password
        )
        return {"message": "Anonymous user created successfully."}

    # --- Endpoint Removed ---
    # The /verify-orcid endpoint has been completely removed as per the decision
    # to scrap the ORCID integration.