from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum as SqlEnum, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class ItemCategory(str, Enum):
    HAT = "hat"
    FACE_ACCESSORY = "face_accessory"
    NECK_ACCESSORY = "neck_accessory"
    BODY_ACCESSORY = "body_accessory"
    BACKGROUND = "background"
    HOME_DECOR = "home_decor"
    SHOES = "shoes"


class XpTransactionType(str, Enum):
    EARN = "earn"
    SPEND = "spend"


class XpTransactionSource(str, Enum):
    CONTENT_STEP = "content_step"
    QUIZ = "quiz"
    SCRATCH = "scratch"
    SHOP_PURCHASE = "shop_purchase"


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[ItemCategory] = mapped_column(
        SqlEnum(
            ItemCategory,
            name="item_category",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
        ),
        nullable=False,
    )
    price_xp: Mapped[int] = mapped_column(Integer, nullable=False)
    asset_key: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    owners: Mapped[list["UserItem"]] = relationship(
        "UserItem",
        back_populates="item",
        cascade="all, delete-orphan",
    )


class UserItem(Base):
    __tablename__ = "user_items"
    __table_args__ = (UniqueConstraint("user_id", "item_id", name="uq_user_items_user_item"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True)
    purchased_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    is_equipped: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    item: Mapped[Item] = relationship("Item", back_populates="owners")
    user: Mapped["User"] = relationship("User", back_populates="items")


class XpTransaction(Base):
    __tablename__ = "xp_transactions"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_xp_tx_user_idempotency"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    tx_type: Mapped[XpTransactionType] = mapped_column(
        SqlEnum(
            XpTransactionType,
            name="xp_transaction_type",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
        ),
        nullable=False,
    )
    source: Mapped[XpTransactionSource] = mapped_column(
        SqlEnum(
            XpTransactionSource,
            name="xp_transaction_source",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
        ),
        nullable=False,
    )
    amount_xp: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(180), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="xp_transactions")
