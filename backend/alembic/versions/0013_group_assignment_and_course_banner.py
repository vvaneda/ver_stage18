"""Add group assigned course and course banner."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0013_group_course_banner"
down_revision: Union[str, None] = "0012_scratch_step_binding"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("courses", sa.Column("banner_url", sa.String(length=2048), nullable=True))
    op.add_column("groups", sa.Column("assigned_course_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_groups_assigned_course_id"), "groups", ["assigned_course_id"], unique=False)
    op.create_foreign_key(
        "fk_groups_assigned_course_id_courses",
        "groups",
        "courses",
        ["assigned_course_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_groups_assigned_course_id_courses", "groups", type_="foreignkey")
    op.drop_index(op.f("ix_groups_assigned_course_id"), table_name="groups")
    op.drop_column("groups", "assigned_course_id")
    op.drop_column("courses", "banner_url")
