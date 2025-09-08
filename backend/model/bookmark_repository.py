"""
Repository for handling data access logic for UserPaperBookmark models.

This class encapsulates all database operations related to bookmarks, including
adding, removing, and listing. It is designed to be injected into controllers
with a request-scoped database session.
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select, delete

# --- FIX ---: Import the generic HTTPException for custom status codes.
from litestar.exceptions import NotFoundException, HTTPException

from .bookmark import UserPaperBookmark
from .paper import Paper

class BookmarkRepository:
    def __init__(self, session: AsyncSession):
        """Initializes the repository with a database session."""
        self.session = session

    async def add(self, user_id: str, paper_id: int) -> UserPaperBookmark:
        """
        Adds a bookmark for a user and paper.

        Raises:
            NotFoundException: If the paper_id does not exist.
            HTTPException (409): If the bookmark already exists.
        """
        bookmark = UserPaperBookmark(user_id=user_id, paper_id=paper_id)
        try:
            self.session.add(bookmark)
            await self.session.flush()
            return bookmark
        except IntegrityError as e:
            # An IntegrityError can be from a missing paper or a duplicate bookmark.
            # We check which one it is to provide a more specific error.
            await self.session.rollback()
            if not await self._get_paper(paper_id):
                 raise NotFoundException(f"Paper with id {paper_id} not found.")
            
            # If the paper exists, the error must be a duplicate bookmark.
            raise HTTPException(
                status_code=409, 
                detail="Bookmark already exists."
            ) from e

    async def remove(self, user_id: str, paper_id: int) -> None:
        """
        Removes a bookmark for a user and paper.
        
        Raises:
            NotFoundException: If the bookmark does not exist to be removed.
        """
        stmt = delete(UserPaperBookmark).where(
            UserPaperBookmark.user_id == user_id,
            UserPaperBookmark.paper_id == paper_id
        )
        result = await self.session.execute(stmt)
        if result.rowcount == 0:
            raise NotFoundException("Bookmark not found.")
        await self.session.flush()

    async def list_by_user(self, user_id: str) -> list[Paper]:
        """Lists all papers bookmarked by a specific user, ordered by most recent."""
        stmt = select(Paper).join(
            UserPaperBookmark, Paper.id == UserPaperBookmark.paper_id
        ).where(UserPaperBookmark.user_id == user_id).order_by(UserPaperBookmark.created_at.desc())
        
        result = await self.session.scalars(stmt)
        return list(result.all())
    
    async def _get_paper(self, paper_id: int) -> Paper | None:
        """Internal helper to check if a paper exists."""
        return await self.session.get(Paper, paper_id)