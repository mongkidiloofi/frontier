# File: backend/model/author.py

from sqlalchemy import (
    Integer, String, Float, DateTime, func, Table, Column, ForeignKey, Boolean
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import List, TYPE_CHECKING
from .database import Base

# This import is safe here as it doesn't create a circular dependency
# on the Paper model itself, just the table name string.
if TYPE_CHECKING:
    from .paper import Paper # Import for type hinting only

# The association table remains the same.
paper_author_association_table = Table(
    "paper_author_association",
    Base.metadata,
    Column("paper_id", Integer, ForeignKey("papers.id"), primary_key=True),
    Column("author_id", Integer, ForeignKey("authors.id"), primary_key=True),
)

class Author(Base):
    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True)
    openalex_id: Mapped[str | None] = mapped_column(String(100), unique=True, index=True, nullable=True)
    display_name: Mapped[str] = mapped_column(String(255), index=True)
    
    is_provisional: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", index=True)
    
    # --- CORRECTED: Made columns explicit and nullable ---
    # This is important for placeholder authors who won't have this data.
    h_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cited_by_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    
    top_tier_venue_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    reputation_score: Mapped[float] = mapped_column(Float, default=0.0, server_default="0.0")
    last_updated: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # --- CORRECTED: The relationship now correctly uses the type hint ---
    # The string "Paper" is still used here, but the TYPE_CHECKING block
    # allows your IDE and type checkers to understand it.
    papers: Mapped[List["Paper"]] = relationship(
        secondary=paper_author_association_table, back_populates="authors"
    )