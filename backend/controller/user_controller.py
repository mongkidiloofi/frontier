# backend/controller/user_controller.py

from litestar import Controller, get
from litestar.di import Provide
from typing import List

from backend.dependencies import provide_bookmark_repository
from backend.model.bookmark_repository import BookmarkRepository
from backend.auth import User  # Assuming you have a User DTO from your auth dependency
# You'll likely need to define PaperDTO, possibly in a new dto.py file
from .paper_controller import PaperDTO # Or from backend.dto import PaperDTO

class UserController(Controller):
    path = "/api/me"
    dependencies = {
        "bookmark_repo": Provide(provide_bookmark_repository)
    }

    @get("/bookmarks", summary="List My Bookmarks")
    async def get_my_bookmarks(
        self,
        current_user: User,
        bookmark_repo: BookmarkRepository,
    ) -> List[PaperDTO]:
        """Gets a list of all papers bookmarked by the current user."""
        papers = await bookmark_repo.list_by_user(user_id=current_user.id)
        return [PaperDTO.from_orm(p) for p in papers]