# backend/model/bookmark.py

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, PrimaryKeyConstraint
from sqlalchemy.sql import func
from .database import Base

class UserPaperBookmark(Base):
    __tablename__ = "user_paper_bookmarks"

    user_id = Column(String(100), nullable=False)
    paper_id = Column(Integer, ForeignKey("papers.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        PrimaryKeyConstraint('user_id', 'paper_id'),
    )