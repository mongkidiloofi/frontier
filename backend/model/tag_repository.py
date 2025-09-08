# File: backend/model/tag_repository.py

import asyncio
import time
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

# Caching Configuration
CACHE_TTL_SECONDS = 600  # Cache for 10 minutes

# --- REFACTOR: Rename class from TagService to TagRepository ---
class TagRepository:
    def __init__(self):
        self._cache: List[str] = []
        self._cache_expiry: float = 0
        self._lock = asyncio.Lock() # Prevents race conditions during cache refresh

    # --- REFACTOR: Rename method for clarity, get_all is more repository-like ---
    async def get_all(self, session: AsyncSession) -> List[str]:
        """
        Returns a cached list of all unique, sorted tags from papers.
        If the cache is stale, it triggers a database refresh.
        """
        async with self._lock:
            if time.time() > self._cache_expiry:
                await self._refresh_cache(session=session)
            return self._cache

    async def _refresh_cache(self, session: AsyncSession):
        """
        Performs an efficient database query to get all unique tags,
        then updates the in-memory cache.
        """
        print("Refreshing tag cache from database...")
        
        # This query is perfect and stays the same.
        query = text("""
            SELECT DISTINCT tag
            FROM (
                SELECT jsonb_array_elements_text(keywords) AS tag FROM papers WHERE jsonb_typeof(keywords) = 'array'
                UNION ALL
                SELECT jsonb_array_elements_text(user_tags) AS tag FROM papers WHERE jsonb_typeof(user_tags) = 'array'
            ) AS all_tags
            WHERE tag IS NOT NULL AND tag != ''
            ORDER BY tag;
        """)

        result = await session.execute(query)
        all_tags = [row[0] for row in result.all()]

        self._cache = all_tags
        self._cache_expiry = time.time() + CACHE_TTL_SECONDS
        print(f"Cache refreshed. Found {len(self._cache)} unique tags. Next refresh in {CACHE_TTL_SECONDS / 60} minutes.")

# --- REFACTOR: Rename the singleton instance ---
tag_repository = TagRepository()