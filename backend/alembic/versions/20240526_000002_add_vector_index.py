"""Add HNSW vector index for memory embeddings

Revision ID: 000000000002
Revises: 000000000001
Create Date: 2024-05-26 00:00:02.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = '000000000002'
down_revision: Union[str, None] = '000000000001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add HNSW vector index for cosine similarity search
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_memories_embedding 
        ON memories 
        USING hnsw (embedding vector_cosine_ops)
    """)
    
    # Add partial index to filter out NULL embeddings
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_memories_embedding_not_null 
        ON memories (user_id, status, importance) 
        WHERE embedding IS NOT NULL
    """)


def downgrade() -> None:
    op.execute('DROP INDEX IF EXISTS idx_memories_embedding')
    op.execute('DROP INDEX IF EXISTS idx_memories_embedding_not_null')
