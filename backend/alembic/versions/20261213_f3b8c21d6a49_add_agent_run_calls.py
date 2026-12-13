"""record the tokens of each call to Claude

Revision ID: f3b8c21d6a49
Revises: e5a19c3d7b20
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f3b8c21d6a49"
down_revision: str | None = "e5a19c3d7b20"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column(
        "agent_runs",
        sa.Column(
            "calls",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("agent_runs", "calls")
