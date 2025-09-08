# File: backend/create_tables.py

import asyncio

from .model.database import Base, engine
from .model.paper import Paper
from .model.author import Author # <-- CRITICAL FIX: This was missing.
from .model.job_tracker import JobTracker
from .model.comment import Comment

async def create_all_tables():
    """
    Connects to the database and resets it according to the current models.

    *** WARNING ***
    This is a DESTRUCTIVE operation. It will completely WIPE ALL DATA in the
    tables it manages. This script is intended for initial setup and for use
    in DEVELOPMENT environments only. DO NOT run this on a production database.
    For production schema changes, use a migration tool like Alembic.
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
    print("Starting database reset process...")
    asyncio.run(create_all_tables())