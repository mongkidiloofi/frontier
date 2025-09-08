# File: backend/controller/comment_controller.py

# --- CORRECTED IMPORTS ---
from litestar import Controller, get, post
from litestar.di import Provide  # <-- Import Provide for handler-level dependencies
from litestar.exceptions import NotAuthorizedException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any
from dataclasses import dataclass
from datetime import datetime

# Local application imports
from backend.auth import get_current_user_from_token
# 'get_db_session' import is no longer needed here
from backend.model.comment import Comment
from backend.model.comment_repository import comment_repository

@dataclass
class CommentCreateDTO:
    body: str

@dataclass
class CommentReadDTO:
    id: int
    body: str
    created_at: datetime
    author_id: str

    @classmethod
    def from_model(cls, model: Comment) -> "CommentReadDTO":
        return cls(
            id=model.id,
            body=model.body,
            created_at=model.created_at,
            author_id=model.author_id,
        )

class CommentController(Controller):
    path = "/api/papers/{paper_id:int}/comments"

    @get("/")
    async def list_comments_for_paper(
        self,
        paper_id: int,
        # --- CORRECTED ---
        # Signature is now clean. Session is injected from the app.
        session: AsyncSession,
        limit: int = 20,
        offset: int = 0,
    ) -> List[CommentReadDTO]:
        db_comments = await comment_repository.get_comments_for_paper(
            session, paper_id, limit=limit, offset=offset
        )
        return [CommentReadDTO.from_model(comment) for comment in db_comments]

    # --- CORRECTED DECORATOR ---
    # The handler-specific dependency 'user_payload' now correctly uses 'Provide'.
    @post("/", status_code=201, dependencies={"user_payload": Provide(get_current_user_from_token, sync_to_thread=False)})
    async def create_comment_for_paper(
        self,
        paper_id: int,
        data: CommentCreateDTO,
        user_payload: Dict[str, Any],
        # --- CORRECTED SIGNATURE ---
        # Removed '= Depends(get_db_session)'.
        session: AsyncSession,
    ) -> CommentReadDTO:
        author_id = user_payload.get("sub")
        if not author_id:
            raise NotAuthorizedException("Invalid user token: 'sub' claim missing")

        new_comment = await comment_repository.create_comment(
            session,
            paper_id=paper_id,
            body=data.body,
            author_id=author_id,
        )
        return CommentReadDTO.from_model(new_comment)