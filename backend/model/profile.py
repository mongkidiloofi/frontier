"""
This module defines the Profile model, which represents application-specific
user data linked to Supabase's auth.users table.
"""
import enum
import uuid
from typing import List, TYPE_CHECKING

from sqlalchemy import Column, Enum, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, relationship

# Assuming you have a declarative base from database.py
from .database import Base

# --- ADDED: Type checking block to prevent circular imports ---
if TYPE_CHECKING:
    from .reading_list import ReadingList


class AccountType(str, enum.Enum):
    """
    Enum for the different types of user accounts your application supports.
    """
    PUBLIC = "public"
    ANONYMOUS = "anonymous"
    SEMI_ANONYMOUS = "semi_anonymous"


class Profile(Base):
    """
    Represents a user's public profile, linked to their authentication identity
    in Supabase's `auth.users` table.
    """
    __tablename__ = "profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    account_type = Column(Enum(AccountType), nullable=False)
    username = Column(String, unique=True, nullable=True)
    full_name = Column(String, nullable=True)

    # --- ADDED: Bi-directional relationship to ReadingList ---
    # This creates a 'profile.reading_lists' attribute that will hold all
    # ReadingList objects created by this profile. It is the other side
    # of the 'ReadingList.creator' relationship.
    reading_lists: Mapped[List["ReadingList"]] = relationship(
        back_populates="creator",
        cascade="all, delete-orphan", # Optional: Deletes user's lists if profile is deleted
        foreign_keys="ReadingList.creator_id"
    )