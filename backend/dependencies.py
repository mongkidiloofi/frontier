"""
This module defines the dependency providers for the Litestar application.

Dependencies are functions that are injected into route handlers, allowing for
clean separation of concerns and making the application easier to test.
"""
from typing import AsyncGenerator
from litestar import Request
from sqlalchemy.ext.asyncio import AsyncSession

# --- Core Dependencies ---
from backend.model.database import SessionMaker

# --- Repository Imports ---
from backend.model.paper_repository import PaperRepository
from backend.model.ranking_repository import RankingRepository
from backend.model.bookmark_repository import BookmarkRepository
from backend.model.comment_repository import CommentRepository
from backend.model.profile_repository import ProfileRepository
# --- ADDED ---
from backend.model.reading_list_repository import ReadingListRepository

# --- Service Imports ---
from backend.services.auth_service import AuthService
# --- ADDED ---
from backend.services.list_service import ReadingListService


# 1. Database Session (Unit of Work)
async def provide_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency to provide a database session with a managed transaction.
    This implements the Unit of Work pattern for each API request.
    The key 'session' will be used to inject this into other dependencies.
    """
    # Using the request state to ensure a single session is used per request.
    if "db_session" in request.state:
        yield request.state.db_session
    else:
        async with SessionMaker() as session:
            try:
                request.state.db_session = session
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise


# 2. Repository Providers
# These functions depend on the 'session' provided by provide_db_session.

async def provide_paper_repository(session: AsyncSession) -> PaperRepository:
    """Provides a PaperRepository instance."""
    return PaperRepository(session=session)


async def provide_ranking_repository(session: AsyncSession) -> RankingRepository:
    """Provides a RankingRepository instance."""
    return RankingRepository(session=session)


async def provide_bookmark_repository(session: AsyncSession) -> BookmarkRepository:
    """Provides a BookmarkRepository instance."""
    return BookmarkRepository(session=session)


async def provide_comment_repository(session: AsyncSession) -> CommentRepository:
    """Provides a CommentRepository instance."""
    return CommentRepository(session=session)


async def provide_profile_repository(session: AsyncSession) -> ProfileRepository:
    """Provides a ProfileRepository instance."""
    return ProfileRepository(session=session)


# --- ADDED ---
async def provide_reading_list_repository(session: AsyncSession) -> ReadingListRepository:
    """Provides a ReadingListRepository instance."""
    return ReadingListRepository(session=session)


# 3. Service Providers
# These functions depend on repositories or other services.

async def provide_auth_service(profile_repo: ProfileRepository) -> AuthService:
    """
    Provides an AuthService instance.
    This service depends on the ProfileRepository to perform its operations.
    """
    return AuthService(profile_repo=profile_repo)


# --- ADDED ---
async def provide_reading_list_service(repository: ReadingListRepository) -> ReadingListService:
    """
    Provides a ReadingListService instance.
    This service depends on the ReadingListRepository.
    """
    return ReadingListService(repository=repository)