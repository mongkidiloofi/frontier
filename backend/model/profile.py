import enum
import uuid

from sqlalchemy import Column, Enum, String
from sqlalchemy.dialects.postgresql import UUID

# Assuming you have a declarative base from database.py
from .database import Base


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

    This table stores application-specific user data that is not handled by
    Supabase Auth, such as account type and username for anonymous users.
    """
    __tablename__ = "profiles"

    # This ID is a foreign key to supabase.auth.users.id.
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # The type of account, determining how the user is represented in the app.
    account_type = Column(Enum(AccountType), nullable=False)

    # A unique username, primarily used for 'anonymous' and 'semi_anonymous'
    # accounts. It is optional for 'public' accounts but can be set.
    username = Column(String, unique=True, nullable=True)

    # The user's full name, typically provided by an OAuth provider or
    # set by the user themselves. Primarily for 'public' accounts.
    full_name = Column(String, nullable=True)

    # --- ORCID-related columns have been removed ---
    # is_orcid_verified
    # orcid_id