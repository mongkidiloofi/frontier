# backend/services/auth_service.py

import os
from supabase.lib.client_options import ClientOptions
from supabase.client import create_client, Client

# --- START: CORRECTED CODE ---
# 1. We only import HTTPException, as it is the only one guaranteed by the documentation you provided.
from litestar.exceptions import HTTPException

# 2. We define our own custom ConflictException, as you suggested.
#    It inherits from HTTPException so Litestar will handle it correctly.
class ConflictException(HTTPException):
    """Custom exception for a 409 Conflict status."""
    status_code = 409

    def __init__(self, detail: str = "Conflict", **kwargs):
        super().__init__(detail=detail, **kwargs)
# --- END: CORRECTED CODE ---


from backend.model.profile_repository import ProfileRepository
from backend.model.profile import AccountType

class AuthService:
    """
    A service layer for handling complex authentication-related business logic,
    especially logic that involves external services like Supabase Auth.
    """
    def __init__(self, profile_repo: ProfileRepository):
        self.profile_repo = profile_repo
        
        # --- Supabase Admin Client ---
        SUPABASE_URL = os.getenv("SUPABASE_URL")
        SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

        if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
            raise ValueError("Supabase URL and Service Key must be set.")

        self.supabase_admin: Client = create_client(
            SUPABASE_URL,
            SUPABASE_SERVICE_KEY,
            options=ClientOptions(postgrest_client_timeout=10)
        )

    async def register_anonymous_user(self, username: str, password: str) -> None:
        """
        Orchestrates the entire anonymous user registration process.
        """
        # 1. Check if username is already taken in our profiles table
        if await self.profile_repo.get_by_username(username):
            # This line now works because we defined ConflictException above.
            raise ConflictException(f"Username '{username}' is already taken.")

        # 2. Create the "ghost" email for Supabase
        ghost_email = f"{username}@yourapp.anon"

        try:
            # 3. Use the admin client to create the user in Supabase Auth
            new_auth_user = self.supabase_admin.auth.admin.create_user({
                "email": ghost_email,
                "password": password,
                "email_confirm": True, # Auto-confirm as we can't send an email
            })
        except Exception as e:
            # Catch potential API errors from Supabase and wrap them
            raise HTTPException(f"Failed to create user in authentication service: {e}", status_code=500)

        # 4. Create the corresponding profile in our database
        await self.profile_repo.create({
            "id": new_auth_user.user.id,
            "account_type": AccountType.ANONYMOUS,
            "username": username
        })