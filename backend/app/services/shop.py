from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.shop import Item, ItemCategory, UserItem, XpTransactionSource
from app.models.user import User
from app.services.xp_wallet import record_spent_xp, wallet_for_user

def _item(
    code: str,
    name: str,
    description: str,
    category: ItemCategory,
    price_xp: int,
    asset_key: str,
    sort_order: int,
) -> dict[str, object]:
    return {
        "code": code,
        "name": name,
        "description": description,
        "category": category,
        "price_xp": price_xp,
        "asset_key": asset_key,
        "sort_order": sort_order,
    }


def _category_items(
    category: ItemCategory,
    prefix: str,
    entries: list[tuple[str, str, int, str]],
    offset: int,
) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for index, (code, name, price_xp, asset_key) in enumerate(entries, start=1):
        items.append(
            _item(
                code=f"{prefix}_{code}",
                name=name,
                description=f"{name} для котика Scratch.",
                category=category,
                price_xp=price_xp,
                asset_key=asset_key,
                sort_order=offset + index,
            )
        )
    return items


CATALOG_ITEMS: tuple[dict[str, object], ...] = tuple(
    _category_items(
        ItemCategory.BACKGROUND,
        "background",
        [
            ("sunny_class", "Солнечный класс", 15, "background_sunny_class"),
            ("space_lab", "Космолаборатория", 24, "background_space_lab"),
            ("forest", "Лесная поляна", 28, "background_3"),
            ("city_evening", "Город вечером", 32, "background_4"),
            ("rainbow", "Радужный двор", 36, "background_5"),
            ("library", "Уютная библиотека", 40, "background_6"),
            ("science_room", "Кабинет науки", 44, "background_7"),
            ("mountains", "Горный пейзаж", 48, "background_8"),
            ("studio", "Студия блогера", 52, "background_9"),
            ("dream_castle", "Замок мечты", 56, "background_10"),
        ],
        100,
    )
    + _category_items(
        ItemCategory.HOME_DECOR,
        "home_decor",
        [
            ("flowers", "Цветы", 10, "home_decor_1"),
            ("sofa", "Диван", 18, "home_decor_2"),
            ("computer", "Компьютер", 24, "home_decor_3"),
            ("lamp", "Лампа", 28, "home_decor_4"),
            ("bookshelf", "Полка с книгами", 31, "home_decor_5"),
            ("plant", "Растение", 34, "home_decor_6"),
            ("bean_bag", "Кресло-мешок", 37, "home_decor_7"),
            ("arcade", "Игровой автомат", 40, "home_decor_8"),
            ("robot", "Домашний робот", 45, "home_decor_9"),
            ("aquarium", "Аквариум", 49, "home_decor_10"),
        ],
        200,
    )
    + _category_items(
        ItemCategory.BODY_ACCESSORY,
        "body",
        [
            ("hero_cape", "Плащ героя", 18, "body_hero_cape"),
            ("robot_armor", "Робо-броня", 26, "body_robot_armor"),
            ("hoodie", "Худи", 30, "body_3"),
            ("kimono", "Кимоно", 34, "body_4"),
            ("sport", "Спорт-форма", 38, "body_5"),
            ("wizard", "Мантия мага", 42, "body_6"),
            ("astronaut", "Костюм астронавта", 46, "body_7"),
            ("detective", "Плащ детектива", 50, "body_8"),
            ("samurai", "Доспех самурая", 54, "body_9"),
            ("royal", "Королевский наряд", 58, "body_10"),
        ],
        300,
    )
    + _category_items(
        ItemCategory.NECK_ACCESSORY,
        "neck",
        [
            ("red_scarf", "Красный шарф", 12, "neck_red_scarf"),
            ("golden_medal", "Золотая медаль", 20, "neck_golden_medal"),
            ("blue_scarf", "Синий шарфик", 24, "neck_3"),
            ("bow", "Бабочка", 28, "neck_4"),
            ("headphones", "Наушники на шею", 32, "neck_5"),
            ("beads", "Бусы", 36, "neck_6"),
            ("amulet", "Амулет", 40, "neck_7"),
            ("star_pendant", "Звезда-подвеска", 44, "neck_8"),
            ("tech_collar", "Техно-воротник", 48, "neck_9"),
            ("royal_chain", "Королевская цепь", 52, "neck_10"),
        ],
        400,
    )
    + _category_items(
        ItemCategory.FACE_ACCESSORY,
        "face",
        [
            ("coder_glasses", "Очки кодера", 14, "face_coder_glasses"),
            ("star_mask", "Звездная маска", 22, "face_star_mask"),
            ("pixel_glasses", "Пиксель-очки", 26, "face_3"),
            ("mustache", "Усы", 30, "face_4"),
            ("rainbow_glasses", "Радужные очки", 34, "face_5"),
            ("gamer_mask", "Геймерская маска", 38, "face_6"),
            ("cat_lens", "Линзы искры", 42, "face_7"),
            ("vr_mask", "VR-очки", 46, "face_8"),
            ("detective_glasses", "Очки детектива", 50, "face_9"),
            ("golden_mask", "Золотая маска", 54, "face_10"),
        ],
        500,
    )
    + _category_items(
        ItemCategory.SHOES,
        "shoes",
        [
            ("sneakers", "Кроссовки", 12, "shoes_1"),
            ("boots", "Ботинки", 18, "shoes_2"),
            ("rollers", "Ролики", 24, "shoes_3"),
            ("rain_boots", "Резиновые сапоги", 28, "shoes_4"),
            ("sport_shoes", "Спорт-кеды", 32, "shoes_5"),
            ("space_boots", "Космо-ботинки", 36, "shoes_6"),
            ("party_shoes", "Праздничные туфли", 40, "shoes_7"),
            ("fire_shoes", "Огненные кеды", 44, "shoes_8"),
            ("ice_skates", "Коньки", 48, "shoes_9"),
            ("royal_boots", "Королевские сапоги", 52, "shoes_10"),
        ],
        600,
    )
    + _category_items(
        ItemCategory.HAT,
        "hat",
        [
            ("starter_cap", "Стартовая кепка", 16, "hat_starter_cap"),
            ("party_crown", "Праздничная корона", 24, "hat_party_crown"),
            ("wizard_hat", "Шляпа мага", 28, "hat_3"),
            ("pirate_hat", "Пиратская треуголка", 32, "hat_4"),
            ("beret", "Берет", 36, "hat_5"),
            ("cowboy_hat", "Ковбойская шляпа", 40, "hat_6"),
            ("astronaut_helmet", "Шлем астронавта", 44, "hat_7"),
            ("viking_helmet", "Шлем викинга", 48, "hat_8"),
            ("dj_headset", "DJ-наушники", 52, "hat_9"),
            ("diamond_crown", "Бриллиантовая корона", 56, "hat_10"),
        ],
        700,
    )
)


@dataclass(frozen=True)
class AvatarAppearance:
    base_asset_key: str
    equipped: dict[ItemCategory, Item]


class ShopError(Exception):
    pass


def get_active_items(db: Session) -> list[Item]:
    return list(
        db.scalars(
            select(Item)
            .where(Item.is_active.is_(True))
            .order_by(Item.category.asc(), Item.sort_order.asc(), Item.id.asc())
        ).all()
    )


def get_user_items_map(db: Session, user_id: int) -> dict[int, UserItem]:
    rows = db.scalars(select(UserItem).where(UserItem.user_id == user_id)).all()
    return {item.item_id: item for item in rows}


def ensure_shop_catalog(db: Session) -> None:
    existing_codes = set(db.scalars(select(Item.code)).all())
    for item_data in CATALOG_ITEMS:
        code = str(item_data["code"])
        if code in existing_codes:
            continue
        db.add(Item(**item_data, is_active=True))
    db.flush()


def _resolve_item_for_purchase(db: Session, item_id: int | None, item_code: str | None) -> Item:
    item: Item | None = None
    if item_id is not None:
        item = db.get(Item, item_id)

    # Фолбэк по коду защищает от рассинхрона item_id после пересида каталога.
    if item is None and item_code:
        item = db.scalar(select(Item).where(Item.code == item_code))

    if item is None:
        raise ShopError("Предмет не найден")

    return item


def purchase_item(db: Session, user: User, item_id: int | None, item_code: str | None = None) -> tuple[UserItem, bool]:
    ensure_shop_catalog(db)
    item = _resolve_item_for_purchase(db, item_id=item_id, item_code=item_code)
    if not item.is_active:
        raise ShopError("Предмет недоступен")

    owned = db.scalar(
        select(UserItem).where(
            UserItem.user_id == user.id,
            UserItem.item_id == item.id,
        )
    )
    if owned is not None:
        return owned, False

    idempotency_key = f"shop_purchase:user={user.id}:item={item.id}"
    record_spent_xp(
        db=db,
        user=user,
        amount_xp=int(item.price_xp),
        source=XpTransactionSource.SHOP_PURCHASE,
        description=f"Покупка предмета {item.code}",
        idempotency_key=idempotency_key,
    )

    # Повторный запрос после частичной ошибки не должен списывать XP второй раз.
    owned = db.scalar(
        select(UserItem).where(
            UserItem.user_id == user.id,
            UserItem.item_id == item.id,
        )
    )
    if owned is not None:
        return owned, False

    owned = UserItem(user_id=user.id, item_id=item.id, is_equipped=False)
    db.add(owned)
    db.flush()
    return owned, True


def toggle_item_wear(db: Session, user_id: int, item_id: int) -> tuple[UserItem, bool]:
    owned = db.scalar(
        select(UserItem)
        .join(Item, Item.id == UserItem.item_id)
        .where(
            UserItem.user_id == user_id,
            UserItem.item_id == item_id,
        )
    )
    if owned is None:
        raise ShopError("Нельзя надеть некупленный предмет")

    item = db.get(Item, item_id)
    if item is None or not item.is_active:
        raise ShopError("Предмет недоступен")

    if owned.is_equipped:
        owned.is_equipped = False
        db.add(owned)
        db.flush()
        return owned, False

    worn_same_category = db.scalars(
        select(UserItem)
        .join(Item, Item.id == UserItem.item_id)
        .where(
            UserItem.user_id == user_id,
            Item.category == item.category,
            UserItem.is_equipped.is_(True),
            UserItem.item_id != item_id,
        )
    ).all()
    for candidate in worn_same_category:
        candidate.is_equipped = False
        db.add(candidate)

    owned.is_equipped = True
    db.add(owned)
    db.flush()
    return owned, True


def avatar_appearance(db: Session, user_id: int) -> AvatarAppearance:
    rows = db.execute(
        select(UserItem, Item)
        .join(Item, Item.id == UserItem.item_id)
        .where(
            UserItem.user_id == user_id,
            UserItem.is_equipped.is_(True),
            Item.is_active.is_(True),
        )
    ).all()
    equipped: dict[ItemCategory, Item] = {}
    for user_item, item in rows:
        if user_item.is_equipped:
            equipped[item.category] = item
    return AvatarAppearance(base_asset_key="scratch_cat_body", equipped=equipped)


def wallet_snapshot(db: Session, user: User) -> dict[str, int]:
    wallet = wallet_for_user(db, user)
    return {
        "earned_xp": wallet.earned_xp,
        "spent_xp": wallet.spent_xp,
        "available_xp": wallet.available_xp,
        "effective_xp": wallet.effective_xp,
    }
