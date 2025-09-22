"""
Repository for handling data access logic for Comment models.
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from .comment import Comment

# --- MODIFIED: The class is now DI-friendly ---
class CommentRepository:
    # --- ADDED: An __init__ method to accept the session ---
    def __init__(self, session: AsyncSession):
        """Initializes the repository with a database session."""
        self.session = session

    # --- MODIFIED: Removed the 'session' parameter ---
    async def list_by_paper_id(self, paper_id: int) -> List[Comment]:
        """Lists all comments for a given paper, ordered by creation date."""
        stmt = (
            select(Comment)
            .where(Comment.paper_id == paper_id)
            .order_by(Comment.created_at.asc())
        )
        # Use self.session provided during initialization
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    # --- MODIFIED: Removed the 'session' parameter ---
    async def create(self, paper_id: int, body: str, author_id: str) -> Comment:
        """Creates a new comment and saves it to the database."""
        new_comment = Comment(
            paper_id=paper_id,
            body=body,
            author_id=author_id
        )
        # Use self.session provided during initialization
        self.session.add(new_comment)
        await self.session.commit()
        await self.session.refresh(new_comment) # Refresh to get DB-defaults like created_at
        return new_comment

# --- REMOVED: No longer need a singleton instance ---
# comment_repository = CommentRepository()