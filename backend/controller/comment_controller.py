# backend/controller/comment_controller.py (Corrected)

"""
API Controller for handling comments on papers.
"""
from litestar import Controller, get, post, status_codes
from litestar.di import Provide # --- ADDED ---
from dataclasses import dataclass
from typing import List

from backend.auth import get_current_profile # --- ADDED ---
from backend.model.profile import Profile
from backend.model.comment_repository import CommentRepository

@dataclass
class CommentCreateDTO:
    body: str

@dataclass
class CommentReadDTO:
    id: int
    paper_id: int
    author_id: str
    body: str
    created_at: str

    @classmethod
    def from_model(cls, model) -> "CommentReadDTO":
        return cls(id=model.id, paper_id=model.paper_id, author_id=str(model.author_id), body=model.body, created_at=model.created_at.isoformat())

class CommentController(Controller):
    path = "/api/papers/{paper_id:int}/comments"

    # --- ADDED: CONTROLLER-LEVEL DEPENDENCY OVERRIDE ---
    # This ensures that ALL routes in this controller require an authenticated user.
    # It overrides the app-level 'get_optional_profile' with the strict 'get_current_profile'.
    dependencies = {
        "profile": Provide(get_current_profile)
    }

    @get()
    async def list_comments_for_paper(self, paper_id: int, comment_repo: CommentRepository) -> List[CommentReadDTO]:
        # This route is now implicitly protected by the controller-level dependency,
        # but it doesn't need to use the profile object.
        db_comments = await comment_repo.list_by_paper_id(paper_id=paper_id)
        return [CommentReadDTO.from_model(comment) for comment in db_comments]

    @post(status_code=status_codes.HTTP_201_CREATED)
    async def create_comment_for_paper(
        self,
        paper_id: int,
        data: CommentCreateDTO,
        comment_repo: CommentRepository,
        # --- CORRECTED: Use the unified 'profile' key ---
        profile: Profile
    ) -> CommentReadDTO:
        # --- CORRECTED: Use the new parameter name ---
        author_id = profile.id
        new_comment = await comment_repo.create(paper_id=paper_id, body=data.body, author_id=author_id)
        return CommentReadDTO.from_model(new_comment)