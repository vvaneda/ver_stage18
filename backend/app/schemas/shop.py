from datetime import datetime

from pydantic import BaseModel

from app.models.shop import ItemCategory


class XpWalletResponse(BaseModel):
    earned_xp: int
    spent_xp: int
    available_xp: int
    effective_xp: int


class ShopItemResponse(BaseModel):
    id: int
    code: str
    name: str
    description: str
    category: ItemCategory
    price_xp: int
    asset_key: str
    sort_order: int
    is_owned: bool
    is_equipped: bool
    can_afford: bool


class ShopItemsResponse(BaseModel):
    wallet: XpWalletResponse
    items: list[ShopItemResponse]


class PurchaseItemRequest(BaseModel):
    item_id: int | None = None
    item_code: str | None = None


class PurchaseItemResponse(BaseModel):
    purchased: bool
    wallet: XpWalletResponse
    item: ShopItemResponse


class EquipItemRequest(BaseModel):
    item_id: int


class EquipItemResponse(BaseModel):
    wallet: XpWalletResponse
    equipped_item_id: int
    category: ItemCategory
    is_equipped: bool


class InventoryItemResponse(BaseModel):
    item_id: int
    code: str
    name: str
    category: ItemCategory
    asset_key: str
    price_xp: int
    purchased_at: datetime
    is_equipped: bool


class InventoryResponse(BaseModel):
    wallet: XpWalletResponse
    items: list[InventoryItemResponse]


class AvatarLayerResponse(BaseModel):
    item_id: int
    code: str
    category: ItemCategory
    asset_key: str


class AvatarAppearanceResponse(BaseModel):
    base_asset_key: str
    background: AvatarLayerResponse | None
    home_decor: AvatarLayerResponse | None
    body_accessory: AvatarLayerResponse | None
    neck_accessory: AvatarLayerResponse | None
    face_accessory: AvatarLayerResponse | None
    shoes: AvatarLayerResponse | None
    hat: AvatarLayerResponse | None
