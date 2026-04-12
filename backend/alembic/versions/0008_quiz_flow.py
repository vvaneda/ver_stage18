"""Add lesson quizzes and quiz attempts."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0008_quiz_flow"
down_revision: Union[str, None] = "0007_lesson_media_progress"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "lesson_progress",
        sa.Column("completed_quizzes_count", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_table(
        "lesson_quizzes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("hint", sa.Text(), nullable=True),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lesson_quizzes_id"), "lesson_quizzes", ["id"], unique=False)
    op.create_index(op.f("ix_lesson_quizzes_lesson_id"), "lesson_quizzes", ["lesson_id"], unique=False)

    op.create_table(
        "lesson_quiz_options",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("quiz_id", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["quiz_id"], ["lesson_quizzes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_lesson_quiz_options_id"), "lesson_quiz_options", ["id"], unique=False)
    op.create_index(op.f("ix_lesson_quiz_options_quiz_id"), "lesson_quiz_options", ["quiz_id"], unique=False)

    op.create_table(
        "lesson_quiz_attempts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("quiz_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("selected_option_id", sa.Integer(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["quiz_id"], ["lesson_quizzes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["selected_option_id"], ["lesson_quiz_options.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("quiz_id", "student_id", "attempt_number", name="uq_quiz_student_attempt_number"),
    )
    op.create_index(op.f("ix_lesson_quiz_attempts_id"), "lesson_quiz_attempts", ["id"], unique=False)
    op.create_index(op.f("ix_lesson_quiz_attempts_lesson_id"), "lesson_quiz_attempts", ["lesson_id"], unique=False)
    op.create_index(op.f("ix_lesson_quiz_attempts_quiz_id"), "lesson_quiz_attempts", ["quiz_id"], unique=False)
    op.create_index(op.f("ix_lesson_quiz_attempts_selected_option_id"), "lesson_quiz_attempts", ["selected_option_id"], unique=False)
    op.create_index(op.f("ix_lesson_quiz_attempts_student_id"), "lesson_quiz_attempts", ["student_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_lesson_quiz_attempts_student_id"), table_name="lesson_quiz_attempts")
    op.drop_index(op.f("ix_lesson_quiz_attempts_selected_option_id"), table_name="lesson_quiz_attempts")
    op.drop_index(op.f("ix_lesson_quiz_attempts_quiz_id"), table_name="lesson_quiz_attempts")
    op.drop_index(op.f("ix_lesson_quiz_attempts_lesson_id"), table_name="lesson_quiz_attempts")
    op.drop_index(op.f("ix_lesson_quiz_attempts_id"), table_name="lesson_quiz_attempts")
    op.drop_table("lesson_quiz_attempts")

    op.drop_index(op.f("ix_lesson_quiz_options_quiz_id"), table_name="lesson_quiz_options")
    op.drop_index(op.f("ix_lesson_quiz_options_id"), table_name="lesson_quiz_options")
    op.drop_table("lesson_quiz_options")

    op.drop_index(op.f("ix_lesson_quizzes_lesson_id"), table_name="lesson_quizzes")
    op.drop_index(op.f("ix_lesson_quizzes_id"), table_name="lesson_quizzes")
    op.drop_table("lesson_quizzes")

    op.drop_column("lesson_progress", "completed_quizzes_count")
