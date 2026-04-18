"""Expand shop categories with home decor and shoes."""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0020_shop_new_categories"
down_revision: Union[str, None] = "0019_shop_items"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE items DROP CONSTRAINT IF EXISTS item_category;")
    op.execute("ALTER TABLE items DROP CONSTRAINT IF EXISTS ck_items_category;")
    op.execute(
        """
        ALTER TABLE items
        ADD CONSTRAINT ck_items_category
        CHECK (
            category IN (
                'hat',
                'face_accessory',
                'neck_accessory',
                'body_accessory',
                'background',
                'home_decor',
                'shoes'
            )
        );
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE items DROP CONSTRAINT IF EXISTS ck_items_category;")
    op.execute(
        """
        ALTER TABLE items
        ADD CONSTRAINT item_category
        CHECK (
            category IN (
                'hat',
                'face_accessory',
                'neck_accessory',
                'body_accessory',
                'background'
            )
        );
        """
    )
