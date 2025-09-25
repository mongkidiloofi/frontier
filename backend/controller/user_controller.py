"""
This module defines the controller for managing user profiles. It handles
operations for authenticated users, such as creating their initial profile,
retrieving their own data, and updating their information.
"""

from typing import Optional
from uuid import UUID

from litestar import Controller, get, patch, post
from litestar.di import Provide
from litestar.dto import DTOConfig
from litestar.contrib.sqlalchemy.dto import SQLAlchemyDTO
from litestar.exceptions import HTTPException
from pydantic import BaseModel, Field

from backend.auth import TokenUser, get_current_profile, get_token_user
from backend.model.profile import AccountType, Profile
from backend.model.profile_repository import ProfileRepository

# --- Custom Exceptions ---

class ConflictException(HTTPException):
    status_code = 409
    def __init__(self, detail: str = "Conflict", **kwargs):
        super().__init__(detail=detail, **kwargs)


# --- Data Transfer Objects (DTOs) ---

class CreateProfileData(BaseModel):
    account_type: AccountType
    username: Optional[str] = Field(None, min_length=3, max_length=25)
    full_name: Optional[str] = Field(None, min_length=1)

class UpdateProfileData(BaseModel):
    full_name: str = Field(..., min_length=1)

class ProfileDTO(SQLAlchemyDTO[Profile]):
    config = DTOConfig()


# --- Controller ---

class UserController(Controller):
    path = "/profiles"
    return_dto = ProfileDTO

    @post(
        "/",
        summary="Create New User Profile",
        status_code=201,
        # --- THIS IS THE FIX ---
        # The redundant 'dependencies' dictionary has been removed from this decorator.
        # 'token_user' is now injected from the global provider in main.py.
    )
    async def create_profile(
        self,
        profile_repo: ProfileRepository,
        token_user: TokenUser,  # <-- This is how the handler requests the dependency
        data: CreateProfileData,
    ) -> Profile:
        if await profile_repo.get_by_id(token_user.id):
            raise ConflictException("A profile for this user already exists.")

        if data.username:
            if await profile_repo.get_by_username(data.username):
                raise ConflictException(f"Username '{data.username}' is already taken.")

        new_profile = await profile_repo.create({
            "id": token_user.id,
            "account_type": data.account_type,
            "full_name": data.full_name,
            "username": data.username,
        })
        return new_profile

    @get(
        "/me",
        summary="Get Current User Profile",
        dependencies={"profile": Provide(get_current_profile)},
    )
    async def get_own_profile(self, profile: Profile) -> Profile:
        return profile

    @patch(
        "/me",
        summary="Update Current User Profile",
        dependencies={"profile": Provide(get_current_profile)},
    )
    async def update_own_profile(
        self,
        profile: Profile,
        profile_repo: ProfileRepository,
        data: UpdateProfileData,
    ) -> Profile:
        update_data = {"full_name": data.full_name}
        updated_profile = await profile_repo.update(profile, data)
        return updated_profile