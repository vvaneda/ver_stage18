import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";

import App from "../App";

type MockState = {
  wallet: { earned_xp: number; spent_xp: number; available_xp: number; effective_xp: number };
  items: Array<{
    id: number;
    code: string;
    name: string;
    description: string;
    category: "hat" | "face_accessory" | "neck_accessory" | "body_accessory" | "background" | "home_decor" | "shoes";
    price_xp: number;
    asset_key: string;
    sort_order: number;
    is_owned: boolean;
    is_equipped: boolean;
  }>;
  appearance: {
    base_asset_key: string;
    background: null | { item_id: number; code: string; category: "background"; asset_key: string };
    home_decor: null | { item_id: number; code: string; category: "home_decor"; asset_key: string };
    body_accessory: null;
    neck_accessory: null;
    face_accessory: null;
    shoes: null;
    hat: null | { item_id: number; code: string; category: "hat"; asset_key: string };
  };
};

function installShopMock(state: MockState, opts?: { purchaseError?: string }) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const path = new URL(url).pathname;
    const method = (init?.method ?? "GET").toUpperCase();

    if (method === "GET" && path === "/auth/me") {
      return { ok: true, status: 200, json: async () => ({ id: 1, email: "s@example.com", role: "student" }) } as Response;
    }
    if (method === "GET" && path === "/achievements/student/new") {
      return { ok: true, status: 200, json: async () => ({ items: [] }) } as Response;
    }
    if (method === "GET" && path === "/shop/items") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          wallet: state.wallet,
          items: state.items.map((item) => ({
            ...item,
            can_afford: state.wallet.available_xp >= item.price_xp,
          })),
        }),
      } as Response;
    }
    if (method === "GET" && path === "/shop/appearance") {
      return { ok: true, status: 200, json: async () => state.appearance } as Response;
    }
    if (method === "POST" && path === "/shop/purchase") {
      if (opts?.purchaseError) {
        return {
          ok: false,
          status: 400,
          json: async () => ({ detail: opts.purchaseError }),
        } as Response;
      }
      const body = JSON.parse(String(init?.body ?? "{}")) as { item_id: number };
      const item = state.items.find((candidate) => candidate.id === body.item_id);
      if (!item) {
        return { ok: false, status: 404, json: async () => ({ detail: "not found" }) } as Response;
      }
      if (!item.is_owned) {
        state.wallet.spent_xp += item.price_xp;
        state.wallet.available_xp -= item.price_xp;
        state.wallet.effective_xp = state.wallet.available_xp;
        item.is_owned = true;
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          purchased: true,
          wallet: state.wallet,
          item: { ...item, can_afford: state.wallet.available_xp >= item.price_xp },
        }),
      } as Response;
    }
    if (method === "POST" && path === "/shop/equip") {
      const body = JSON.parse(String(init?.body ?? "{}")) as { item_id: number };
      const item = state.items.find((candidate) => candidate.id === body.item_id);
      if (!item || !item.is_owned) {
        return { ok: false, status: 400, json: async () => ({ detail: "Нельзя надеть некупленный предмет" }) } as Response;
      }
      for (const current of state.items) {
        if (current.category === item.category) {
          current.is_equipped = false;
        }
      }
      item.is_equipped = true;
      if (item.category === "hat") {
        state.appearance.hat = {
          item_id: item.id,
          code: item.code,
          category: "hat",
          asset_key: item.asset_key,
        };
      }
      if (item.category === "background") {
        state.appearance.background = {
          item_id: item.id,
          code: item.code,
          category: "background",
          asset_key: item.asset_key,
        };
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          wallet: state.wallet,
          equipped_item_id: item.id,
          category: item.category,
          is_equipped: item.is_equipped,
        }),
      } as Response;
    }
    throw new Error(`No mock for ${method} ${path}`);
  });
}

describe("Student shop", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders shop with XP prices and Scratch avatar", async () => {
    localStorage.setItem("auth_token", "student-token");
    installShopMock({
      wallet: { earned_xp: 30, spent_xp: 0, available_xp: 30, effective_xp: 30 },
      items: [
        {
          id: 1,
          code: "hat_starter_cap",
          name: "Стартовая кепка",
          description: "Первая кепка",
          category: "hat",
          price_xp: 20,
          asset_key: "hat_starter_cap",
          sort_order: 1,
          is_owned: false,
          is_equipped: false,
        },
      ],
      appearance: {
        base_asset_key: "scratch_cat_base",
        background: null,
        home_decor: null,
        body_accessory: null,
        neck_accessory: null,
        face_accessory: null,
        shoes: null,
        hat: null,
      },
    });

    window.history.pushState({}, "", "/dashboard/student/shop");
    render(<App />);

    expect(await screen.findByText("Предметы магазина")).toBeInTheDocument();
    expect(screen.getByText("20 XP")).toBeInTheDocument();
    expect(screen.getByAltText("Котик Scratch")).toBeInTheDocument();
  });

  it("updates UI after purchase and equip", async () => {
    localStorage.setItem("auth_token", "student-token");
    installShopMock({
      wallet: { earned_xp: 40, spent_xp: 0, available_xp: 40, effective_xp: 40 },
      items: [
        {
          id: 1,
          code: "hat_starter_cap",
          name: "Стартовая кепка",
          description: "Первая кепка",
          category: "hat",
          price_xp: 20,
          asset_key: "hat_starter_cap",
          sort_order: 1,
          is_owned: false,
          is_equipped: false,
        },
        {
          id: 2,
          code: "background_sunny_class",
          name: "Солнечный класс",
          description: "Светлый фон",
          category: "background",
          price_xp: 15,
          asset_key: "background_sunny_class",
          sort_order: 2,
          is_owned: true,
          is_equipped: false,
        },
      ],
      appearance: {
        base_asset_key: "scratch_cat_base",
        background: null,
        home_decor: null,
        body_accessory: null,
        neck_accessory: null,
        face_accessory: null,
        shoes: null,
        hat: null,
      },
    });

    window.history.pushState({}, "", "/dashboard/student/shop");
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: /Головные уборы/i }));
    const buyButtons = await screen.findAllByRole("button", { name: "Купить" });
    fireEvent.click(buyButtons[0]);
    await screen.findAllByRole("button", { name: "Надеть" });

    const hatCard = screen.getByText("Стартовая кепка").closest("article");
    if (!hatCard) {
      throw new Error("Hat card not found");
    }
    fireEvent.click(hatCard.querySelector("button") as HTMLButtonElement);
    await screen.findByRole("button", { name: "Снять" });
    expect(screen.getByText("Надет")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Фоны/i }));
    const backgroundCard = screen.getByText("Солнечный класс").closest("article");
    if (!backgroundCard) {
      throw new Error("Background card not found");
    }
    fireEvent.click(backgroundCard.querySelector("button") as HTMLButtonElement);
    await waitFor(() => {
      expect(screen.getByText("Потрачено XP")).toBeInTheDocument();
      expect(screen.getAllByText("Надет").length).toBeGreaterThanOrEqual(1);
    });
    expect(screen.getByAltText("Фон котика Scratch")).toBeInTheDocument();
  });

  it("shows error when server rejects purchase for low XP", async () => {
    localStorage.setItem("auth_token", "student-token");
    installShopMock(
      {
        wallet: { earned_xp: 10, spent_xp: 0, available_xp: 10, effective_xp: 10 },
        items: [
          {
            id: 1,
            code: "hat_starter_cap",
            name: "Стартовая кепка",
            description: "Первая кепка",
            category: "hat",
            price_xp: 8,
            asset_key: "hat_starter_cap",
            sort_order: 1,
            is_owned: false,
            is_equipped: false,
          },
        ],
        appearance: {
          base_asset_key: "scratch_cat_base",
          background: null,
          home_decor: null,
          body_accessory: null,
          neck_accessory: null,
          face_accessory: null,
          shoes: null,
          hat: null,
        },
      },
      { purchaseError: "Недостаточно XP для покупки" },
    );

    window.history.pushState({}, "", "/dashboard/student/shop");
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: "Купить" }));
    expect(await screen.findByText("Недостаточно XP для покупки")).toBeInTheDocument();
  });
});
