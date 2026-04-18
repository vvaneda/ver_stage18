import { useEffect, useMemo, useState } from "react";

import RoleLayout from "../components/RoleLayout";
import ScratchAvatarPreview from "../components/ScratchAvatarPreview";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import type { AvatarAppearance, EquipItemResponse, ItemCategory, PurchaseItemResponse, ShopItem, ShopItemsResponse, XpWallet } from "../types/shop";

const CATEGORY_LABEL: Record<ItemCategory, string> = {
  background: "Фоны",
  home_decor: "Дом",
  body_accessory: "Костюм",
  neck_accessory: "Шея",
  face_accessory: "Лицо",
  shoes: "Обувь",
  hat: "Головные уборы",
};

function categoryOrder(category: ItemCategory): number {
  const order: ItemCategory[] = ["background", "home_decor", "body_accessory", "neck_accessory", "face_accessory", "shoes", "hat"];
  return order.indexOf(category);
}

function itemBadge(item: ShopItem): { text: string; className: string } {
  if (item.is_equipped) {
    return { text: "Надет", className: "bg-emerald-100 text-emerald-800 border-emerald-300" };
  }
  if (item.is_owned) {
    return { text: "Куплен", className: "bg-sky-100 text-sky-800 border-sky-300" };
  }
  if (item.can_afford) {
    return { text: "Можно купить", className: "bg-amber-100 text-amber-800 border-amber-300" };
  }
  return { text: "Недостаточно XP", className: "bg-rose-100 text-rose-800 border-rose-300" };
}

export default function StudentShopPage() {
  const { token } = useAuth();
  const [items, setItems] = useState<ShopItem[]>([]);
  const [wallet, setWallet] = useState<XpWallet | null>(null);
  const [appearance, setAppearance] = useState<AvatarAppearance | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyItemId, setBusyItemId] = useState<number | null>(null);
  const [activeCategory, setActiveCategory] = useState<ItemCategory>("background");

  const loadData = async () => {
    if (!token) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [itemsResp, appearanceResp] = await Promise.all([
        apiFetch<ShopItemsResponse>("/shop/items", {
          headers: { Authorization: `Bearer ${token}` },
        }),
        apiFetch<AvatarAppearance>("/shop/appearance", {
          headers: { Authorization: `Bearer ${token}` },
        }),
      ]);
      setItems(itemsResp.items);
      setWallet(itemsResp.wallet);
      setAppearance(appearanceResp);
      if (!itemsResp.items.find((item) => item.category === activeCategory)) {
        const firstCategory = [...itemsResp.items]
          .sort((a, b) => categoryOrder(a.category) - categoryOrder(b.category))[0]
          ?.category;
        if (firstCategory) {
          setActiveCategory(firstCategory);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить магазин");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const sortedItems = useMemo(() => {
    return [...items].sort((a, b) => {
      const byCategory = categoryOrder(a.category) - categoryOrder(b.category);
      if (byCategory !== 0) {
        return byCategory;
      }
      return a.sort_order - b.sort_order;
    });
  }, [items]);

  const categoryMenu = useMemo(() => {
    const unique = Array.from(new Set(sortedItems.map((item) => item.category)));
    return unique.sort((a, b) => categoryOrder(a) - categoryOrder(b));
  }, [sortedItems]);

  const visibleItems = useMemo(
    () => sortedItems.filter((item) => item.category === activeCategory),
    [sortedItems, activeCategory],
  );

  const onPurchase = async (itemId: number, itemCode: string) => {
    if (!token) {
      return;
    }
    setBusyItemId(itemId);
    setError(null);
    try {
      const response = await apiFetch<PurchaseItemResponse>("/shop/purchase", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({ item_id: itemId, item_code: itemCode }),
      });
      setWallet(response.wallet);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Покупка не удалась");
    } finally {
      setBusyItemId(null);
    }
  };

  const onToggleWear = async (itemId: number) => {
    if (!token) {
      return;
    }
    setBusyItemId(itemId);
    setError(null);
    try {
      const response = await apiFetch<EquipItemResponse>("/shop/equip", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({ item_id: itemId }),
      });
      setWallet(response.wallet);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось изменить предмет");
    } finally {
      setBusyItemId(null);
    }
  };

  return (
    <RoleLayout title="Магазин Scratch">
      {loading ? (
        <p className="text-sm text-slate-600">Загружаем магазин...</p>
      ) : (
        <div className="space-y-5">
          <section className="grid gap-4 rounded-2xl border border-sky-200 bg-gradient-to-r from-sky-50 to-emerald-50 p-4 md:grid-cols-2">
            <div className="space-y-3">
              <p className="text-sm text-slate-700">Украшай котика Scratch и выбирай фон за XP.</p>
              <div className="grid grid-cols-2 gap-2">
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3">
                  <p className="text-xs uppercase text-amber-700">Доступно XP</p>
                  <p className="text-2xl font-black text-amber-900">{wallet?.available_xp ?? 0}</p>
                </div>
                <div className="rounded-xl border border-violet-200 bg-violet-50 p-3">
                  <p className="text-xs uppercase text-violet-700">Потрачено XP</p>
                  <p className="text-2xl font-black text-violet-900">{wallet?.spent_xp ?? 0}</p>
                </div>
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3">
                  <p className="text-xs uppercase text-emerald-700">Заработано XP</p>
                  <p className="text-2xl font-black text-emerald-900">{wallet?.earned_xp ?? 0}</p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3">
                  <p className="text-xs uppercase text-slate-600">XP для уровня</p>
                  <p className="text-2xl font-black text-slate-900">{wallet?.effective_xp ?? 0}</p>
                </div>
              </div>
              {error ? <p className="text-sm text-rose-700">{error}</p> : null}
            </div>
            <div>
              <ScratchAvatarPreview appearance={appearance} />
            </div>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-bold text-slate-900">Предметы магазина</h2>
            <div className="grid gap-4 lg:grid-cols-[220px_1fr]">
              <aside className="rounded-2xl border border-slate-200 bg-slate-50 p-3">
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Типы предметов</p>
                <div className="space-y-2">
                  {categoryMenu.map((category) => {
                    const count = sortedItems.filter((item) => item.category === category).length;
                    const selected = category === activeCategory;
                    return (
                      <button
                        key={category}
                        type="button"
                        onClick={() => setActiveCategory(category)}
                        className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-sm font-semibold ${
                          selected ? "bg-sky-600 text-white" : "bg-white text-slate-700 ring-1 ring-slate-200"
                        }`}
                      >
                        <span>{CATEGORY_LABEL[category]}</span>
                        <span className={`rounded-full px-2 py-0.5 text-xs ${selected ? "bg-sky-500" : "bg-slate-100"}`}>{count}</span>
                      </button>
                    );
                  })}
                </div>
              </aside>
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {visibleItems.map((item) => {
                const badge = itemBadge(item);
                const waiting = busyItemId === item.id;
                return (
                  <article key={item.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-700">{CATEGORY_LABEL[item.category]}</p>
                      <span className={`rounded-full border px-2 py-1 text-xs font-semibold ${badge.className}`}>{badge.text}</span>
                    </div>
                    <h3 className="mt-2 text-base font-bold text-slate-900">{item.name}</h3>
                    <p className="mt-1 text-sm text-slate-600">{item.description}</p>
                    <div className="mt-3 flex items-center justify-between">
                      <p className="text-sm font-bold text-amber-700">{item.price_xp} XP</p>
                      {item.is_equipped ? (
                        <button
                          type="button"
                          onClick={() => void onToggleWear(item.id)}
                          disabled={waiting}
                          className="rounded-lg border border-emerald-300 bg-emerald-100 px-3 py-2 text-sm font-semibold text-emerald-800 disabled:opacity-60"
                        >
                          {waiting ? "..." : "Снять"}
                        </button>
                      ) : item.is_owned ? (
                        <button
                          type="button"
                          onClick={() => void onToggleWear(item.id)}
                          disabled={waiting}
                          className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-60"
                        >
                          {waiting ? "..." : "Надеть"}
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={() => void onPurchase(item.id, item.code)}
                          disabled={waiting || !item.can_afford}
                          className="rounded-lg bg-amber-500 px-3 py-2 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          {waiting ? "..." : "Купить"}
                        </button>
                      )}
                    </div>
                  </article>
                );
              })}
              </div>
            </div>
          </section>
        </div>
      )}
    </RoleLayout>
  );
}
