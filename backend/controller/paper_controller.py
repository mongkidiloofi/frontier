"""
API Controller for handling all paper-related endpoints.
"""
from litestar import Controller, get, post, delete, Response, status_codes
from litestar.di import Provide
from litestar.exceptions import HTTPException, NotFoundException
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

from backend.auth import User, get_current_user, get_optional_user
from backend.model.paper import Paper
from backend.model.paper_repository import PaperRepository
from backend.model.ranking_repository import RankingRepository
from backend.model.bookmark_repository import BookmarkRepository
from backend.dependencies import (
    provide_bookmark_repository,
    provide_paper_repository,
    provide_ranking_repository,
)

# ... (All DTOs are correct, no changes needed here) ...
@dataclass
class VoteDTO: direction: str
@dataclass
class TagDTO: tag: str
@dataclass
class PaperDTO:
    id: int; source: str; source_id: str; title: str; authors: list[str]; abstract: str | None; paper_url: str; pdf_url: str | None; venue_or_category: str; year_or_date: str | None; upvotes: int; downvotes: int; tags: List[Dict[str, Any]] = field(default_factory=list); category: str | None = None; final_score: float | None = None; recency_component: float | None = None; reputation_component: float | None = None; popularity_component: float | None = None; is_bookmarked: bool | None = None
    @classmethod
    def _get_author_names(cls, paper: Paper) -> List[str]:
        if paper.source == 'openreview':
            if paper.authors_json and isinstance(paper.authors_json, list): return [author_data.get('name', 'Unknown Author') for author_data in paper.authors_json]
            return []
        if paper.authors: return [author.display_name for author in paper.authors]
        return []
    @classmethod
    def _build_unified_tags(cls, paper: Paper) -> List[Dict[str, Any]]:
        unified_tags = []
        for tag in (paper.keywords or []): unified_tags.append({"name": tag, "isRemovable": False})
        for tag in (paper.user_tags or []): unified_tags.append({"name": tag, "isRemovable": True})
        return unified_tags
    @classmethod
    def from_ranked_paper(cls, ranked_paper, is_bookmarked: Optional[bool] = False) -> "PaperDTO":
        paper = ranked_paper.paper
        return cls(id=paper.id, source=paper.source, source_id=paper.source_id, title=paper.title, authors=cls._get_author_names(paper), abstract=paper.abstract, paper_url=paper.paper_url, pdf_url=paper.pdf_url, venue_or_category=paper.venue_or_category, year_or_date=paper.year_or_date.isoformat() if paper.year_or_date else None, upvotes=paper.upvotes, downvotes=paper.downvotes, tags=cls._build_unified_tags(paper), category=paper.category, final_score=ranked_paper.final_score, recency_component=ranked_paper.recency_component, reputation_component=ranked_paper.reputation_component, popularity_component=ranked_paper.popularity_component, is_bookmarked=is_bookmarked)
    @classmethod
    def from_model(cls, model: Paper, is_bookmarked: Optional[bool] = False) -> "PaperDTO":
        return cls(id=model.id, source=model.source, source_id=model.source_id, title=model.title, authors=cls._get_author_names(model), abstract=model.abstract, paper_url=model.paper_url, pdf_url=model.pdf_url, venue_or_category=model.venue_or_category, year_or_date=model.year_or_date.isoformat() if model.year_or_date else None, upvotes=model.upvotes, downvotes=model.downvotes, tags=cls._build_unified_tags(model), category=model.category, is_bookmarked=is_bookmarked)


class PaperController(Controller):
    path = "/api/papers"
    dependencies = {
        "bookmark_repo": Provide(provide_bookmark_repository),
        "paper_repo": Provide(provide_paper_repository),
        "ranking_repo": Provide(provide_ranking_repository),
    }

    # ... (get_paper, add_tag, remove_tag, vote_on_paper, add_bookmark, remove_bookmark are all correct) ...
    @get("/{paper_id:int}", dependencies={"current_user": Provide(get_optional_user, sync_to_thread=False)})
    async def get_paper(self, paper_id: int, paper_repo: PaperRepository, current_user: Optional[User]) -> PaperDTO:
        user_id = current_user.id if current_user else None
        paper_data = await paper_repo.get_paper_by_id(paper_id, user_id=user_id)
        if not paper_data: raise NotFoundException(f"Paper with id {paper_id} not found")
        paper, is_bookmarked = paper_data
        return PaperDTO.from_model(paper, is_bookmarked=is_bookmarked)

    @post("/{paper_id:int}/tags", dependencies={"current_user": Provide(get_current_user, sync_to_thread=False)})
    async def add_tag(self, paper_id: int, data: TagDTO, current_user: User, paper_repo: PaperRepository) -> Response:
        result = await paper_repo.add_user_tag(paper_id, data.tag)
        if result == 'NOT_FOUND': raise NotFoundException("Paper not found")
        if result == 'FULL': raise HTTPException(status_code=409, detail="Tag limit reached")
        if result == 'EXISTS': raise HTTPException(status_code=409, detail="Tag already exists")
        return Response(status_code=status_codes.HTTP_201_CREATED)

    @delete("/{paper_id:int}/tags", status_code=status_codes.HTTP_204_NO_CONTENT, dependencies={"current_user": Provide(get_current_user, sync_to_thread=False)})
    async def remove_tag(self, paper_id: int, data: TagDTO, current_user: User, paper_repo: PaperRepository) -> None:
        result = await paper_repo.remove_user_tag(paper_id, data.tag)
        if result == 'NOT_FOUND' or result == 'TAG_NOT_FOUND': raise NotFoundException("Resource not found")

    @post("/{paper_id:int}/vote", status_code=status_codes.HTTP_204_NO_CONTENT, dependencies={"current_user": Provide(get_current_user, sync_to_thread=False)})
    async def vote_on_paper(self, paper_id: int, data: VoteDTO, current_user: User, paper_repo: PaperRepository) -> None:
        if data.direction not in ['up', 'down']: raise HTTPException(status_code=400, detail="Invalid vote direction")
        success = await paper_repo.vote_on_paper(paper_id, data.direction)
        if not success: raise NotFoundException("Paper not found")

    @post("/{paper_id:int}/bookmark", status_code=status_codes.HTTP_201_CREATED, summary="Bookmark a Paper", dependencies={"current_user": Provide(get_current_user, sync_to_thread=False)})
    async def add_bookmark(self, paper_id: int, current_user: User, bookmark_repo: BookmarkRepository) -> Response:
        await bookmark_repo.add(user_id=current_user.id, paper_id=paper_id)
        return Response(status_code=status_codes.HTTP_201_CREATED)

    @delete("/{paper_id:int}/bookmark", status_code=status_codes.HTTP_204_NO_CONTENT, summary="Remove a Bookmark", dependencies={"current_user": Provide(get_current_user, sync_to_thread=False)})
    async def remove_bookmark(self, paper_id: int, current_user: User, bookmark_repo: BookmarkRepository) -> None:
        await bookmark_repo.remove(user_id=current_user.id, paper_id=paper_id)


    # --- THIS IS THE FIX ---
    # The 'session: AsyncSession' parameter has been removed from the signature.
    @get("/arxiv", dependencies={"current_user": Provide(get_optional_user, sync_to_thread=False)})
    async def list_arxiv_papers(self, ranking_repo: RankingRepository, current_user: Optional[User], limit: int = 50, offset: int = 0, tags: str | None = None) -> List[PaperDTO]:
        user_id = current_user.id if current_user else None
        ranked_papers_data = await ranking_repo.get_ranked_arxiv_papers(limit=limit, offset=offset, tags=tags.split(',') if tags else None, user_id=user_id)
        return [PaperDTO.from_ranked_paper(rp, is_bm) for rp, is_bm in ranked_papers_data]

    # --- THIS IS THE FIX ---
    # The 'session: AsyncSession' parameter has also been removed here.
    @get("/openreview", dependencies={"current_user": Provide(get_optional_user, sync_to_thread=False)})
    async def list_openreview_papers(self, ranking_repo: RankingRepository, current_user: Optional[User], limit: int = 50, offset: int = 0, tags: str | None = None, venue: str | None = None, year: int | None = None, category: str | None = None) -> List[PaperDTO]:
        user_id = current_user.id if current_user else None
        ranked_papers_data = await ranking_repo.get_ranked_openreview_papers(limit=limit, offset=offset, tags=tags.split(',') if tags else None, venue=venue, year=year, category=category, user_id=user_id)
        return [PaperDTO.from_ranked_paper(rp, is_bm) for rp, is_bm in ranked_papers_data]