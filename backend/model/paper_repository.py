import uuid
from typing import List, Tuple

from sqlalchemy import exists, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from .bookmark import UserPaperBookmark
from .paper import Paper, PaperVote  # --- MODIFIED: Import PaperVote


class PaperRepository:
    def __init__(self, session: AsyncSession):
        """Initializes the repository with a database session."""
        self.session = session

    async def get_paper_by_id(
        self, paper_id: int, user_id: uuid.UUID | None = None
    ) -> Tuple[Paper, bool, int] | None:
        """
        Retrieves a single paper, its bookmark status, and the user's vote status.

        Returns:
            A tuple of (Paper, is_bookmarked, user_vote) if found, otherwise None.
            user_vote is 1 for upvote, -1 for downvote, 0 for no vote.
        """
        if user_id:
            is_bookmarked_subquery = exists().where(
                UserPaperBookmark.paper_id == paper_id,
                UserPaperBookmark.user_id == user_id
            ).label("is_bookmarked")

            user_vote_subquery = select(PaperVote.vote_value).where(
                PaperVote.paper_id == paper_id,
                PaperVote.user_id == user_id
            ).scalar_subquery()

            # Coalesce ensures we get 0 if the user hasn't voted, not None
            stmt = select(
                Paper,
                is_bookmarked_subquery,
                func.coalesce(user_vote_subquery, 0).label("user_vote")
            ).where(Paper.id == paper_id)

            result = await self.session.execute(stmt)
            return result.one_or_none()
        else:
            # For anonymous users, never bookmarked and no vote.
            paper = await self.session.get(Paper, paper_id)
            return (paper, False, 0) if paper else None

    async def vote_on_paper(
        self, user_id: uuid.UUID, paper_id: int, direction: str
    ) -> PaperVote:
        """
        Casts, updates, or retracts a user's vote on a paper.

        Returns:
            The vote object. If retracted, its vote_value will be 0.
        """
        if direction not in ['up', 'down']:
            raise ValueError("Direction must be 'up' or 'down'")

        vote_value = 1 if direction == 'up' else -1

        stmt = select(PaperVote).where(
            PaperVote.user_id == user_id, PaperVote.paper_id == paper_id
        )
        result = await self.session.execute(stmt)
        existing_vote = result.scalar_one_or_none()

        if existing_vote:
            if existing_vote.vote_value == vote_value: # Voting again in same direction
                await self.session.delete(existing_vote)
                await self.session.flush()
                existing_vote.vote_value = 0 # Signal retraction
                return existing_vote
            else: # Changing vote
                existing_vote.vote_value = vote_value
                self.session.add(existing_vote)
                await self.session.flush()
                return existing_vote
        else: # Casting new vote
            new_vote = PaperVote(user_id=user_id, paper_id=paper_id, vote_value=vote_value)
            self.session.add(new_vote)
            await self.session.flush()
            return new_vote

    async def add_user_tag(self, paper_id: int, tag: str) -> str:
        """Atomically attempts to add a tag to a paper's user_tags list."""
        # ... (rest of the method is the same, but the internal call to get_paper_by_id changes)
        stmt = text("""...""").bindparams(paper_id=paper_id, tag=f'"{tag}"')
        result = await self.session.execute(stmt)
        if result.scalar_one_or_none():
            return 'SUCCESS'

        paper_tuple = await self.get_paper_by_id(paper_id)
        if not paper_tuple:
            return 'NOT_FOUND'

        # --- MODIFIED: Unpack the new 3-element tuple ---
        paper, _, _ = paper_tuple
        current_tags = paper.user_tags or []
        if tag in current_tags:
            return 'EXISTS'
        if len(current_tags) >= 3:
            return 'FULL'

        return 'UNKNOWN_FAILURE'

    async def remove_user_tag(self, paper_id: int, tag: str) -> str:
            """
            Atomically removes a tag from a paper's user_tags list.
            Returns 'SUCCESS', 'NOT_FOUND', or 'TAG_NOT_FOUND'.
            """
            # The `user_tags - text(...)` syntax is the SQLAlchemy ORM way of telling
            # PostgreSQL to remove an element from a JSONB array. The `returning()`
            # clause makes the update statement return the ID if it succeeds.
            stmt = (
                update(Paper)
                .where(Paper.id == paper_id, Paper.user_tags.contains(f'"{tag}"'))
                .values(user_tags=Paper.user_tags - text(":tag::jsonb"))
                .returning(Paper.id)
            ).bindparams(tag=f'"{tag}"')
            
            result = await self.session.execute(stmt)
            
            # If the update was successful, the result will contain the paper's ID.
            if result.scalar_one_or_none():
                return 'SUCCESS'
            
            # If the update failed, we check the state to determine why.
            paper_tuple = await self.get_paper_by_id(paper_id)
            if not paper_tuple:
                # The paper itself does not exist.
                return 'NOT_FOUND'
            else:
                # The paper exists, which means the tag was not found in its list.
                return 'TAG_NOT_FOUND'

    async def get_recent_openreview_papers(
        self, session: AsyncSession, user_id: uuid.UUID | None = None, limit: int = 50, offset: int = 0,
        tags: List[str] | None = None, venue: str | None = None, year: int | None = None, category: str | None = None
    ) -> List[Tuple[Paper, bool, int]]:
        """Fetches papers, their bookmark status, and the user's vote status."""
        if user_id:
            is_bookmarked_subquery = exists().where(
                UserPaperBookmark.paper_id == Paper.id,
                UserPaperBookmark.user_id == user_id
            ).label("is_bookmarked")
            user_vote_subquery = select(PaperVote.vote_value).where(
                PaperVote.paper_id == Paper.id,
                PaperVote.user_id == user_id
            ).scalar_subquery()
            final_user_vote_query = func.coalesce(user_vote_subquery, 0).label("user_vote")
        else:
            is_bookmarked_subquery = func.false().label("is_bookmarked")
            final_user_vote_query = func.lit(0).label("user_vote")

        query = select(Paper, is_bookmarked_subquery, final_user_vote_query).where(Paper.source == 'openreview')
        if tags: query = query.where(Paper.keywords.contains(tags))
        if venue: query = query.where(Paper.venue_or_category.ilike(f"%{venue}%"))
        if year: query = query.where(func.extract('year', Paper.year_or_date) == year)
        if category: query = query.where(Paper.category == category)
        query = query.order_by(Paper.year_or_date.desc(), Paper.id.desc()).offset(offset).limit(limit)

        result = await self.session.execute(query)
        return result.all()

    async def get_arxiv_papers(
        self, session: AsyncSession, user_id: uuid.UUID | None = None, limit: int = 50, offset: int = 0,
        tags: List[str] | None = None
    ) -> List[Tuple[Paper, bool, int]]:
        """Fetches arxiv papers, their bookmark status, and the user's vote status."""
        if user_id:
            is_bookmarked_subquery = exists().where(
                UserPaperBookmark.paper_id == Paper.id,
                UserPaperBookmark.user_id == user_id
            ).label("is_bookmarked")
            user_vote_subquery = select(PaperVote.vote_value).where(
                PaperVote.paper_id == Paper.id,
                PaperVote.user_id == user_id
            ).scalar_subquery()
            final_user_vote_query = func.coalesce(user_vote_subquery, 0).label("user_vote")
        else:
            is_bookmarked_subquery = func.false().label("is_bookmarked")
            final_user_vote_query = func.lit(0).label("user_vote")

        query = select(Paper, is_bookmarked_subquery, final_user_vote_query).where(Paper.source == 'arxiv')
        if tags: query = query.where(Paper.keywords.contains(tags))
        query = query.order_by(Paper.year_or_date.desc()).offset(offset).limit(limit)

        result = await self.session.execute(query)
        return result.all()