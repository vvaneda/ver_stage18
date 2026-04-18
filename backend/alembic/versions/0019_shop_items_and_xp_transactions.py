"""Add shop items, inventory, and XP transactions."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0019_shop_items"
down_revision: Union[str, None] = "0018_badges_and_streak"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    item_category = sa.Enum(
        "hat",
        "face_accessory",
        "neck_accessory",
        "body_accessory",
        "background",
        name="item_category",
        native_enum=False,
    )
    xp_tx_type = sa.Enum("earn", "spend", name="xp_transaction_type", native_enum=False)
    xp_tx_source = sa.Enum(
        "content_step",
        "quiz",
        "scratch",
        "shop_purchase",
        name="xp_transaction_source",
        native_enum=False,
    )

    op.create_table(
        "items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", item_category, nullable=False),
        sa.Column("price_xp", sa.Integer(), nullable=False),
        sa.Column("asset_key", sa.String(length=120), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index(op.f("ix_items_id"), "items", ["id"], unique=False)
    op.create_index(op.f("ix_items_code"), "items", ["code"], unique=True)

    op.create_table(
        "user_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("purchased_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("is_equipped", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "item_id", name="uq_user_items_user_item"),
    )
    op.create_index(op.f("ix_user_items_id"), "user_items", ["id"], unique=False)
    op.create_index(op.f("ix_user_items_user_id"), "user_items", ["user_id"], unique=False)
    op.create_index(op.f("ix_user_items_item_id"), "user_items", ["item_id"], unique=False)

    op.create_table(
        "xp_transactions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("tx_type", xp_tx_type, nullable=False),
        sa.Column("source", xp_tx_source, nullable=False),
        sa.Column("amount_xp", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("idempotency_key", sa.String(length=180), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "idempotency_key", name="uq_xp_tx_user_idempotency"),
    )
    op.create_index(op.f("ix_xp_transactions_id"), "xp_transactions", ["id"], unique=False)
    op.create_index(op.f("ix_xp_transactions_user_id"), "xp_transactions", ["user_id"], unique=False)

    items_table = sa.table(
        "items",
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("category", item_category),
        sa.column("price_xp", sa.Integer),
        sa.column("asset_key", sa.String),
        sa.column("is_active", sa.Boolean),
        sa.column("sort_order", sa.Integer),
    )
    op.bulk_insert(
        items_table,
        [
            {
                "code": "background_sunny_class",
                "name": "Солнечный класс",
                "description": "Яркий фон для твоего котика Scratch.",
                "category": "background",
                "price_xp": 15,
                "asset_key": "background_sunny_class",
                "is_active": True,
                "sort_order": 10,
            },
            {
                "code": "hat_starter_cap",
                "name": "Стартовая кепка",
                "description": "Первая кепка для юного программиста.",
                "category": "hat",
                "price_xp": 20,
                "asset_key": "hat_starter_cap",
                "is_active": True,
                "sort_order": 20,
            },
            {
                "code": "face_coder_glasses",
                "name": "Очки кодера",
                "description": "В них проще читать сложные блоки.",
                "category": "face_accessory",
                "price_xp": 25,
                "asset_key": "face_coder_glasses",
                "is_active": True,
                "sort_order": 30,
            },
            {
                "code": "neck_red_scarf",
                "name": "Красный шарф",
                "description": "Уютный шарф для вечерних проектов.",
                "category": "neck_accessory",
                "price_xp": 30,
                "asset_key": "neck_red_scarf",
                "is_active": True,
                "sort_order": 40,
            },
            {
                "code": "body_hero_cape",
                "name": "Плащ героя",
                "description": "С этим плащом ты звезда Scratch.",
                "category": "body_accessory",
                "price_xp": 40,
                "asset_key": "body_hero_cape",
                "is_active": True,
                "sort_order": 50,
            },
            {
                "code": "face_star_mask",
                "name": "Звездная маска",
                "description": "Секретный стиль для крутого котика.",
                "category": "face_accessory",
                "price_xp": 45,
                "asset_key": "face_star_mask",
                "is_active": True,
                "sort_order": 60,
            },
            {
                "code": "background_space_lab",
                "name": "Космолаборатория",
                "description": "Фон для экспериментов в открытом космосе.",
                "category": "background",
                "price_xp": 55,
                "asset_key": "background_space_lab",
                "is_active": True,
                "sort_order": 70,
            },
            {
                "code": "hat_party_crown",
                "name": "Праздничная корона",
                "description": "Корона для победителя квизов.",
                "category": "hat",
                "price_xp": 60,
                "asset_key": "hat_party_crown",
                "is_active": True,
                "sort_order": 80,
            },
            {
                "code": "neck_golden_medal",
                "name": "Золотая медаль",
                "description": "Награда за настойчивость и практику.",
                "category": "neck_accessory",
                "price_xp": 70,
                "asset_key": "neck_golden_medal",
                "is_active": True,
                "sort_order": 90,
            },
            {
                "code": "body_robot_armor",
                "name": "Робо-броня",
                "description": "Продвинутый костюм для мастеров Scratch.",
                "category": "body_accessory",
                "price_xp": 80,
                "asset_key": "body_robot_armor",
                "is_active": True,
                "sort_order": 100,
            },
        ],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_xp_transactions_user_id"), table_name="xp_transactions")
    op.drop_index(op.f("ix_xp_transactions_id"), table_name="xp_transactions")
    op.drop_table("xp_transactions")

    op.drop_index(op.f("ix_user_items_item_id"), table_name="user_items")
    op.drop_index(op.f("ix_user_items_user_id"), table_name="user_items")
    op.drop_index(op.f("ix_user_items_id"), table_name="user_items")
    op.drop_table("user_items")

    op.drop_index(op.f("ix_items_code"), table_name="items")
    op.drop_index(op.f("ix_items_id"), table_name="items")
    op.drop_table("items")
