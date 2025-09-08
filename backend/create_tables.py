"""
A script for development to reset the database schema on Supabase.

*** IMPORTANT ***
This script will fail with a timeout if any other application (like your
FastAPI server or a database GUI) is connected to the database.

You MUST manually shut down all other connections before running this script.

For a more reliable workflow, consider using the Supabase CLI: `supabase db reset`
"""
import asyncio

# --- Core Database Imports ---
from .model.database import Base, engine

# --- Model Imports ---
# By importing each model here, we ensure that SQLAlchemy's Base.metadata
# is aware of them when we call create_all.
from .model.paper import Paper
from .model.author import Author
from .model.job_tracker import JobTracker
from .model.comment import Comment
from .model.bookmark import UserPaperBookmark


async def create_all_tables():
    """
    Connects to the database and resets it according to the current models.

    *** WARNING ***
    This is a DESTRUCTIVE operation. It will completely WIPE ALL DATA in the
    tables it manages. This script is intended for initial setup and for use
    in DEVELOPMENT environments only. DO NOT run this on a production database.
    """
    print("Connecting to the database...")
    async with engine.begin() as conn:
        print("--> Dropping all existing tables...")
        # Drop all tables associated with the Base metadata
        await conn.run_sync(Base.metadata.drop_all)
        print("--> Skadoosh. All tables dropped successfully.")

        print("--> Creating all tables from scratch...")
        # This will inspect all imported models that inherit from Base
        # and create the corresponding tables in the database.
        await conn.run_sync(Base.metadata.create_all)
        print("--> Cranky Croak Croak. All tables re-created successfully.")

    # It's good practice to dispose of the engine when the script is done.
    await engine.dispose()
    print("\nDatabase reset complete. Engine connection pool disposed.")


if __name__ == "__main__":
    # This allows you to run the script directly from the command line.
    # From the project root, you would run: `python -m backend.create_tables`
    print("Starting database reset process...")
    print("!!! ENSURE NO OTHER SERVICES ARE CONNECTED TO THE DATABASE !!!")
    asyncio.run(create_all_tables())