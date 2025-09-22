"""
Repository for handling fetching of ranked and sorted papers.
"""
from sqlalchemy import select, func, or_, false
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from typing import List, Tuple
from dataclasses import dataclass
from datetime import date

from .paper import Paper
from .bookmark import UserPaperBookmark

@dataclass
class RankedPaper:
    """Represents a paper with its pre-calculated ranking scores."""
    paper: Paper
    final_score: float | None
    recency_component: float | None
    reputation_component: float | None
    popularity_component: float | None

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
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _fetch_and_package_results(
        self, query: select
    ) -> List[Tuple[RankedPaper, bool]]:
        """
        Executes a query that selects (Paper, is_bookmarked) and packages the results.
        """
        result = await self.session.execute(query)
        
        packaged_results = []
        # .unique() is good practice to prevent duplicates from joins
        for paper, is_bookmarked in result.unique().all():
            ranked_paper = RankedPaper.from_orm(paper)
            packaged_results.append((ranked_paper, is_bookmarked))
            
        return packaged_results

    async def get_ranked_arxiv_papers(
        self, limit: int = 50, offset: int = 0, tags: List[str] | None = None, user_id: str | None = None
    ) -> List[Tuple[RankedPaper, bool]]:
        """Gets ranked ArXiv papers, sorted by score, including bookmark status."""
        
        is_bookmarked_subquery = (
            select(func.count(UserPaperBookmark.paper_id) > 0)
            .where(UserPaperBookmark.paper_id == Paper.id, UserPaperBookmark.user_id == user_id)
            .label("is_bookmarked")
        ) if user_id else false().label("is_bookmarked")

        query = (
            select(Paper, is_bookmarked_subquery)
            .options(selectinload(Paper.authors))
            .where(Paper.source == 'arxiv')
        )
        
        if tags:
            # --- FIX: Replaced .has_any() with a backwards-compatible OR chain ---
            # .has_any() translates to the '?|' operator which is not supported on older PG versions.
            # This loop builds a chain of (col @> tag1 OR col @> tag2) which is equivalent and works everywhere.
            tag_conditions = []
            for tag in tags:
                tag_conditions.append(Paper.keywords.contains([tag]))
                tag_conditions.append(Paper.user_tags.contains([tag]))
            query = query.where(or_(*tag_conditions))
        
        # Apply ordering and pagination after all filters
        query = query.order_by(Paper.final_score.desc().nulls_last(), Paper.id.desc()).offset(offset).limit(limit)
        
        return await self._fetch_and_package_results(query)

    async def get_ranked_openreview_papers(
        self, limit: int = 50, offset: int = 0,
        tags: List[str] | None = None, venue: str | None = None,
        year: int | None = None, category: str | None = None, user_id: str | None = None
    ) -> List[Tuple[RankedPaper, bool]]:
        """Gets ranked OpenReview papers with filters, including bookmark status."""
        
        is_bookmarked_subquery = (
            select(func.count(UserPaperBookmark.paper_id) > 0)
            .where(UserPaperBookmark.paper_id == Paper.id, UserPaperBookmark.user_id == user_id)
            .label("is_bookmarked")
        ) if user_id else false().label("is_bookmarked")
        
        query = (
            select(Paper, is_bookmarked_subquery)
            .options(selectinload(Paper.authors))
            .where(Paper.source == 'openreview')
        )
        
        if tags:
            # --- FIX: Applying the same backwards-compatible logic here ---
            tag_conditions = []
            for tag in tags:
                tag_conditions.append(Paper.keywords.contains([tag]))
                tag_conditions.append(Paper.user_tags.contains([tag]))
            query = query.where(or_(*tag_conditions))
            
        if venue:
            query = query.where(Paper.venue_or_category.ilike(f"%{venue}%"))
        if year:
            start_date = date(year, 1, 1)
            end_date = date(year + 1, 1, 1)
            query = query.where(Paper.year_or_date >= start_date, Paper.year_or_date < end_date)
        if category:
            query = query.where(Paper.category == category)
        
        # Apply ordering and pagination after all filters
        query = query.order_by(Paper.final_score.desc().nulls_last(), Paper.id.desc()).offset(offset).limit(limit)
        
        return await self._fetch_and_package_results(query)