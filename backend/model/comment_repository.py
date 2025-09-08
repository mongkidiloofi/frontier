# File: backend/model/comment_repository.py

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from .comment import Comment

class CommentRepository:
    async def create_comment(self, session: AsyncSession, paper_id: int, body: str, author_id: str) -> Comment:
        """
        Creates a new comment object and adds it to the session.
        It does NOT commit the transaction; that is handled by the session dependency.
        """
        new_comment = Comment(paper_id=paper_id, body=body, author_id=author_id)
        session.add(new_comment)
        
        # --- MODIFICATION ---
        # REMOVED: await session.commit()
        # REMOVED: await session.refresh(new_comment)
        # ADDED:
        await session.flush()
        # 'flush' sends the INSERT to the DB and populates the 'id' and 'created_at'
        # fields on our new_comment object, but it does NOT end the transaction.
        
        return new_comment

    async def get_comments_for_paper(
        self,
        session: AsyncSession,
        paper_id: int,
        limit: int = 20,
        offset: int = 0
    ) -> List[Comment]:
        """
        Retrieves a paginated list of comments for a given paper,
        sorted chronologically (newest first).
        """
        stmt = (
            select(Comment)
            .where(Comment.paper_id == paper_id)
            .order_by(Comment.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await session.execute(stmt)
        return result.scalars().all()

comment_repository = CommentRepository()