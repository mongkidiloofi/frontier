# File: backend/model/paper_repository.py

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, text
from typing import List

from .paper import Paper

class PaperRepository:
    async def get_paper_by_id(self, session: AsyncSession, paper_id: int) -> Paper | None:
        """Retrieves a single paper by its primary key."""
        # Using session.get is a more direct way to fetch by PK
        return await session.get(Paper, paper_id)

    async def add_user_tag(self, session: AsyncSession, paper_id: int, tag: str) -> str:
        """
        Atomically attempts to add a tag to a paper's user_tags list.
        The transaction is managed by the session dependency, not committed here.
        Returns 'SUCCESS', 'FULL', 'EXISTS', or 'NOT_FOUND'.
        """
        # This raw SQL statement attempts the update under specific conditions.
        stmt = text("""
            UPDATE papers
            SET user_tags = user_tags || :tag::jsonb
            WHERE id = :paper_id
              AND jsonb_array_length(user_tags) < 3
              AND NOT (user_tags @> :tag::jsonb)
            RETURNING id;
        """).bindparams(paper_id=paper_id, tag=f'"{tag}"')

        result = await session.execute(stmt)
        updated_id = result.scalar_one_or_none()

        # --- MODIFICATION: Removed session.commit() ---
        if updated_id:
            return 'SUCCESS'

        # If the update failed, we check the state to determine why.
        paper = await self.get_paper_by_id(session, paper_id)
        if not paper:
            return 'NOT_FOUND'
        # Ensure user_tags is not None before checking
        current_tags = paper.user_tags or []
        if tag in current_tags:
            return 'EXISTS'
        if len(current_tags) >= 3:
            return 'FULL'
        
        return 'UNKNOWN_FAILURE'

    async def remove_user_tag(self, session: AsyncSession, paper_id: int, tag: str) -> str:
        """
        Atomically removes a tag from a paper's user_tags list.
        Returns 'SUCCESS', 'NOT_FOUND', or 'TAG_NOT_FOUND'.
        """
        # --- REFACTORED FOR SIMPLICITY ---
        # The '-' operator removes the specified element from the JSONB array.
        stmt = (
            update(Paper)
            .where(Paper.id == paper_id, Paper.user_tags.contains(f'"{tag}"'))
            .values(user_tags=Paper.user_tags - text(":tag::jsonb"))
            .returning(Paper.id)
        ).bindparams(tag=f'"{tag}"')
        
        result = await session.execute(stmt)
        
        # --- MODIFICATION: Removed session.commit() ---
        if result.scalar_one_or_none():
            return 'SUCCESS'
        
        paper = await self.get_paper_by_id(session, paper_id)
        if not paper:
            return 'NOT_FOUND'
        else:
            return 'TAG_NOT_FOUND'

    async def vote_on_paper(self, session: AsyncSession, paper_id: int, direction: str) -> bool:
        """Atomically increments the upvote or downvote count for a paper."""
        if direction not in ['up', 'down']:
            raise ValueError("Direction must be 'up' or 'down'")
            
        column_to_increment = Paper.upvotes if direction == 'up' else Paper.downvotes
        
        stmt = (
            update(Paper)
            .where(Paper.id == paper_id)
            .values({column_to_increment: column_to_increment + 1})
        )
        result = await session.execute(stmt)
        
        # --- MODIFICATION: Removed session.commit() ---
        # The rowcount tells us if a row was actually updated.
        return result.rowcount > 0

    # (Query methods below are read-only and need no changes)
    async def get_recent_openreview_papers(
        self, session: AsyncSession, limit: int = 50, offset: int = 0, tags: List[str] | None = None,
        venue: str | None = None, year: int | None = None, category: str | None = None
    ) -> List[Paper]:
        query = select(Paper).where(Paper.source == 'openreview')
        if tags: query = query.where(Paper.keywords.contains(tags))
        if venue: query = query.where(Paper.venue_or_category.ilike(f"%{venue}%")) # Use ilike for case-insensitivity
        if year: query = query.where(func.extract('year', Paper.year_or_date) == year)
        if category: query = query.where(Paper.category == category)
        query = query.order_by(Paper.year_or_date.desc(), Paper.id.desc()).offset(offset).limit(limit)
        result = await session.execute(query)
        return result.scalars().all()

    async def get_arxiv_papers(self, session: AsyncSession, limit: int = 50, offset: int = 0, tags: List[str] | None = None) -> List[Paper]:
        query = select(Paper).where(Paper.source == 'arxiv')
        if tags: query = query.where(Paper.keywords.contains(tags))
        query = query.order_by(Paper.year_or_date.desc()).offset(offset).limit(limit)
        result = await session.execute(query)
        return result.scalars().all()

paper_repository = PaperRepository()