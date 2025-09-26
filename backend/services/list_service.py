"""
This service contains the business logic for managing reading lists and their entries.
It acts as an intermediary between the controllers and the ReadingListRepository,
enforcing rules such as permissions, list capacity, and vote handling.
"""

import uuid
from typing import Literal

from backend.model.reading_list_repository import ReadingListRepository

# --- Custom Exceptions for Business Logic ---

class ListServiceException(Exception):
    """Base exception for this service."""
    pass

class ListNotFoundException(ListServiceException):
    """Raised when a specific list cannot be found."""
    pass

class EntryNotFoundException(ListServiceException):
    """Raised when a specific list entry cannot be found."""
    pass

class PermissionDeniedException(ListServiceException):
    """Raised when a user attempts an action they are not authorized for."""
    pass

class ListFullException(ListServiceException):
    """Raised when attempting to add an entry to a full public list."""
    pass

# Define the valid vote directions as a Literal type for better type hinting
VoteDirection = Literal["endorse", "flag"]


class ReadingListService:
    """
    Orchestrates all operations related to reading lists.
    """

    # You can configure this value in your config.py and load it here
    MAX_PUBLIC_LIST_ENTRIES = 50

    def __init__(self, repository: ReadingListRepository):
        """
        Initializes the service with a data repository.

        Args:
            repository: An instance of ReadingListRepository.
        """
        self.repository = repository

    async def create_new_list(
        self, creator_id: uuid.UUID, title: str, description: str, is_public: bool
    ):
        """
        Creates a new reading list.

        Returns:
            The newly created ReadingList ORM object.
        """
        return await self.repository.create_list(
            creator_id=creator_id,
            title=title,
            description=description,
            is_public=is_public,
        )

    async def add_entry(
        self, list_id: int, user_id: uuid.UUID, paper_title: str, paper_link: str
    ):
        """
        Adds a new paper entry to a list, enforcing business rules.

        Raises:
            ListNotFoundException: If the list does not exist.
            PermissionDeniedException: If a user tries to add to a private list they don't own.
            ListFullException: If the public list has reached its capacity.
        """
        reading_list = await self.repository.get_list_by_id(list_id)
        if not reading_list:
            raise ListNotFoundException(f"Reading list with ID {list_id} not found.")

        # Rule: Anyone can add to a public list, but only owners can add to private lists.
        if not reading_list.is_public and reading_list.creator_id != user_id:
            raise PermissionDeniedException(
                "You do not have permission to add entries to this private list."
            )

        # Rule: Public lists have a maximum number of entries.
        if reading_list.is_public:
            # Note: A more performant way for very large lists would be a COUNT query.
            # For a max of 50, checking the length of the result is perfectly fine.
            entries = await self.repository.get_list_entries_with_scores(list_id)
            if len(entries) >= self.MAX_PUBLIC_LIST_ENTRIES:
                raise ListFullException(
                    f"Public list has reached its maximum capacity of {self.MAX_PUBLIC_LIST_ENTRIES} entries."
                )

        return await self.repository.add_entry_to_list(
            list_id=list_id,
            added_by_id=user_id,
            paper_title=paper_title,
            paper_link=paper_link,
        )

    async def handle_list_vote(
        self, user_id: uuid.UUID, list_id: int, direction: VoteDirection
    ):
        """
        Processes a user's vote on a reading list.

        Raises:
            ListNotFoundException: If the list does not exist.
        """
        reading_list = await self.repository.get_list_by_id(list_id)
        if not reading_list:
            raise ListNotFoundException(f"Reading list with ID {list_id} not found.")

        vote_value = 1 if direction == "endorse" else -1

        return await self.repository.cast_list_vote(
            user_id=user_id, list_id=list_id, vote_value=vote_value
        )

    async def handle_entry_vote(
        self, user_id: uuid.UUID, entry_id: int, direction: VoteDirection
    ):
        """
        Processes a user's vote on a list entry.

        Raises:
            EntryNotFoundException: If the entry does not exist.
        """
        entry = await self.repository.get_entry_by_id(entry_id)
        if not entry:
            raise EntryNotFoundException(f"List entry with ID {entry_id} not found.")

        vote_value = 1 if direction == "endorse" else -1

        return await self.repository.cast_entry_vote(
            user_id=user_id, entry_id=entry_id, vote_value=vote_value
        )