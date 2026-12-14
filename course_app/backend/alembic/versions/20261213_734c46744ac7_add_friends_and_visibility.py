"""add friends and visibility

Revision ID: 734c46744ac7
Revises: f3b8c21d6a49
"""

import sqlalchemy as sa
from alembic import op

revision: str = "734c46744ac7"
down_revision: str | None = "f3b8c21d6a49"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "friendships",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("other_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "accepted",
                "blocked",
                name="friendship_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["other_id"],
            ["users.id"],
            name=op.f("fk_friendships_other_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_friendships_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "other_id", name=op.f("pk_friendships")),
    )
    op.create_index(
        op.f("ix_friendships_other_id"), "friendships", ["other_id"], unique=False
    )
    op.create_index(
        "uq_friendships_pair",
        "friendships",
        [
            sa.literal_column("least(user_id, other_id)"),
            sa.literal_column("greatest(user_id, other_id)"),
        ],
        unique=True,
    )
    op.add_column(
        "memberships",
        sa.Column(
            "visibility",
            sa.Enum(
                "private",
                "friends",
                "course",
                name="visibility",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="course",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("memberships", "visibility")
    op.drop_index("uq_friendships_pair", table_name="friendships")
    op.drop_index(op.f("ix_friendships_other_id"), table_name="friendships")
    op.drop_table("friendships")
