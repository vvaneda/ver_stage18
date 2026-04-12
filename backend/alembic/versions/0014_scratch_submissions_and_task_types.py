"""Add scratch task types and submissions for hybrid verification."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "0014_scratch_submissions"
down_revision: Union[str, None] = "0013_group_course_banner"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    scratch_task_type = postgresql.ENUM(
        "scratch_structural",
        "scratch_creative",
        name="scratch_task_type",
    )
    scratch_submission_status = postgresql.ENUM(
        "draft",
        "submitted",
        "checked",
        name="scratch_submission_status",
    )
    scratch_submission_result = postgresql.ENUM(
        "pass",
        "fail",
        name="scratch_submission_result",
    )

    scratch_task_type.create(bind, checkfirst=True)
    scratch_submission_status.create(bind, checkfirst=True)
    scratch_submission_result.create(bind, checkfirst=True)

    op.add_column(
        "lesson_steps",
        sa.Column(
            "scratch_task_type",
            postgresql.ENUM(
                "scratch_structural",
                "scratch_creative",
                name="scratch_task_type",
                create_type=False,
            ),
            nullable=True,
        ),
    )
    op.add_column("lesson_steps", sa.Column("scratch_rules", sa.JSON(), nullable=True))

    op.create_table(
        "scratch_submissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("project_data", sa.JSON(), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(
                "draft",
                "submitted",
                "checked",
                name="scratch_submission_status",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "result",
            postgresql.ENUM(
                "pass",
                "fail",
                name="scratch_submission_result",
                create_type=False,
            ),
            nullable=True,
        ),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["lesson_steps.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_scratch_submissions_id"), "scratch_submissions", ["id"], unique=False)
    op.create_index(op.f("ix_scratch_submissions_task_id"), "scratch_submissions", ["task_id"], unique=False)
    op.create_index(op.f("ix_scratch_submissions_user_id"), "scratch_submissions", ["user_id"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()

    scratch_task_type = postgresql.ENUM(
        "scratch_structural",
        "scratch_creative",
        name="scratch_task_type",
    )
    scratch_submission_status = postgresql.ENUM(
        "draft",
        "submitted",
        "checked",
        name="scratch_submission_status",
    )
    scratch_submission_result = postgresql.ENUM(
        "pass",
        "fail",
        name="scratch_submission_result",
    )

    op.drop_index(op.f("ix_scratch_submissions_user_id"), table_name="scratch_submissions")
    op.drop_index(op.f("ix_scratch_submissions_task_id"), table_name="scratch_submissions")
    op.drop_index(op.f("ix_scratch_submissions_id"), table_name="scratch_submissions")
    op.drop_table("scratch_submissions")

    op.drop_column("lesson_steps", "scratch_rules")
    op.drop_column("lesson_steps", "scratch_task_type")

    scratch_submission_result.drop(bind, checkfirst=True)
    scratch_submission_status.drop(bind, checkfirst=True)
    scratch_task_type.drop(bind, checkfirst=True)
