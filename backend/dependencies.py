# In a new backend/dependencies.py file (or at the bottom of database.py)
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession
from .model.database import SessionMaker # Adjust import path as needed

async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependency to provide a database session."""
    async with SessionMaker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise