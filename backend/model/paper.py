# File: backend/model/paper.py

from sqlalchemy import (
    String, Integer, Text, Float, Date, Index, Column, Computed
)
from sqlalchemy.orm import Mapped, mapped_column, validates, relationship
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from typing import List, Dict, TYPE_CHECKING
from .database import Base
from datetime import date, datetime

if TYPE_CHECKING:
    from .author import Author

from .author import paper_author_association_table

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
    upvotes: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    downvotes: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    
    final_score: Mapped[float | None] = mapped_column(Float, index=True)
    recency_component: Mapped[float | None] = mapped_column(Float)
    reputation_component: Mapped[float | None] = mapped_column(Float)
    popularity_component: Mapped[float | None] = mapped_column(Float)
    
    # --- CORRECTED COLUMN DEFINITION ---
    # Use a "Computed" (or "Generated") column. This tells the database to
    # always calculate this column's value from other columns in the same row.
    # It's the correct way to handle a default that depends on another column.
    venue_tsv = Column(
        TSVECTOR,
        Computed(
            "to_tsvector('english', coalesce(venue_or_category, ''))",
            persisted=True
        )
    )

    authors: Mapped[List["Author"]] = relationship(
        secondary=paper_author_association_table,
        back_populates="papers"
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