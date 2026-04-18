from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.shop import Item, ItemCategory, UserItem
from app.models.user import User, UserRole
from app.schemas.shop import (
    AvatarAppearanceResponse,
    AvatarLayerResponse,
    EquipItemRequest,
    EquipItemResponse,
    InventoryItemResponse,
    InventoryResponse,
    PurchaseItemRequest,
    PurchaseItemResponse,
    ShopItemResponse,
    ShopItemsResponse,
    XpWalletResponse,
)
from app.services.shop import (
    ShopError,
    avatar_appearance,
    ensure_shop_catalog,
    get_active_items,
    get_user_items_map,
    purchase_item,
    toggle_item_wear,
    wallet_snapshot,
)
from app.services.engagement_events import EngagementEventType, track_engagement_event

router = APIRouter(prefix="/shop", tags=["shop"])


def _wallet_response(db: Session, user: User) -> XpWalletResponse:
    return XpWalletResponse(**wallet_snapshot(db, user))


def _to_shop_item(item: Item, user_item: UserItem | None, available_xp: int) -> ShopItemResponse:
    return ShopItemResponse(
        id=item.id,
        code=item.code,
        name=item.name,
        description=item.description,
        category=item.category,
        price_xp=item.price_xp,
        asset_key=item.asset_key,
        sort_order=item.sort_order,
        is_owned=user_item is not None,
        is_equipped=bool(user_item.is_equipped) if user_item else False,
        can_afford=available_xp >= int(item.price_xp),
    )


def _to_avatar_layer(item: Item | None) -> AvatarLayerResponse | None:
    if item is None:
        return None
    return AvatarLayerResponse(
        item_id=item.id,
        code=item.code,
        category=item.category,
        asset_key=item.asset_key,
    )


@router.get("/items", response_model=ShopItemsResponse)
def get_shop_items(
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> ShopItemsResponse:
    ensure_shop_catalog(db)
    db.commit()
    items = get_active_items(db)
    owned_map = get_user_items_map(db, student.id)
    wallet = _wallet_response(db, student)
    return ShopItemsResponse(
        wallet=wallet,
        items=[_to_shop_item(item, owned_map.get(item.id), wallet.available_xp) for item in items],
    )


@router.post("/purchase", response_model=PurchaseItemResponse)
def buy_item(
    payload: PurchaseItemRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> PurchaseItemResponse:
    if payload.item_id is None and not payload.item_code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Нужно передать item_id или item_code")

    try:
        owned_item, purchased = purchase_item(db, student, payload.item_id, payload.item_code)
        db.commit()
    except ShopError as exc:
        db.rollback()
        detail = str(exc)
        if "не найден" in detail:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail) from exc
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.refresh(student)
    item = db.get(Item, owned_item.item_id)
    if purchased and item is not None:
        track_engagement_event(
            db,
            user_id=student.id,
            event_type=EngagementEventType.OPTIONAL_ACTIVITY,
            group_id=student.group_id,
            payload={"action": "shop_purchase", "item_id": item.id, "item_code": item.code},
        )
        db.commit()
    wallet = _wallet_response(db, student)
    return PurchaseItemResponse(
        purchased=purchased,
        wallet=wallet,
        item=_to_shop_item(item, owned_item, wallet.available_xp),
    )


@router.post("/equip", response_model=EquipItemResponse)
@router.post("/wear", response_model=EquipItemResponse)
def set_wear_state(
    payload: EquipItemRequest,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> EquipItemResponse:
    try:
        owned, is_equipped = toggle_item_wear(db, student.id, payload.item_id)
        db.commit()
    except ShopError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    item = db.get(Item, owned.item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Предмет не найден")
    track_engagement_event(
        db,
        user_id=student.id,
        event_type=EngagementEventType.OPTIONAL_ACTIVITY,
        group_id=student.group_id,
        payload={"action": "equip_item", "item_id": item.id, "category": item.category.value},
    )
    db.commit()
    return EquipItemResponse(
        wallet=_wallet_response(db, student),
        equipped_item_id=item.id,
        category=item.category,
        is_equipped=is_equipped,
    )


@router.get("/inventory", response_model=InventoryResponse)
def get_inventory(
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> InventoryResponse:
    rows = db.execute(
        select(UserItem, Item)
        .join(Item, Item.id == UserItem.item_id)
        .where(UserItem.user_id == student.id)
        .order_by(Item.category.asc(), Item.sort_order.asc(), Item.id.asc())
    ).all()
    items: list[InventoryItemResponse] = []
    for user_item, item in rows:
        items.append(
            InventoryItemResponse(
                item_id=item.id,
                code=item.code,
                name=item.name,
                category=item.category,
                asset_key=item.asset_key,
                price_xp=item.price_xp,
                purchased_at=user_item.purchased_at,
                is_equipped=user_item.is_equipped,
            )
        )
    return InventoryResponse(wallet=_wallet_response(db, student), items=items)


@router.get("/appearance", response_model=AvatarAppearanceResponse)
def get_appearance(
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> AvatarAppearanceResponse:
    appearance = avatar_appearance(db, student.id)
    return AvatarAppearanceResponse(
        base_asset_key=appearance.base_asset_key,
        background=_to_avatar_layer(appearance.equipped.get(ItemCategory.BACKGROUND)),
        home_decor=_to_avatar_layer(appearance.equipped.get(ItemCategory.HOME_DECOR)),
        body_accessory=_to_avatar_layer(appearance.equipped.get(ItemCategory.BODY_ACCESSORY)),
        neck_accessory=_to_avatar_layer(appearance.equipped.get(ItemCategory.NECK_ACCESSORY)),
        face_accessory=_to_avatar_layer(appearance.equipped.get(ItemCategory.FACE_ACCESSORY)),
        shoes=_to_avatar_layer(appearance.equipped.get(ItemCategory.SHOES)),
        hat=_to_avatar_layer(appearance.equipped.get(ItemCategory.HAT)),
    )


@router.get("/appearance/students/{student_id}", response_model=AvatarAppearanceResponse)
def get_group_student_appearance(
    student_id: int,
    student: User = Depends(require_roles(UserRole.STUDENT)),
    db: Session = Depends(get_db),
) -> AvatarAppearanceResponse:
    if student.group_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Student is not in a group")

    target = db.scalar(
        select(User).where(
            User.id == student_id,
            User.role == UserRole.STUDENT,
            User.group_id == student.group_id,
        )
    )
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found in your group")

    appearance = avatar_appearance(db, target.id)
    return AvatarAppearanceResponse(
        base_asset_key=appearance.base_asset_key,
        background=_to_avatar_layer(appearance.equipped.get(ItemCategory.BACKGROUND)),
        home_decor=_to_avatar_layer(appearance.equipped.get(ItemCategory.HOME_DECOR)),
        body_accessory=_to_avatar_layer(appearance.equipped.get(ItemCategory.BODY_ACCESSORY)),
        neck_accessory=_to_avatar_layer(appearance.equipped.get(ItemCategory.NECK_ACCESSORY)),
        face_accessory=_to_avatar_layer(appearance.equipped.get(ItemCategory.FACE_ACCESSORY)),
        shoes=_to_avatar_layer(appearance.equipped.get(ItemCategory.SHOES)),
        hat=_to_avatar_layer(appearance.equipped.get(ItemCategory.HAT)),
    )
