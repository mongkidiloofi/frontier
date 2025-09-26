"""
This module defines the API endpoints for interacting with reading lists and
their entries. It uses the ReadingListService to perform business logic and
handles HTTP request/response cycles.
"""
import uuid
from typing import List

from litestar import Controller, get, post
from litestar.datastructures import State
from litestar.di import Provide
from litestar.dto import DTOData
# --- THIS IS THE FINAL, CORRECT IMPORT PATH ---
from litestar.plugins.pydantic import PydanticDTO
from litestar.exceptions import HTTPException, NotFoundException, PermissionDeniedException
from litestar.status_codes import HTTP_201_CREATED
from pydantic import BaseModel, Field

from backend.model.profile import Profile
from backend.services.list_service import (
    EntryNotFoundException,
    ListFullException,
    ListNotFoundException,
    PermissionDeniedException as ServicePermissionDenied,
    ReadingListService,
)

# =============================================================================
# DTOs and Response Models (Data Contracts for the API)
# =============================================================================

# --- Pydantic Models for Data Structure ---
class CreateListDTO(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    is_public: bool = True

class CreateEntryDTO(BaseModel):
    paper_title: str = Field(min_length=3, max_length=500)
    paper_link: str = Field(max_length=512)

class VoteDTO(BaseModel):
    vote: str

# --- Litestar DTO Factories for Request Handling ---
class CreateListRequestDTO(PydanticDTO[CreateListDTO]):
    pass

class CreateEntryRequestDTO(PydanticDTO[CreateEntryDTO]):
    pass

class VoteRequestDTO(PydanticDTO[VoteDTO]):
    pass

# --- Response Models ---
class EntryResponse(BaseModel):
    id: int; paper_title: str; paper_link: str; added_by_id: uuid.UUID; score: int
    class Config: from_attributes = True

class ListDetailResponse(BaseModel):
    id: int; title: str; description: str | None; is_public: bool; creator_id: uuid.UUID; score: int; entries: List[EntryResponse]
    class Config: from_attributes = True

class ListSummaryResponse(BaseModel):
    id: int; title: str; description: str | None; creator_id: uuid.UUID; score: int
    class Config: from_attributes = True

# =============================================================================
# Controllers
# =============================================================================
class ReadingListController(Controller):
    path = "/lists"
    dependencies = {"list_service": Provide(ReadingListService, sync_to_thread=False)}

    @post("/", status_code=HTTP_201_CREATED, dto=CreateListRequestDTO)
    async def create_list(
        self, data: DTOData[CreateListDTO], list_service: ReadingListService, state: State
    ) -> ListSummaryResponse:
        dto = data.create_instance()
        current_user: Profile = state.user
        new_list = await list_service.create_new_list(
            creator_id=current_user.id, title=dto.title, description=dto.description, is_public=dto.is_public
        )
        return ListSummaryResponse(**new_list.__dict__, score=0)

    @get("/public")
    async def get_public_lists(self, list_service: ReadingListService) -> List[ListSummaryResponse]:
        lists_with_scores = await list_service.repository.get_public_lists_with_scores()
        return [ListSummaryResponse(**list_obj.__dict__, score=score) for list_obj, score in lists_with_scores]

    @get("/{list_id:int}")
    async def get_list_details(self, list_id: int, list_service: ReadingListService) -> ListDetailResponse:
        try:
            list_obj = await list_service.repository.get_list_by_id(list_id)
            if not list_obj: raise ListNotFoundException
            public_lists = await list_service.repository.get_public_lists_with_scores()
            list_score = next((score for lst, score in public_lists if lst.id == list_id), 0)
            entries_with_scores = await list_service.repository.get_list_entries_with_scores(list_id)
            entry_responses = [EntryResponse(**entry.__dict__, score=score) for entry, score in entries_with_scores]
            return ListDetailResponse(**list_obj.__dict__, score=list_score, entries=entry_responses)
        except ListNotFoundException:
            raise NotFoundException(f"List with ID {list_id} not found.")

    @post("/{list_id:int}/entries", status_code=HTTP_201_CREATED, dto=CreateEntryRequestDTO)
    async def add_list_entry(
        self, list_id: int, data: DTOData[CreateEntryDTO], list_service: ReadingListService, state: State
    ) -> EntryResponse:
        dto = data.create_instance()
        current_user: Profile = state.user
        try:
            new_entry = await list_service.add_entry(
                list_id=list_id, user_id=current_user.id, paper_title=dto.paper_title, paper_link=dto.paper_link
            )
            return EntryResponse(**new_entry.__dict__, score=0)
        except ListNotFoundException:
            raise NotFoundException(f"List with ID {list_id} not found.")
        except ListFullException as e:
            raise HTTPException(detail=str(e), status_code=409)
        except ServicePermissionDenied as e:
            raise PermissionDeniedException(detail=str(e))

    @post("/{list_id:int}/vote", dto=VoteRequestDTO)
    async def vote_on_list(
        self, list_id: int, data: DTOData[VoteDTO], list_service: ReadingListService, state: State
    ) -> None:
        dto = data.create_instance()
        current_user: Profile = state.user
        if dto.vote not in ["endorse", "flag"]:
            raise HTTPException(detail="Vote must be 'endorse' or 'flag'.", status_code=400)
        try:
            await list_service.handle_list_vote(user_id=current_user.id, list_id=list_id, direction=dto.vote)
        except ListNotFoundException:
            raise NotFoundException(f"List with ID {list_id} not found.")

class ListEntryController(Controller):
    path = "/entries"
    dependencies = {"list_service": Provide(ReadingListService, sync_to_thread=False)}

    @post("/{entry_id:int}/vote", dto=VoteRequestDTO)
    async def vote_on_entry(
        self, entry_id: int, data: DTOData[VoteDTO], list_service: ReadingListService, state: State
    ) -> None:
        dto = data.create_instance()
        current_user: Profile = state.user
        if dto.vote not in ["endorse", "flag"]:
            raise HTTPException(detail="Vote must be 'endorse' or 'flag'.", status_code=400)
        try:
            await list_service.handle_entry_vote(user_id=current_user.id, entry_id=entry_id, direction=dto.vote)
        except EntryNotFoundException:
            raise NotFoundException(f"Entry with ID {entry_id} not found.")