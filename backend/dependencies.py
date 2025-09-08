"""
This module defines the dependency providers for the Litestar application.

Dependencies are functions that are injected into route handlers, allowing for
clean separation of concerns and making the application easier to test.
"""
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession

# --- Core Dependencies ---
from backend.model.database import SessionMaker

# --- Repository Imports ---
from backend.model.paper_repository import PaperRepository
from backend.model.ranking_repository import RankingRepository
from backend.model.bookmark_repository import BookmarkRepository
from backend.model.comment_repository import CommentRepository


# 1. Database Session (Unit of Work)
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency to provide a database session with a managed transaction.
    This implements the Unit of Work pattern for each API request.
    """
    async with SessionMaker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# 2. Repository Providers
# --- THIS IS THE FIX ---
# All instances of the parameter 'db_session' have been changed to 'session'
# to match the key provided in main.py.

async def provide_paper_repository(session: AsyncSession) -> PaperRepository:
    """Provides a PaperRepository instance."""
    return PaperRepository(session=session)


async def provide_ranking_repository(session: AsyncSession) -> RankingRepository:
    """Provides a RankingRepository instance."""
    return RankingRepository(session=session)


async def provide_bookmark_repository(session: AsyncSession) -> BookmarkRepository:
    """Provides a BookmarkRepository instance for the new bookmark feature."""
    return BookmarkRepository(session=session)


async def provide_comment_repository(session: AsyncSession) -> CommentRepository:
    """Provides a CommentRepository instance."""
    return CommentRepository(session=session)