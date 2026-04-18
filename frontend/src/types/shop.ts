export type ItemCategory =
  | "hat"
  | "face_accessory"
  | "neck_accessory"
  | "body_accessory"
  | "background"
  | "home_decor"
  | "shoes";

export type XpWallet = {
  earned_xp: number;
  spent_xp: number;
  available_xp: number;
  effective_xp: number;
};

export type ShopItem = {
  id: number;
  code: string;
  name: string;
  description: string;
  category: ItemCategory;
  price_xp: number;
  asset_key: string;
  sort_order: number;
  is_owned: boolean;
  is_equipped: boolean;
  can_afford: boolean;
};

export type ShopItemsResponse = {
  wallet: XpWallet;
  items: ShopItem[];
};

export type PurchaseItemResponse = {
  purchased: boolean;
  wallet: XpWallet;
  item: ShopItem;
};

export type EquipItemResponse = {
  wallet: XpWallet;
  equipped_item_id: number;
  category: ItemCategory;
  is_equipped: boolean;
};

export type AvatarLayer = {
  item_id: number;
  code: string;
  category: ItemCategory;
  asset_key: string;
};

export type AvatarAppearance = {
  base_asset_key: string;
  background: AvatarLayer | null;
  home_decor: AvatarLayer | null;
  body_accessory: AvatarLayer | null;
  neck_accessory: AvatarLayer | null;
  face_accessory: AvatarLayer | null;
  shoes: AvatarLayer | null;
  hat: AvatarLayer | null;
};
