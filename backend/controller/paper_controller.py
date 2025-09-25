"""
API Controller for handling all paper-related endpoints.
"""
from typing import List, Optional

from litestar import Controller, delete, get, post, Response, status_codes
from litestar.di import Provide
from litestar.exceptions import HTTPException, NotFoundException
from pydantic import BaseModel, Field

from backend.auth import get_current_profile
from backend.model.bookmark_repository import BookmarkRepository
from backend.model.paper_repository import PaperRepository
from backend.model.profile import Profile
from backend.model.ranking_repository import RankingRepository

# --- Input DTOs (using Pydantic for validation) ---
class VoteData(BaseModel):
    direction: str = Field(pattern=r"^(up|down)$")

class TagData(BaseModel):
    tag: str


# --- Return DTO ---
# This defines the shape of the data we send back to the frontend.
class PaperDTO(BaseModel):
    id: int
    title: str
    summary: Optional[str] # Your 'abstract' field in the model is nullable
    arxiv_id: str # We will map 'source_id' to this field
    authors: List[str] = []
    ranking_score: Optional[float] = 0.0 # Your 'final_score' is nullable
    is_bookmarked: bool = False

    class Config:
        from_attributes = True


class PaperController(Controller):
    path = "/api/papers"

    @get("/{paper_id:int}")
    async def get_paper(self, paper_id: int, paper_repo: PaperRepository, profile: Optional[Profile]) -> PaperDTO:
        user_id = profile.id if profile else None
        paper_data = await paper_repo.get_paper_by_id(paper_id, user_id=user_id)
        if not paper_data:
            raise NotFoundException(f"Paper with id {paper_id} not found")

        paper, is_bookmarked = paper_data
        
        # Explicit dictionary creation for robustness
        paper_dict = {
            "id": paper.id,
            "title": paper.title,
            "summary": paper.abstract,
            "arxiv_id": paper.source_id,
            "authors": [author.display_name for author in paper.authors],
            "ranking_score": paper.final_score,
            "is_bookmarked": is_bookmarked,
        }
        return PaperDTO.model_validate(paper_dict)

    # ... (other methods remain the same) ...

    @post("/{paper_id:int}/tags", dependencies={"profile": Provide(get_current_profile)})
    async def add_tag(self, paper_id: int, data: TagData, profile: Profile, paper_repo: PaperRepository) -> Response:
        result = await paper_repo.add_user_tag(paper_id, data.tag)
        if result == 'NOT_FOUND': raise NotFoundException("Paper not found")
        if result == 'FULL': raise HTTPException(status_code=409, detail="Tag limit reached")
        if result == 'EXISTS': raise HTTPException(status_code=409, detail="Tag already exists")
        return Response(status_code=status_codes.HTTP_201_CREATED)

    @delete("/{paper_id:int}/tags", status_code=status_codes.HTTP_204_NO_CONTENT, dependencies={"profile": Provide(get_current_profile)})
    async def remove_tag(self, paper_id: int, data: TagData, profile: Profile, paper_repo: PaperRepository) -> None:
        result = await paper_repo.remove_user_tag(paper_id, data.tag)
        if result == 'NOT_FOUND' or result == 'TAG_NOT_FOUND': raise NotFoundException("Resource not found")

    @post("/{paper_id:int}/vote", status_code=status_codes.HTTP_204_NO_CONTENT, dependencies={"profile": Provide(get_current_profile)})
    async def vote_on_paper(self, paper_id: int, data: VoteData, profile: Profile, paper_repo: PaperRepository) -> None:
        success = await paper_repo.vote_on_paper(paper_id, data.direction)
        if not success: raise NotFoundException("Paper not found")

    @post("/{paper_id:int}/bookmark", status_code=status_codes.HTTP_201_CREATED, summary="Bookmark a Paper", dependencies={"profile": Provide(get_current_profile)})
    async def add_bookmark(self, paper_id: int, profile: Profile, bookmark_repo: BookmarkRepository) -> Response:
        await bookmark_repo.add(user_id=profile.id, paper_id=paper_id)
        return Response(status_code=status_codes.HTTP_201_CREATED)

    @delete("/{paper_id:int}/bookmark", status_code=status_codes.HTTP_204_NO_CONTENT, summary="Remove a Bookmark", dependencies={"profile": Provide(get_current_profile)})
    async def remove_bookmark(self, paper_id: int, profile: Profile, bookmark_repo: BookmarkRepository) -> None:
        await bookmark_repo.remove(user_id=profile.id, paper_id=paper_id)

    @get("/arxiv")
    async def list_arxiv_papers(self, ranking_repo: RankingRepository, profile: Optional[Profile], limit: int = 50, offset: int = 0, tags: str | None = None) -> List[PaperDTO]:
        user_id = profile.id if profile else None
        ranked_papers_data = await ranking_repo.get_ranked_arxiv_papers(limit=limit, offset=offset, tags=tags.split(',') if tags else None, user_id=user_id)
        
        results = []
        for ranked_paper, is_bookmarked in ranked_papers_data:
            # --- THE FINAL FIX ---
            # We access the nested '.paper' object from the RankedPaper dataclass
            paper_model = ranked_paper.paper
            paper_dict = {
                "id": paper_model.id,
                "title": paper_model.title,
                "summary": paper_model.abstract,
                "arxiv_id": paper_model.source_id,
                "authors": [author.display_name for author in paper_model.authors],
                "ranking_score": ranked_paper.final_score, # Score comes from the wrapper
                "is_bookmarked": is_bookmarked,
            }
            results.append(PaperDTO.model_validate(paper_dict))
        return results

    @get("/openreview")
    async def list_openreview_papers(self, ranking_repo: RankingRepository, profile: Optional[Profile], limit: int = 50, offset: int = 0, tags: str | None = None, venue: str | None = None, year: int | None = None, category: str | None = None) -> List[PaperDTO]:
        user_id = profile.id if profile else None
        ranked_papers_data = await ranking_repo.get_ranked_openreview_papers(limit=limit, offset=offset, tags=tags.split(',') if tags else None, venue=venue, year=year, category=category, user_id=user_id)
        
        results = []
        for ranked_paper, is_bookmarked in ranked_papers_data:
            # --- THE FINAL FIX ---
            paper_model = ranked_paper.paper
            paper_dict = {
                "id": paper_model.id,
                "title": paper_model.title,
                "summary": paper_model.abstract,
                "arxiv_id": paper_model.source_id,
                "authors": [author.display_name for author in paper_model.authors],
                "ranking_score": ranked_paper.final_score,
                "is_bookmarked": is_bookmarked,
            }
            results.append(PaperDTO.model_validate(paper_dict))
        return results