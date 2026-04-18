from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.shop import XpTransaction, XpTransactionSource, XpTransactionType
from app.models.user import User
from app.services.xp_constants import MAX_LEVEL, xp_required_for_level, xp_spent_for_completed_levels



@dataclass(frozen=True)
class XpWallet:
    earned_xp: int
    spent_xp: int
    available_xp: int
    effective_xp: int


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(value, high))


def spent_xp_for_user(db: Session, user: User) -> int:
    spent_by_shop = db.scalar(
        select(func.sum(XpTransaction.amount_xp)).where(
            XpTransaction.user_id == user.id,
            XpTransaction.tx_type == XpTransactionType.SPEND,
        )
    )
    level_spent = xp_spent_for_completed_levels(int(user.level or 1))
    return max(0, int(spent_by_shop or 0) + level_spent)


def wallet_for_user(db: Session, user: User) -> XpWallet:
    earned = max(0, int(user.xp_total or 0))
    spent = spent_xp_for_user(db, user)
    available = max(0, int(user.current_xp or 0))
    return XpWallet(
        earned_xp=earned,
        spent_xp=spent,
        available_xp=available,
        effective_xp=available,
    )


def record_earned_xp(
    db: Session,
    user: User,
    amount_xp: int,
    source: XpTransactionSource,
    description: str,
    idempotency_key: str,
) -> tuple[XpTransaction, bool]:
    from app.services.engagement_events import EngagementEventType, track_engagement_event

    existing = db.scalar(
        select(XpTransaction).where(
            XpTransaction.user_id == user.id,
            XpTransaction.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        return existing, False

    amount = max(0, int(amount_xp))
    tx = XpTransaction(
        user_id=user.id,
        tx_type=XpTransactionType.EARN,
        source=source,
        amount_xp=amount,
        description=description,
        idempotency_key=idempotency_key,
    )
    db.add(tx)

    if amount > 0:
        user.xp_total = max(0, int(user.xp_total or 0) + amount)
        level = _clamp(int(user.level or 1), 1, MAX_LEVEL)
        required = xp_required_for_level(level)
        current = _clamp(int(user.current_xp or 0), 0, required)

        if level >= MAX_LEVEL:
            # На максимальном уровне XP остаются расходуемым ресурсом, но уровень больше не растет.
            current = _clamp(current + amount, 0, required)
        else:
            current += amount
            if current >= required:
                # Вариант B: полный сброс XP внутри уровня после апа.
                level += 1
                current = 0
                level = _clamp(level, 1, MAX_LEVEL)

        user.level = level
        user.current_xp = _clamp(current, 0, xp_required_for_level(level))
        db.add(user)
        track_engagement_event(
            db,
            user_id=user.id,
            event_type=EngagementEventType.REWARD_EARNED,
            group_id=user.group_id,
            payload={
                "amount_xp": amount,
                "source": source.value,
                "description": description,
            },
        )
    return tx, True


def record_spent_xp(
    db: Session,
    user: User,
    amount_xp: int,
    source: XpTransactionSource,
    description: str,
    idempotency_key: str,
) -> tuple[XpTransaction, bool]:
    existing = db.scalar(
        select(XpTransaction).where(
            XpTransaction.user_id == user.id,
            XpTransaction.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        return existing, False

    amount = max(0, int(amount_xp))
    current = max(0, int(user.current_xp or 0))
    if amount > current:
        raise ValueError("Недостаточно XP для покупки")

    tx = XpTransaction(
        user_id=user.id,
        tx_type=XpTransactionType.SPEND,
        source=source,
        amount_xp=amount,
        description=description,
        idempotency_key=idempotency_key,
    )
    db.add(tx)
    user.current_xp = current - amount
    db.add(user)
    return tx, True
