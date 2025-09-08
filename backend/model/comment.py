# File: backend/model/comment.py

from sqlalchemy import Integer, Text, ForeignKey, DateTime, func, String
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base
from datetime import datetime

class Comment(Base):
    """Represents a single comment on a paper, linked to a Supabase user ID."""
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    
    # The paper this comment belongs to. Indexed for fast lookups.
    paper_id: Mapped[int] = mapped_column(ForeignKey("papers.id"), index=True, nullable=False)
    
    # --- The identifier for the author of the comment ---
    # This holds the user's unique ID provided by the Supabase JWT.
    # Indexed for future lookups (e.g., "show all comments by this user").
    author_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    
    # The content of the comment.
    body: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Timestamp for chronological sorting. Using server_default is best practice
    # as it uses the database's clock, which is more reliable.
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())