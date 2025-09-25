"""
This module contains the ProfileRepository class, which is responsible for all
database operations related to the Profile model. It abstracts the data layer
from the business logic and uses an asynchronous session for all interactions.
"""

from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .profile import Profile


class ProfileRepository:
    """Handles asynchronous database operations for the Profile model."""

    def __init__(self, session: AsyncSession):
        """
        Initializes the repository with an active database session.

        Args:
            session: An SQLAlchemy AsyncSession provided by the dependency injector.
        """
        self.session = session

    async def get_by_id(self, profile_id: UUID) -> Optional[Profile]:
        """
        Fetches a single profile by its primary key (UUID).

        Args:
            profile_id: The UUID of the profile to retrieve.

        Returns:
            A Profile object if found, otherwise None.
        """
        return await self.session.get(Profile, profile_id)

    async def get_by_username(self, username: str) -> Optional[Profile]:
        """
        Fetches a single profile by its unique username. This is crucial for
        validating usernames during registration to prevent duplicates.

        Args:
            username: The username to search for.

        Returns:
            A Profile object if a user with that username exists, otherwise None.
        """
        statement = select(Profile).where(Profile.username == username)
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def create(self, data: Dict[str, Any]) -> Profile:
        """
        Creates a new profile in the database.

        Args:
            data: A dictionary of data for the new profile. The keys must
                  match the attribute names of the Profile model.

        Returns:
            The newly created and persisted Profile object.
        """
        profile = Profile(**data)
        self.session.add(profile)
        await self.session.flush()  # Send the INSERT to the DB
        await self.session.refresh(profile)  # Update the Python object with DB state
        return profile

    async def update(self, profile: Profile, data: Dict[str, Any]) -> Profile:
        """
        Updates an existing profile's attributes.

        Args:
            profile: The Profile ORM instance to update.
            data: A dictionary containing the fields to update.

        Returns:
            The updated Profile object.
        """
        for key, value in data.items():
            setattr(profile, key, value)

        self.session.add(profile)  # Mark the object as "dirty" for the session
        await self.session.flush()
        await self.session.refresh(profile)
        return profile

    async def delete(self, profile: Profile) -> None:
        """
        Deletes a profile from the database.

        Args:
            profile: The Profile ORM instance to delete.
        """
        await self.session.delete(profile)
        await self.session.flush()

    # --- Method removed ---
    # The get_by_orcid_id method has been deleted as it is no longer relevant.