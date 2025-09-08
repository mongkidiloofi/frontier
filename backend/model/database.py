# File: backend/model/database.py
import os
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from pathlib import Path

class Base(DeclarativeBase):
    pass

# This logic explicitly finds the project's root directory and loads the .env
# file from there. This is the most reliable method.
PROJECT_ROOT = Path(__file__).parent.parent.parent
DOTENV_PATH = PROJECT_ROOT / ".env"
load_dotenv(dotenv_path=DOTENV_PATH)

DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")

db_credentials = [DB_USER, DB_PASSWORD, DB_HOST, DB_PORT, DB_NAME]
if not all(db_credentials):
    raise ValueError(f"One or more DB variables are not set. Ensure .env exists at {DOTENV_PATH}")

DATABASE_URL = f"postgresql+asyncpg://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_async_engine(DATABASE_URL)

SessionMaker = async_sessionmaker(engine, expire_on_commit=False)