"""
This module contains the ReadingListRepository class, which is responsible for
all database operations related to the ReadingList, ListEntry, and their
associated vote models. It abstracts the data layer from the business logic.
"""

import uuid
from typing import List, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .reading_list import EntryVote, ListEntry, ListVote, ReadingList


class ReadingListRepository:
    """
    Handles asynchronous database operations for ReadingList and related models.
    """

    def __init__(self, session: AsyncSession):
        """
        Initializes the repository with a database session.

        Args:
            session: An SQLAlchemy AsyncSession provided by a dependency injector.
        """
        self.session = session

    async def create_list(
        self, creator_id: uuid.UUID, title: str, description: str, is_public: bool
    ) -> ReadingList:
        """
        Creates a new reading list in the database.

        Args:
            creator_id: The UUID of the user creating the list.
            title: The title of the list.
            description: A short description for the list.
            is_public: A boolean indicating if the list is public.

        Returns:
            The newly created ReadingList object.
        """
        new_list = ReadingList(
            creator_id=creator_id,
            title=title,
            description=description,
            is_public=is_public,
        )
        self.session.add(new_list)
        await self.session.flush()
        return new_list

    async def add_entry_to_list(
        self, list_id: int, added_by_id: uuid.UUID, paper_title: str, paper_link: str
    ) -> ListEntry:
        """
        Adds a new paper entry to an existing reading list.

        Args:
            list_id: The ID of the list to add the entry to.
            added_by_id: The UUID of the user adding the entry.
            paper_title: The title of the paper.
            paper_link: A URL link to the paper.

        Returns:
            The newly created ListEntry object.
        """
        new_entry = ListEntry(
            list_id=list_id,
            added_by_id=added_by_id,
            paper_title=paper_title,
            paper_link=paper_link,
        )
        self.session.add(new_entry)
        await self.session.flush()
        return new_entry

    async def get_list_by_id(self, list_id: int) -> ReadingList | None:
        """Retrieves a single reading list by its ID."""
        return await self.session.get(ReadingList, list_id)

    async def get_entry_by_id(self, entry_id: int) -> ListEntry | None:
        """Retrieves a single list entry by its ID."""
        return await self.session.get(ListEntry, entry_id)

    async def get_public_lists_with_scores(
        self, limit: int = 50, offset: int = 0
    ) -> List[Tuple[ReadingList, int]]:
        """
        Fetches public reading lists, sorted by their vote score.
        Implements the "abyss" logic by filtering out lists with a negative score.

        Returns:
            A list of tuples, where each tuple contains a ReadingList object
            and its calculated score.
        """
        # Subquery to calculate the score for each list
        score_subquery = (
            select(func.coalesce(func.sum(ListVote.vote_value), 0))
            .where(ListVote.list_id == ReadingList.id)
            .scalar_subquery()
            .label("score")
        )

        stmt = (
            select(ReadingList, score_subquery)
            .where(ReadingList.is_public == True)
            .group_by(ReadingList.id)
            .having(score_subquery >= 0)  # The "abyss" filter
            .order_by(score_subquery.desc(), ReadingList.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.all()

    async def get_list_entries_with_scores(
        self, list_id: int
    ) -> List[Tuple[ListEntry, int]]:
        """
        Fetches all entries for a given list, sorted by their vote score.
        Implements the "abyss" logic for entries.

        Returns:
            A list of tuples, where each tuple contains a ListEntry object
            and its calculated score.
        """
        score_subquery = (
            select(func.coalesce(func.sum(EntryVote.vote_value), 0))
            .where(EntryVote.entry_id == ListEntry.id)
            .scalar_subquery()
            .label("score")
        )

        stmt = (
            select(ListEntry, score_subquery)
            .where(ListEntry.list_id == list_id)
            .group_by(ListEntry.id)
            .having(score_subquery >= 0)  # The "abyss" filter for entries
            .order_by(score_subquery.desc(), ListEntry.created_at.asc())
        )
        result = await self.session.execute(stmt)
        return result.all()

    async def cast_vote(
        self, user_id: uuid.UUID, target_id: int, vote_value: int, vote_model, target_id_col
    ) -> ListVote | EntryVote:
        """
        A generic method to cast or update a user's vote.
        This handles creating, updating, or retracting a vote.

        Returns:
            The vote object. If the vote was retracted, its vote_value will be 0.
        """
        stmt = select(vote_model).where(
            vote_model.user_id == user_id, target_id_col == target_id
        )
        result = await self.session.execute(stmt)
        existing_vote = result.scalar_one_or_none()

        if existing_vote:
            # If the new vote is the same, retract it by deleting.
            if existing_vote.vote_value == vote_value:
                await self.session.delete(existing_vote)
                await self.session.flush()
                # Signal retraction by returning a transient object with a value of 0.
                existing_vote.vote_value = 0
                return existing_vote
            # If the vote is different, update it.
            else:
                existing_vote.vote_value = vote_value
                self.session.add(existing_vote)
                await self.session.flush()
                return existing_vote
        # If no vote exists, create a new one.
        else:
            new_vote_data = {
                "user_id": user_id,
                target_id_col.name: target_id,
                "vote_value": vote_value,
            }
            new_vote = vote_model(**new_vote_data)
            self.session.add(new_vote)
            await self.session.flush()
            return new_vote
            
    async def cast_list_vote(
        self, user_id: uuid.UUID, list_id: int, vote_value: int
    ) -> ListVote:
        """Casts or updates a user's vote on a reading list."""
        return await self.cast_vote(user_id, list_id, vote_value, ListVote, ListVote.list_id)

    async def cast_entry_vote(
        self, user_id: uuid.UUID, entry_id: int, vote_value: int
    ) -> EntryVote:
        """Casts or updates a user's vote on a list entry."""
        return await self.cast_vote(user_id, entry_id, vote_value, EntryVote, EntryVote.entry_id)