#!/usr/bin/env python3
"""Database initialization script

This script initializes the database by:
1. Creating the pgvector extension
2. Running all Alembic migrations
3. (Optional) Seeding with sample data
"""
import asyncio
import sys
from pathlib import Path

# Add the project root to the path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.database import engine, Base, init_vector_extension, AsyncSessionLocal
from app.config import get_settings


async def init_database() -> None:
    """Initialize the database schema."""
    print("Initializing database...")
    
    settings = get_settings()
    print(f"Using database URL: {settings.DATABASE_URL.split('@')[1].split('/')[0]}/...")
    
    # Step 1: Create pgvector extension
    print("\nStep 1: Creating pgvector extension...")
    await init_vector_extension()
    print("✓ pgvector extension initialized")
    
    # Step 2: Create all tables (alternative to Alembic for development
    print("\nStep 2: Creating tables using SQLAlchemy...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✓ All tables created successfully")
    
    print("\n✅ Database initialization complete!")


async def reset_database() -> None:
    """WARNING: Drops all tables and recreates them. Only use in development!"""
    import warnings
    warnings.warn(
        "This will drop all data! Are you sure you want to continue? (y/N)",
        UserWarning
    )
    confirm = input()
    if confirm.lower() != 'y':
        print("Aborted.")
        return
    
    print("\n⚠️  Dropping all tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    print("✓ All tables dropped")
    
    await init_database()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "reset":
        asyncio.run(reset_database())
    else:
        asyncio.run(init_database())
