"""Add quiz reward tracking for student XP."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0017_quiz_xp_rewards"
down_revision: Union[str, None] = "0016_student_gamification"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "student_quiz_rewards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("quiz_id", sa.Integer(), nullable=False),
        sa.Column("xp_awarded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["quiz_id"], ["lesson_quizzes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "quiz_id", name="uq_student_quiz_reward_user_quiz"),
    )
    op.create_index(op.f("ix_student_quiz_rewards_id"), "student_quiz_rewards", ["id"], unique=False)
    op.create_index(op.f("ix_student_quiz_rewards_quiz_id"), "student_quiz_rewards", ["quiz_id"], unique=False)
    op.create_index(op.f("ix_student_quiz_rewards_user_id"), "student_quiz_rewards", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_student_quiz_rewards_user_id"), table_name="student_quiz_rewards")
    op.drop_index(op.f("ix_student_quiz_rewards_quiz_id"), table_name="student_quiz_rewards")
    op.drop_index(op.f("ix_student_quiz_rewards_id"), table_name="student_quiz_rewards")
    op.drop_table("student_quiz_rewards")
