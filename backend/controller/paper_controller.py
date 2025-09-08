# File: backend/controller/paper_controller.py

from litestar import Controller, get, post, delete, Response, status_codes
from litestar.di import Provide
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any
from dataclasses import dataclass, field

from backend.auth import get_current_user_from_token
from backend.model.paper import Paper
from backend.model.paper_repository import paper_repository
from backend.model.ranking_repository import ranking_repository, RankedPaper

# DTOs are correct, no changes needed
@dataclass
class VoteDTO: direction: str
@dataclass
class TagDTO: tag: str

@dataclass
class PaperDTO:
    id: int
    source: str
    source_id: str
    title: str
    authors: list[str]
    abstract: str | None
    paper_url: str
    pdf_url: str | None
    venue_or_category: str
    year_or_date: str | None
    upvotes: int
    downvotes: int
    tags: List[Dict[str, Any]] = field(default_factory=list)
    category: str | None = None
    replies_data: dict | None = None
    final_score: float | None = None
    recency_component: float | None = None
    reputation_component: float | None = None
    popularity_component: float | None = None
    
    # ... (rest of the DTO methods are fine) ...
    @classmethod
    def _get_author_names(cls, paper: Paper) -> List[str]:
        if paper.source == 'openreview':
            if paper.authors_json and isinstance(paper.authors_json, list):
                return [author_data.get('name', 'Unknown Author') for author_data in paper.authors_json]
            return []
        if paper.authors:
            return [author.display_name for author in paper.authors]
        return []

    @classmethod
    def _build_unified_tags(cls, paper: Paper) -> List[Dict[str, Any]]:
        unified_tags = []
        for tag in (paper.keywords or []):
            unified_tags.append({"name": tag, "isRemovable": False})
        for tag in (paper.user_tags or []):
            unified_tags.append({"name": tag, "isRemovable": True})
        return unified_tags

    @classmethod
    def from_ranked_paper(cls, ranked_paper: RankedPaper) -> "PaperDTO":
        paper = ranked_paper.paper
        return cls(
            id=paper.id, source=paper.source, source_id=paper.source_id, title=paper.title,
            authors=cls._get_author_names(paper), abstract=paper.abstract, paper_url=paper.paper_url,
            pdf_url=paper.pdf_url, venue_or_category=paper.venue_or_category,
            year_or_date=paper.year_or_date.isoformat() if paper.year_or_date else None,
            upvotes=paper.upvotes, downvotes=paper.downvotes, tags=cls._build_unified_tags(paper),
            category=paper.category, final_score=ranked_paper.final_score,
            recency_component=ranked_paper.recency_component,
            reputation_component=ranked_paper.reputation_component,
            popularity_component=ranked_paper.popularity_component
        )

    @classmethod
    def from_model(cls, model: Paper) -> "PaperDTO":
        return cls(
            id=model.id, source=model.source, source_id=model.source_id, title=model.title,
            authors=cls._get_author_names(model), abstract=model.abstract, paper_url=model.paper_url,
            pdf_url=model.pdf_url, venue_or_category=model.venue_or_category,
            year_or_date=model.year_or_date.isoformat() if model.year_or_date else None,
            upvotes=model.upvotes, downvotes=model.downvotes, tags=cls._build_unified_tags(model),
            category=model.category
        )


class PaperController(Controller):
    path = "/api/papers"
    
    # Other methods are correct as previously provided...
    @get("/{paper_id:int}")
    async def get_paper(self, paper_id: int, session: AsyncSession) -> Response[PaperDTO]:
        # ... implementation ...
        paper = await paper_repository.get_paper_by_id(session, paper_id)
        if not paper:
            return Response(status_code=status_codes.HTTP_404_NOT_FOUND, content={"error": "Paper not found"})
        return Response(content=PaperDTO.from_model(paper))

    @post("/{paper_id:int}/tags", status_code=status_codes.HTTP_201_CREATED, dependencies={"user_payload": Provide(get_current_user_from_token, sync_to_thread=False)})
    async def add_tag(self, paper_id: int, data: TagDTO, user_payload: Dict[str, Any], session: AsyncSession) -> Response[None]:
        # ... implementation ...
        result = await paper_repository.add_user_tag(session, paper_id, data.tag)
        if result == 'NOT_FOUND': return Response(status_code=status_codes.HTTP_404_NOT_FOUND, content={"error": "Paper not found"})
        if result == 'FULL': return Response(status_code=status_codes.HTTP_409_CONFLICT, content={"error": "Tag limit reached"})
        if result == 'EXISTS': return Response(status_code=status_codes.HTTP_409_CONFLICT, content={"error": "Tag already exists"})
        return Response(status_code=status_codes.HTTP_201_CREATED)

    @delete("/{paper_id:int}/tags", status_code=status_codes.HTTP_204_NO_CONTENT, dependencies={"user_payload": Provide(get_current_user_from_token, sync_to_thread=False)})
    async def remove_tag(self, paper_id: int, data: TagDTO, user_payload: Dict[str, Any], session: AsyncSession) -> Response[None]:
        # ... implementation ...
        result = await paper_repository.remove_user_tag(session, paper_id, data.tag)
        if result == 'NOT_FOUND' or result == 'TAG_NOT_FOUND': return Response(status_code=status_codes.HTTP_404_NOT_FOUND, content={"error": "Resource not found"})
        return Response(status_code=status_codes.HTTP_204_NO_CONTENT)

    @post("/{paper_id:int}/vote", status_code=status_codes.HTTP_204_NO_CONTENT, dependencies={"user_payload": Provide(get_current_user_from_token, sync_to_thread=False)})
    async def vote_on_paper(self, paper_id: int, data: VoteDTO, user_payload: Dict[str, Any], session: AsyncSession) -> Response[None]:
        # ... implementation ...
        if data.direction not in ['up', 'down']:
            return Response(status_code=status_codes.HTTP_400_BAD_REQUEST, content={"error": "Invalid vote direction"})
        success = await paper_repository.vote_on_paper(session, paper_id, data.direction)
        if not success:
            return Response(status_code=status_codes.HTTP_404_NOT_FOUND, content={"error": "Paper not found"})
        return Response(status_code=status_codes.HTTP_204_NO_CONTENT)


    @get("/arxiv")
    async def list_arxiv_papers(
        self,
        # --- FIX: Moved 'session' to be before the default arguments ---
        session: AsyncSession,
        limit: int = 50,
        offset: int = 0,
        tags: str | None = None
    ) -> List[PaperDTO]:
        tags_list = tags.split(',') if tags else None
        ranked_papers = await ranking_repository.get_ranked_arxiv_papers(session, limit=limit, offset=offset, tags=tags_list)
        return [PaperDTO.from_ranked_paper(rp) for rp in ranked_papers]

    @get("/openreview")
    async def list_openreview_papers(
        self,
        # --- FIX: Moved 'session' to be before the default arguments ---
        session: AsyncSession,
        limit: int = 50,
        offset: int = 0,
        tags: str | None = None,
        venue: str | None = None,
        year: int | None = None,
        category: str | None = None
    ) -> List[PaperDTO]:
        tags_list = tags.split(',') if tags else None
        ranked_papers = await ranking_repository.get_ranked_openreview_papers(
            session, limit=limit, offset=offset, tags=tags_list, venue=venue, year=year, category=category
        )
        return [PaperDTO.from_ranked_paper(rp) for rp in ranked_papers]