"""Add student XP and task reward tracking for gamification."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0016_student_gamification"
down_revision: Union[str, None] = "0015_teacher_review"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("xp_total", sa.Integer(), nullable=False, server_default="0"))

    op.create_table(
        "student_task_rewards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("xp_awarded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["lesson_steps.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "task_id", name="uq_student_task_reward_user_task"),
    )
    op.create_index(op.f("ix_student_task_rewards_id"), "student_task_rewards", ["id"], unique=False)
    op.create_index(op.f("ix_student_task_rewards_task_id"), "student_task_rewards", ["task_id"], unique=False)
    op.create_index(op.f("ix_student_task_rewards_user_id"), "student_task_rewards", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_student_task_rewards_user_id"), table_name="student_task_rewards")
    op.drop_index(op.f("ix_student_task_rewards_task_id"), table_name="student_task_rewards")
    op.drop_index(op.f("ix_student_task_rewards_id"), table_name="student_task_rewards")
    op.drop_table("student_task_rewards")

    op.drop_column("users", "xp_total")
