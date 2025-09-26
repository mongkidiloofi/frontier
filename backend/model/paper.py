import uuid
from datetime import date, datetime
from typing import Dict, List, TYPE_CHECKING

from sqlalchemy import (
    Column,
    Computed,
    Date,
    Float,
    ForeignKey, # --- ADDED
    Index,
    Integer,   # --- ADDED
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from .database import Base

if TYPE_CHECKING:
    from .author import Author
    from .profile import Profile # --- ADDED

from .author import paper_author_association_table


# =============================================================================
# ORM Models
# =============================================================================

class Paper(Base):
    __tablename__ = "papers"
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(50), index=True)
    source_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(500))
    authors_json: Mapped[Dict] = mapped_column(JSONB, nullable=False)
    abstract: Mapped[str | None] = mapped_column(Text)
    paper_url: Mapped[str] = mapped_column(String(255))
    pdf_url: Mapped[str | None]
    venue_or_category: Mapped[str] = mapped_column(String(200))
    year_or_date: Mapped[date] = mapped_column(Date)
    category: Mapped[str | None] = mapped_column(String(100))
    keywords: Mapped[list | None] = mapped_column(JSONB)
    user_tags: Mapped[list[str] | None] = mapped_column(JSONB, server_default='[]')

    # --- REMOVED ---: Old, insecure vote counters are gone.
    # upvotes: Mapped[int] = mapped_column(...)
    # downvotes: Mapped[int] = mapped_column(...)

    # Ranking-related columns (no change)
    final_score: Mapped[float | None] = mapped_column(Float, index=True)
    recency_component: Mapped[float | None] = mapped_column(Float)
    reputation_component: Mapped[float | None] = mapped_column(Float)
    popularity_component: Mapped[float | None] = mapped_column(Float)

    venue_tsv = Column(
        TSVECTOR,
        Computed(
            "to_tsvector('english', coalesce(venue_or_category, ''))",
            persisted=True
        )
    )

    # --- Relationships ---
    authors: Mapped[List["Author"]] = relationship(
        secondary=paper_author_association_table,
        back_populates="papers"
    )
    # --- ADDED ---: Relationship to the new vote tracking table.
    votes: Mapped[List["PaperVote"]] = relationship(
        back_populates="paper", cascade="all, delete-orphan"
    )


    __table_args__ = (
        Index('ix_papers_keywords_gin', 'keywords', postgresql_using='gin'),
        Index('ix_papers_user_tags_gin', 'user_tags', postgresql_using='gin'),
        Index('ix_papers_venue_tsv_gin', 'venue_tsv', postgresql_using='gin'),
    )

    @validates('year_or_date')
    def validate_year_or_date(self, key, value):
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            try:
                return datetime.strptime(value, '%Y-%m-%d').date()
            except ValueError:
                try:
                    return date(int(value), 1, 1)
                except (ValueError, TypeError):
                    return None
        return None


# --- ADDED: New model for tracking paper votes ---
class PaperVote(Base):
    """
    Tracks a user's vote on a specific Paper, preventing duplicate votes.
    This ensures a user can only upvote or downvote a paper once.
    """
    __tablename__ = "paper_votes"

    paper_id: Mapped[int] = mapped_column(ForeignKey("papers.id"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id"), primary_key=True)
    vote_value: Mapped[int] = mapped_column(
        Integer, nullable=False
    )  # 1 for upvote, -1 for downvote

    # --- Relationships ---
    paper: Mapped["Paper"] = relationship(back_populates="votes")
    user: Mapped["Profile"] = relationship()