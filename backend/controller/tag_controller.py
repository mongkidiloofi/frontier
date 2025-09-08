# File: backend/controller/tag_controller.py

from litestar import Controller, get
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

# --- REMOVED ---
# 'Depends' is no longer needed.
# 'get_db_session' is no longer needed because it's provided by the app.

from backend.model.tag_repository import tag_repository

class TagController(Controller):
    path = "/api/tags"

    @get("/")
    async def get_all_tags(
        self,
        # --- CORRECTED ---
        # The signature is now clean. Litestar injects the 'session'
        # parameter by name from the main app's dependencies.
        session: AsyncSession,
    ) -> List[str]:
        """
        Returns a de-duplicated, alphabetized list of all tags in the system.
        This result is cached by the repository for performance.
        """
        all_tags = await tag_repository.get_all(session=session)
        return all_tags