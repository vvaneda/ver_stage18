"""Add persistent level and current_xp fields for per-level XP economy."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0021_level_current_xp"
down_revision: Union[str, None] = "0020_shop_new_categories"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("level", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("users", sa.Column("current_xp", sa.Integer(), nullable=False, server_default="0"))

    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            """
            SELECT
                u.id AS user_id,
                GREATEST(u.xp_total - COALESCE(s.spent_xp, 0), 0) AS effective_xp
            FROM users u
            LEFT JOIN (
                SELECT user_id, COALESCE(SUM(amount_xp), 0) AS spent_xp
                FROM xp_transactions
                WHERE tx_type = 'spend'
                GROUP BY user_id
            ) s ON s.user_id = u.id
            """
        )
    ).mappings().all()

    def required_for_level(level: int) -> int:
        return 100 + (level - 1) * 50

    for row in rows:
        effective = int(row["effective_xp"] or 0)
        level = 1
        remaining = effective

        while level < 10:
            required = required_for_level(level)
            if remaining < required:
                break
            remaining -= required
            level += 1

        required_now = required_for_level(level)
        current = required_now if level >= 10 else max(0, min(remaining, required_now))

        bind.execute(
            sa.text("UPDATE users SET level = :level, current_xp = :current_xp WHERE id = :user_id"),
            {"level": level, "current_xp": current, "user_id": int(row["user_id"])},
        )


def downgrade() -> None:
    op.drop_column("users", "current_xp")
    op.drop_column("users", "level")
