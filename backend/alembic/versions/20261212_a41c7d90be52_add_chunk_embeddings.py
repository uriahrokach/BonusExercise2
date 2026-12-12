"""add chunk embeddings

Revision ID: a41c7d90be52
Revises: 277e5f02e191
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "a41c7d90be52"
down_revision: str | None = "277e5f02e191"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column("chunks", sa.Column("embedding", Vector(1024), nullable=False))


def downgrade() -> None:
    op.drop_column("chunks", "embedding")
    op.execute("DROP EXTENSION vector")
