"""
Repository for handling data access logic for Paper models.

This class encapsulates all database operations related to papers, including
fetching, updating tags, and handling votes. It is designed to be injected
into controllers with a request-scoped database session.
"""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, text, exists
from typing import List, Tuple

from .paper import Paper
from .bookmark import UserPaperBookmark # --- ADDED ---: Import the bookmark model for joins/subqueries

class PaperRepository:
    # --- ADDED ---: Make the class DI-friendly by accepting the session on initialization.
    def __init__(self, session: AsyncSession):
        """Initializes the repository with a database session."""
        self.session = session

    # --- MODIFIED ---: Updated to accept user_id and return bookmark status.
    async def get_paper_by_id(self, paper_id: int, user_id: str | None = None) -> Tuple[Paper, bool] | None:
        """
        Retrieves a single paper by its primary key, along with its bookmark status
        for the given user.
        
        Returns:
            A tuple of (Paper, is_bookmarked) if found, otherwise None.
        """
        if user_id:
            # Create a subquery to check if a bookmark exists for this user and paper.
            # This is highly efficient in PostgreSQL.
            is_bookmarked_subquery = exists().where(
                UserPaperBookmark.paper_id == Paper.id,
                UserPaperBookmark.user_id == user_id
            ).label("is_bookmarked")

            stmt = select(Paper, is_bookmarked_subquery).where(Paper.id == paper_id)
            result = await self.session.execute(stmt)
            return result.one_or_none()
        else:
            # For anonymous users, the paper is never bookmarked.
            paper = await self.session.get(Paper, paper_id)
            return (paper, False) if paper else None


    async def add_user_tag(self, paper_id: int, tag: str) -> str:
        """
        Atomically attempts to add a tag to a paper's user_tags list.
        Returns 'SUCCESS', 'FULL', 'EXISTS', or 'NOT_FOUND'.
        """
        stmt = text("""
            UPDATE papers
            SET user_tags = user_tags || :tag::jsonb
            WHERE id = :paper_id
              AND jsonb_array_length(user_tags) < 3
              AND NOT (user_tags @> :tag::jsonb)
            RETURNING id;
        """).bindparams(paper_id=paper_id, tag=f'"{tag}"')

        result = await self.session.execute(stmt)
        if result.scalar_one_or_none():
            return 'SUCCESS'

        # If the update failed, we check the state to determine why.
        paper_tuple = await self.get_paper_by_id(paper_id)
        if not paper_tuple:
            return 'NOT_FOUND'
        
        paper = paper_tuple[0]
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
        stmt = (
            update(Paper)
            .where(Paper.id == paper_id, Paper.user_tags.contains(f'"{tag}"'))
            .values(user_tags=Paper.user_tags - text(":tag::jsonb"))
            .returning(Paper.id)
        ).bindparams(tag=f'"{tag}"')
        
        result = await self.session.execute(stmt)
        
        if result.scalar_one_or_none():
            return 'SUCCESS'
        
        paper_tuple = await self.get_paper_by_id(paper_id)
        if not paper_tuple:
            return 'NOT_FOUND'
        else:
            return 'TAG_NOT_FOUND'

    async def vote_on_paper(self, paper_id: int, direction: str) -> bool:
        """Atomically increments the upvote or downvote count for a paper."""
        if direction not in ['up', 'down']:
            raise ValueError("Direction must be 'up' or 'down'")
            
        column_to_increment = Paper.upvotes if direction == 'up' else Paper.downvotes
        
        stmt = (
            update(Paper)
            .where(Paper.id == paper_id)
            .values({column_to_increment: column_to_increment + 1})
        )
        result = await self.session.execute(stmt)
        return result.rowcount > 0

    # --- NOTE ---: The list methods below are also updated. If your `ranking_repository`
    # performs the final queries, these changes should be applied there instead.
    # This implementation serves as a complete example.
    
    # --- MODIFIED ---: Updated to accept user_id and return bookmark status.
    async def get_recent_openreview_papers(
        self, session: AsyncSession, user_id: str | None = None, limit: int = 50, offset: int = 0, 
        tags: List[str] | None = None, venue: str | None = None, year: int | None = None, category: str | None = None
    ) -> List[Tuple[Paper, bool]]:
        
        is_bookmarked_subquery = exists().where(
            UserPaperBookmark.paper_id == Paper.id,
            UserPaperBookmark.user_id == user_id
        ).label("is_bookmarked") if user_id else func.false().label("is_bookmarked")
        
        query = select(Paper, is_bookmarked_subquery).where(Paper.source == 'openreview')
        if tags: query = query.where(Paper.keywords.contains(tags))
        if venue: query = query.where(Paper.venue_or_category.ilike(f"%{venue}%"))
        if year: query = query.where(func.extract('year', Paper.year_or_date) == year)
        if category: query = query.where(Paper.category == category)
        query = query.order_by(Paper.year_or_date.desc(), Paper.id.desc()).offset(offset).limit(limit)
        
        result = await self.session.execute(query)
        return result.all()

    # --- MODIFIED ---: Updated to accept user_id and return bookmark status.
    async def get_arxiv_papers(
        self, session: AsyncSession, user_id: str | None = None, limit: int = 50, offset: int = 0, 
        tags: List[str] | None = None
    ) -> List[Tuple[Paper, bool]]:

        is_bookmarked_subquery = exists().where(
            UserPaperBookmark.paper_id == Paper.id,
            UserPaperBookmark.user_id == user_id
        ).label("is_bookmarked") if user_id else func.false().label("is_bookmarked")
        
        query = select(Paper, is_bookmarked_subquery).where(Paper.source == 'arxiv')
        if tags: query = query.where(Paper.keywords.contains(tags))
        query = query.order_by(Paper.year_or_date.desc()).offset(offset).limit(limit)

        result = await self.session.execute(query)
        return result.all()

# --- REMOVED ---: The singleton instance is no longer needed.
# paper_repository = PaperRepository()