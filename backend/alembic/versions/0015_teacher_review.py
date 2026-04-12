"""Add teacher review fields and needs_review submission result."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0015_teacher_review"
down_revision: Union[str, None] = "0014_scratch_submissions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE scratch_submission_result ADD VALUE IF NOT EXISTS 'needs_review'")

    op.add_column("scratch_submissions", sa.Column("score", sa.Integer(), nullable=True))
    op.add_column("scratch_submissions", sa.Column("reviewed_by_id", sa.Integer(), nullable=True))
    op.add_column("scratch_submissions", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(op.f("ix_scratch_submissions_reviewed_by_id"), "scratch_submissions", ["reviewed_by_id"], unique=False)
    op.create_foreign_key(
        "fk_scratch_submissions_reviewed_by_id_users",
        "scratch_submissions",
        "users",
        ["reviewed_by_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_scratch_submissions_reviewed_by_id_users", "scratch_submissions", type_="foreignkey")
    op.drop_index(op.f("ix_scratch_submissions_reviewed_by_id"), table_name="scratch_submissions")
    op.drop_column("scratch_submissions", "reviewed_at")
    op.drop_column("scratch_submissions", "reviewed_by_id")
    op.drop_column("scratch_submissions", "score")
