"""Add groups entity and student membership."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0004_groups_membership"
down_revision: Union[str, None] = "0003_add_profile_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "groups",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("join_code", sa.String(length=16), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["teacher_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("join_code"),
    )
    op.create_index("ix_groups_id", "groups", ["id"], unique=False)
    op.create_index("ix_groups_join_code", "groups", ["join_code"], unique=True)
    op.create_index("ix_groups_teacher_id", "groups", ["teacher_id"], unique=False)

    op.add_column("users", sa.Column("group_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_users_group_id_groups", "users", "groups", ["group_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_users_group_id", "users", ["group_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_users_group_id", table_name="users")
    op.drop_constraint("fk_users_group_id_groups", "users", type_="foreignkey")
    op.drop_column("users", "group_id")

    op.drop_index("ix_groups_teacher_id", table_name="groups")
    op.drop_index("ix_groups_join_code", table_name="groups")
    op.drop_index("ix_groups_id", table_name="groups")
    op.drop_table("groups")
