import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";

import App from "../App";

function installStudentDashboardMock(options?: { emptyLeaderboard?: boolean }) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const path = new URL(url).pathname;
    const method = (init?.method ?? "GET").toUpperCase();

    if (method === "GET" && path === "/auth/me") {
      return {
        ok: true,
        status: 200,
        json: async () => ({ id: 31, email: "student@example.com", role: "student" }),
      } as Response;
    }
    if (method === "GET" && path === "/groups/student") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          group: {
            id: 9,
            name: "4В",
            join_code: "XYZ12345",
            assigned_course_id: 3,
            assigned_course_title: "Scratch",
            assigned_course_banner_url: null,
          },
        }),
      } as Response;
    }
    if (method === "GET" && path === "/cabinet/student/progress") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          total_tasks: 10,
          completed_tasks: 4,
          progress_percent: 40,
          level: 2,
          total_xp: 140,
          spent_xp: 0,
          available_xp: 140,
          effective_xp: 140,
          current_level_xp: 40,
          next_level_xp: 100,
          tasks: [],
          achievements: [],
          motivational_message: "Отличный старт!",
        }),
      } as Response;
    }
    if (method === "GET" && path === "/achievements/student") {
      return { ok: true, status: 200, json: async () => ({ badges: [] }) } as Response;
    }
    if (method === "GET" && path === "/achievements/student/streak") {
      return {
        ok: true,
        status: 200,
        json: async () => ({ current_streak: 2, longest_streak: 3, last_activity_date: "2026-04-18" }),
      } as Response;
    }
    if (method === "GET" && path === "/leaderboards/student/me") {
      if (options?.emptyLeaderboard) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            group_id: 9,
            group_name: "4В",
            participants_count: 0,
            top_limit: 5,
            top: [],
            my_position: null,
            encouragement: "Сделай первые шаги в курсе, и рейтинг появится.",
            last_calculated_at: "2026-04-19T10:00:00Z",
          }),
        } as Response;
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          group_id: 9,
          group_name: "4В",
          participants_count: 6,
          top_limit: 5,
          top: [
            {
              user_id: 31,
              nickname: "Милена",
              avatar: "🐼",
              rank: 2,
              score: 0.7123,
              xp_norm: 0.72,
              progress_norm: 0.7,
              activity_norm: 0.75,
            },
            {
              user_id: 35,
              nickname: "Ира",
              avatar: "🐻",
              rank: 1,
              score: 0.8123,
              xp_norm: 0.82,
              progress_norm: 0.8,
              activity_norm: 0.81,
            },
          ],
          my_position: {
            user_id: 31,
            nickname: "Милена",
            avatar: "🐼",
            rank: 2,
            score: 0.7123,
            xp_norm: 0.72,
            progress_norm: 0.7,
            activity_norm: 0.75,
          },
          encouragement: "Ты в топ-5. Продолжай в том же духе!",
          last_calculated_at: "2026-04-19T10:00:00Z",
        }),
      } as Response;
    }
    if (method === "GET" && path === "/shop/appearance/students/35") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          base_asset_key: "scratch_cat_base",
          background: null,
          home_decor: null,
          body_accessory: null,
          neck_accessory: null,
          face_accessory: null,
          shoes: null,
          hat: null,
        }),
      } as Response;
    }

    throw new Error(`No mock for ${method} ${path}`);
  });
}

describe("Student leaderboard section", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders student position and top list with privacy-safe nicknames", async () => {
    localStorage.setItem("auth_token", "student-token");
    installStudentDashboardMock();

    window.history.pushState({}, "", "/dashboard/student");
    render(<App />);

    expect(await screen.findByText("Твой рейтинг в группе")).toBeInTheDocument();
    expect(screen.getByText("Твоя позиция")).toBeInTheDocument();
    expect(screen.getByText("Ты в топ-5. Продолжай в том же духе!")).toBeInTheDocument();
    expect(screen.getAllByText("Милена").length).toBeGreaterThan(0);
    expect(screen.getByText("Ира")).toBeInTheDocument();
  });

  it("renders empty leaderboard state", async () => {
    localStorage.setItem("auth_token", "student-token");
    installStudentDashboardMock({ emptyLeaderboard: true });

    window.history.pushState({}, "", "/dashboard/student");
    render(<App />);

    expect(await screen.findByText("Твой рейтинг в группе")).toBeInTheDocument();
    expect(screen.getByText("Рейтинг появится после первых учебных шагов в группе.")).toBeInTheDocument();
  });

  it("opens participant avatar modal when clicking leaderboard name", async () => {
    localStorage.setItem("auth_token", "student-token");
    installStudentDashboardMock();

    window.history.pushState({}, "", "/dashboard/student");
    render(<App />);

    expect(await screen.findByText("Твой рейтинг в группе")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Ира" }));

    expect(await screen.findByText("Котик участника: Ира")).toBeInTheDocument();
    expect(screen.getByAltText("Котик Scratch")).toBeInTheDocument();
  });
});
