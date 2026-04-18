"""Add group leaderboard tables."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0023_group_leaderboards"
down_revision: Union[str, None] = "0022_engagement_analytics"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "leaderboards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("group_id", sa.Integer(), nullable=False),
        sa.Column("last_calculated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["group_id"], ["groups.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("group_id", name="uq_leaderboard_group"),
    )
    op.create_index(op.f("ix_leaderboards_id"), "leaderboards", ["id"], unique=False)
    op.create_index(op.f("ix_leaderboards_group_id"), "leaderboards", ["group_id"], unique=False)
    op.create_index(op.f("ix_leaderboards_last_calculated_at"), "leaderboards", ["last_calculated_at"], unique=False)

    op.create_table(
        "leaderboard_entries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("leaderboard_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Numeric(precision=8, scale=6), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.ForeignKeyConstraint(["leaderboard_id"], ["leaderboards.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("leaderboard_id", "user_id", name="uq_leaderboard_entry_user"),
    )
    op.create_index(op.f("ix_leaderboard_entries_id"), "leaderboard_entries", ["id"], unique=False)
    op.create_index(op.f("ix_leaderboard_entries_leaderboard_id"), "leaderboard_entries", ["leaderboard_id"], unique=False)
    op.create_index(op.f("ix_leaderboard_entries_user_id"), "leaderboard_entries", ["user_id"], unique=False)
    op.create_index(op.f("ix_leaderboard_entries_rank"), "leaderboard_entries", ["rank"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_leaderboard_entries_rank"), table_name="leaderboard_entries")
    op.drop_index(op.f("ix_leaderboard_entries_user_id"), table_name="leaderboard_entries")
    op.drop_index(op.f("ix_leaderboard_entries_leaderboard_id"), table_name="leaderboard_entries")
    op.drop_index(op.f("ix_leaderboard_entries_id"), table_name="leaderboard_entries")
    op.drop_table("leaderboard_entries")

    op.drop_index(op.f("ix_leaderboards_last_calculated_at"), table_name="leaderboards")
    op.drop_index(op.f("ix_leaderboards_group_id"), table_name="leaderboards")
    op.drop_index(op.f("ix_leaderboards_id"), table_name="leaderboards")
    op.drop_table("leaderboards")
