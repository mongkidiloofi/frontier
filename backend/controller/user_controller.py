from litestar import Controller, get
from litestar.di import Provide
from typing import List

from backend.dependencies import provide_bookmark_repository
from backend.model.bookmark_repository import BookmarkRepository
from backend.auth import User
from .paper_controller import PaperDTO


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

        # --- BUG FIX ---
        # 1. Changed the method call from the incorrect `from_orm` to the correct `from_model`.
        # 2. Explicitly set `is_bookmarked=True` on each paper DTO, since this endpoint
        #    by definition only returns papers that the user has bookmarked.
        return [PaperDTO.from_model(p, is_bookmarked=True) for p in papers]