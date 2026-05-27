from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy import text
from .config import get_settings

settings = get_settings()

# 判断是不是 SQLite
is_sqlite = settings.DATABASE_URL.startswith("sqlite")

if is_sqlite:
    from sqlalchemy import String
else:
    from pgvector.sqlalchemy import Vector

engine_args = {
    "echo": settings.DB_ECHO,
    "pool_pre_ping": True,
}

if not is_sqlite:
    engine_args.update({
        "pool_size": settings.DB_POOL_SIZE,
        "max_overflow": settings.DB_MAX_OVERFLOW,
        "pool_timeout": settings.DB_POOL_TIMEOUT,
        "pool_recycle": settings.DB_POOL_RECYCLE,
    })

engine = create_async_engine(settings.DATABASE_URL, **engine_args)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

Base = declarative_base()


async def init_vector_extension():
    """Initialize pgvector extension in the database if using PostgreSQL."""
    if is_sqlite:
        return
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.commit()


async def get_db():
    """Dependency to get a database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
