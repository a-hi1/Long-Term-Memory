"""Add data constraints, optimize indexes, and add vector index

Revision ID: 000000000002
Revises: 000000000001
Create Date: 2024-05-26 00:00:01.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '000000000002'
down_revision: Union[str, None] = '000000000001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Step 1: Drop redundant indexes from initial migration
    op.drop_index('idx_memories_user_type_status', table_name='memories')
    op.drop_index('idx_memories_importance', table_name='memories')
    op.drop_index('idx_memories_last_used', table_name='memories')
    op.drop_index('idx_memories_category', table_name='memories')
    op.drop_index('idx_memories_created_at', table_name='memories')
    op.drop_index('ix_memories_user_id', table_name='memories')
    op.drop_index('ix_memories_memory_type', table_name='memories')
    op.drop_index('ix_memories_category', table_name='memories')
    op.drop_index('ix_memories_importance', table_name='memories')
    op.drop_index('ix_memories_status', table_name='memories')
    op.drop_index('ix_memories_created_at', table_name='memories')
    
    # Step 2: Add data validation constraints
    op.create_check_constraint(
        'chk_importance_range',
        'memories',
        'importance >= 0 AND importance <= 1'
    )
    op.create_check_constraint(
        'chk_confidence_range',
        'memories',
        'confidence >= 0 AND confidence <= 1'
    )
    op.create_check_constraint(
        'chk_decay_score_range',
        'memories',
        'decay_score >= 0 AND decay_score <= 1'
    )
    op.create_check_constraint(
        'chk_usage_count_positive',
        'memories',
        'usage_count >= 0'
    )
    
    # Step 3: Add new optimized composite indexes
    op.create_index(
        'idx_memories_user_status',
        'memories',
        ['user_id', 'status']
    )
    op.create_index(
        'idx_memories_user_importance',
        'memories',
        ['user_id', 'status', 'importance', 'created_at']
    )
    op.create_index(
        'idx_memories_user_lastused',
        'memories',
        ['user_id', 'status', 'last_used_at', 'created_at']
    )
    op.create_index(
        'idx_memories_user_type',
        'memories',
        ['user_id', 'status', 'memory_type']
    )
    op.create_index(
        'idx_memories_user_category',
        'memories',
        ['user_id', 'status', 'category']
    )
    
    # Step 4: Add partial index for active/pinned memories
    op.execute("""
        CREATE INDEX idx_memories_active_pinned 
        ON memories (user_id, importance, last_used_at)
        WHERE status IN ('ACTIVE', 'PINNED')
    """)
    
    # Step 5: Add HNSW vector index for cosine similarity search
    # Note: Requires pgvector extension to be installed
    op.execute("""
        CREATE INDEX idx_memories_embedding 
        ON memories 
        USING hnsw (embedding vector_cosine_ops)
    """)


def downgrade() -> None:
    # Step 1: Drop all new indexes
    op.drop_index('idx_memories_embedding', table_name='memories')
    op.execute('DROP INDEX IF EXISTS idx_memories_active_pinned')
    op.drop_index('idx_memories_user_status', table_name='memories')
    op.drop_index('idx_memories_user_importance', table_name='memories')
    op.drop_index('idx_memories_user_lastused', table_name='memories')
    op.drop_index('idx_memories_user_type', table_name='memories')
    op.drop_index('idx_memories_user_category', table_name='memories')
    
    # Step 2: Drop constraints
    op.drop_constraint('chk_importance_range', 'memories', type_='check')
    op.drop_constraint('chk_confidence_range', 'memories', type_='check')
    op.drop_constraint('chk_decay_score_range', 'memories', type_='check')
    op.drop_constraint('chk_usage_count_positive', 'memories', type_='check')
    
    # Step 3: Recreate original indexes (for compatibility)
    op.create_index('ix_memories_created_at', 'memories', ['created_at'])
    op.create_index('ix_memories_status', 'memories', ['status'])
    op.create_index('ix_memories_importance', 'memories', ['importance'])
    op.create_index('ix_memories_category', 'memories', ['category'])
    op.create_index('ix_memories_memory_type', 'memories', ['memory_type'])
    op.create_index('ix_memories_user_id', 'memories', ['user_id'])
    op.create_index('idx_memories_created_at', 'memories', ['user_id', 'created_at', 'status'])
    op.create_index('idx_memories_category', 'memories', ['user_id', 'category', 'status'])
    op.create_index('idx_memories_last_used', 'memories', ['user_id', 'last_used_at', 'status'])
    op.create_index('idx_memories_importance', 'memories', ['user_id', 'importance', 'status'])
    op.create_index('idx_memories_user_type_status', 'memories', ['user_id', 'memory_type', 'status'])
