"""
API Controller for handling comments on papers.
"""
from litestar import Controller, get, post, Response, status_codes
from litestar.di import Provide
from dataclasses import dataclass
from typing import List

from backend.auth import User, get_current_user
from backend.model.comment_repository import CommentRepository
from backend.dependencies import provide_comment_repository


@dataclass
class CommentCreateDTO:
    body: str

@dataclass
class CommentReadDTO:
    id: int; paper_id: int; author_id: str; body: str; created_at: str
    @classmethod
    def from_model(cls, model) -> "CommentReadDTO":
        return cls(id=model.id, paper_id=model.paper_id, author_id=model.author_id, body=model.body, created_at=model.created_at.isoformat())

class CommentController(Controller):
    path = "/api/papers/{paper_id:int}/comments"
    dependencies = {
        "comment_repo": Provide(provide_comment_repository)
    }

    @get()
    async def list_comments_for_paper(self, paper_id: int, comment_repo: CommentRepository) -> List[CommentReadDTO]:
        db_comments = await comment_repo.list_by_paper_id(paper_id=paper_id)
        return [CommentReadDTO.from_model(comment) for comment in db_comments]

    # --- THIS IS THE FIX ---
    @post(
        status_code=status_codes.HTTP_201_CREATED,
        # We add 'sync_to_thread=False' to silence the final warning.
        dependencies={"current_user": Provide(get_current_user, sync_to_thread=False)}
    )
    async def create_comment_for_paper(self, paper_id: int, data: CommentCreateDTO, comment_repo: CommentRepository, current_user: User) -> CommentReadDTO:
        author_id = current_user.id
        new_comment = await comment_repo.create(paper_id=paper_id, body=data.body, author_id=author_id)
        return CommentReadDTO.from_model(new_comment)