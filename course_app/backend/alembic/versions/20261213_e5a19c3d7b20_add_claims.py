"""let learners say a rejected answer was right

Revision ID: e5a19c3d7b20
Revises: d90b2f47ce16
"""

import sqlalchemy as sa
from alembic import op

revision: str = "e5a19c3d7b20"
down_revision: str | None = "d90b2f47ce16"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "claims",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id"],
            ["attempts.id"],
            name=op.f("fk_claims_attempt_id_attempts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_claims")),
        sa.UniqueConstraint("attempt_id", name=op.f("uq_claims_attempt_id")),
    )


def downgrade() -> None:
    op.drop_table("claims")
