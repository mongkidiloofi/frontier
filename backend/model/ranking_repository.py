# File: backend/model/ranking_repository.py

from sqlalchemy import select, func, or_ # <-- Import 'or_'
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from typing import List
from dataclasses import dataclass
from datetime import date

from .paper import Paper

@dataclass
class RankedPaper:
    """Represents a paper with its pre-calculated ranking scores."""
    paper: Paper
    final_score: float | None
    recency_component: float | None
    reputation_component: float | None
    popularity_component: float | None

    # --- SUGGESTION: Add a factory method for cleaner instantiation ---
    @classmethod
    def from_orm(cls, paper: Paper) -> "RankedPaper":
        """Creates a RankedPaper DTO from a Paper ORM instance."""
        return cls(
            paper=paper,
            final_score=paper.final_score,
            recency_component=paper.recency_component,
            reputation_component=paper.reputation_component,
            popularity_component=paper.popularity_component
        )

class RankingRepository:
    async def _fetch_and_package_results(
        self, session: AsyncSession, query: select
    ) -> List[RankedPaper]:
        """Executes a query and packages the results into RankedPaper objects."""
        result = await session.execute(query)
        papers = result.scalars().unique().all()
        
        # --- SUGGESTION: Use the new factory method for a cleaner mapping ---
        return [RankedPaper.from_orm(p) for p in papers]

    async def get_ranked_arxiv_papers(
        self, session: AsyncSession, limit: int = 50, offset: int = 0, tags: List[str] | None = None
    ) -> List[RankedPaper]:
        """Gets ranked ArXiv papers, sorted by score."""
        query = (
            select(Paper)
            .options(selectinload(Paper.authors)) # Crucial for performance
            .where(Paper.source == 'arxiv')
            .order_by(Paper.final_score.desc().nulls_last(), Paper.id.desc())
            .offset(offset)
            .limit(limit)
        )
        if tags:
            # --- MODIFICATION: Consistent tag searching ---
            # Search both keywords AND user_tags for a consistent experience.
            query = query.where(
                or_(Paper.keywords.has_any(tags), Paper.user_tags.contains(tags))
            )
        
        return await self._fetch_and_package_results(session, query)

    async def get_ranked_openreview_papers(
        self,
        session: AsyncSession, limit: int = 50, offset: int = 0,
        tags: List[str] | None = None, venue: str | None = None,
        year: int | None = None, category: str | None = None,
    ) -> List[RankedPaper]:
        """Gets ranked OpenReview papers with optimized filters."""
        query = (
            select(Paper)
            .options(selectinload(Paper.authors)) # Crucial for performance
            .where(Paper.source == 'openreview')
            .order_by(Paper.final_score.desc().nulls_last(), Paper.id.desc())
            .offset(offset)
            .limit(limit)
        )
        
        if tags:
            # --- MODIFICATION: Consistent tag searching ---
            query = query.where(
                or_(Paper.keywords.has_any(tags), Paper.user_tags.contains(tags))
            )
        if venue:
            query = query.where(Paper.venue_tsv.match(venue, postgresql_regconfig='english'))
        if year:
            start_date = date(year, 1, 1)
            end_date = date(year + 1, 1, 1)
            query = query.where(Paper.year_or_date >= start_date, Paper.year_or_date < end_date)
        if category:
            query = query.where(Paper.category == category)
        
        return await self._fetch_and_package_results(session, query)

ranking_repository = RankingRepository()