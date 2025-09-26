"""
This module defines the SQLAlchemy ORM models related to the reading list feature.
It includes models for ReadingList, ListEntry, and their respective vote trackers.
"""

import uuid
from datetime import datetime
from typing import List, TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    TIMESTAMP,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

if TYPE_CHECKING:
    from .profile import Profile


class ReadingList(Base):
    """
    Represents a curated list of papers, which can be public or private.
    """

    __tablename__ = "reading_lists"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_public: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true"
    )
    creator_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id"), nullable=False, index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # --- Relationships ---
    creator: Mapped["Profile"] = relationship(foreign_keys=[creator_id])
    entries: Mapped[List["ListEntry"]] = relationship(
        back_populates="reading_list", cascade="all, delete-orphan"
    )
    votes: Mapped[List["ListVote"]] = relationship(
        back_populates="reading_list", cascade="all, delete-orphan"
    )


class ListEntry(Base):
    """
    Represents a single paper entry within a ReadingList.
    """

    __tablename__ = "list_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    list_id: Mapped[int] = mapped_column(
        ForeignKey("reading_lists.id"), nullable=False, index=True
    )
    paper_title: Mapped[str] = mapped_column(String(500), nullable=False)
    paper_link: Mapped[str] = mapped_column(String(512), nullable=False)
    added_by_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id"), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )

    # --- Relationships ---
    reading_list: Mapped["ReadingList"] = relationship(back_populates="entries")
    added_by: Mapped["Profile"] = relationship(foreign_keys=[added_by_id])
    votes: Mapped[List["EntryVote"]] = relationship(
        back_populates="list_entry", cascade="all, delete-orphan"
    )


class ListVote(Base):
    """
    Tracks a user's vote on a specific ReadingList to prevent duplicate votes.
    """

    __tablename__ = "list_votes"

    list_id: Mapped[int] = mapped_column(
        ForeignKey("reading_lists.id"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id"), primary_key=True)
    vote_value: Mapped[int] = mapped_column(
        Integer, nullable=False
    )  # 1 for Endorse, -1 for Flag

    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # --- Relationships ---
    reading_list: Mapped["ReadingList"] = relationship(back_populates="votes")
    user: Mapped["Profile"] = relationship()


class EntryVote(Base):
    """
    Tracks a user's vote on a specific ListEntry.
    """

    __tablename__ = "entry_votes"

    entry_id: Mapped[int] = mapped_column(
        ForeignKey("list_entries.id"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id"), primary_key=True)
    vote_value: Mapped[int] = mapped_column(
        Integer, nullable=False
    )  # 1 for Endorse, -1 for Flag

    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # --- Relationships ---
    list_entry: Mapped["ListEntry"] = relationship(back_populates="votes")
    user: Mapped["Profile"] = relationship()