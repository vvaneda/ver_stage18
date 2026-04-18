import { render, screen, waitFor } from "@testing-library/react";
import { vi } from "vitest";

import App from "../App";

type Handler = {
  status?: number;
  body: unknown;
};

function mockFetchWithQueue(routes: Record<string, Handler | Handler[]>) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = (init?.method ?? "GET").toUpperCase();
    const key = `${method} ${new URL(url).pathname}`;
    const route = routes[key];

    if (!route) {
      throw new Error(`No mock handler for ${key}`);
    }

    const picked = Array.isArray(route) ? route.shift() : route;
    if (!picked) {
      throw new Error(`No queued mock payload for ${key}`);
    }

    const status = picked.status ?? 200;
    return {
      ok: status < 400,
      status,
      json: async () => picked.body,
    } as Response;
  });
}

describe("Student achievements", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("renders achievements page with streak and earned badges", async () => {
    localStorage.setItem("auth_token", "student-token");
    mockFetchWithQueue({
      "GET /auth/me": { body: { id: 1, email: "student@example.com", role: "student" } },
      "GET /achievements/student/new": { body: { items: [] } },
      "GET /achievements/student": {
        body: {
          badges: [
            {
              code: "lesson_first",
              title: "Первый урок",
              description: "Заверши первый урок.",
              icon: "📘",
              awarded_at: "2026-04-17T10:00:00Z",
            },
          ],
        },
      },
      "GET /achievements/student/streak": {
        body: { current_streak: 3, longest_streak: 7, last_activity_date: "2026-04-17" },
      },
    });

    window.history.pushState({}, "", "/dashboard/student/achievements");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Мои достижения" })).toBeInTheDocument();
    expect(await screen.findByText("Первый урок")).toBeInTheDocument();
    expect(screen.getByText("Текущая серия")).toBeInTheDocument();
    expect(screen.getByText("Лучшая серия")).toBeInTheDocument();
    expect(screen.getByText(/Заверши первый урок/)).toBeInTheDocument();
  });

  it("shows popup only for new badges once", async () => {
    localStorage.setItem("auth_token", "student-token");
    mockFetchWithQueue({
      "GET /auth/me": [
        { body: { id: 1, email: "student@example.com", role: "student" } },
        { body: { id: 1, email: "student@example.com", role: "student" } },
      ],
      "GET /groups/student": [
        { body: { group: null } },
        { body: { group: null } },
      ],
      "GET /cabinet/student/progress": [
        {
          body: {
            total_tasks: 0,
            completed_tasks: 0,
            progress_percent: 0,
            level: 1,
            total_xp: 0,
            spent_xp: 0,
            available_xp: 0,
            effective_xp: 0,
            current_level_xp: 0,
            next_level_xp: 100,
            tasks: [],
            achievements: [],
            motivational_message: "start",
          },
        },
        {
          body: {
            total_tasks: 0,
            completed_tasks: 0,
            progress_percent: 0,
            level: 1,
            total_xp: 0,
            spent_xp: 0,
            available_xp: 0,
            effective_xp: 0,
            current_level_xp: 0,
            next_level_xp: 100,
            tasks: [],
            achievements: [],
            motivational_message: "start",
          },
        },
      ],
      "GET /achievements/student/new": [
        {
          body: {
            items: [
              {
                code: "quiz_first",
                title: "Квиз-старт",
                description: "Реши первый квиз правильно.",
                icon: "🧠",
                awarded_at: "2026-04-17T10:00:00Z",
              },
            ],
          },
        },
        { body: { items: [] } },
      ],
    });

    window.history.pushState({}, "", "/dashboard/student");
    const first = render(<App />);

    expect(await screen.findByText("Новый бейдж")).toBeInTheDocument();
    expect(screen.getByText("Квиз-старт")).toBeInTheDocument();

    first.unmount();

    window.history.pushState({}, "", "/dashboard/student");
    render(<App />);

    await waitFor(() => {
      expect(screen.queryByText("Квиз-старт")).not.toBeInTheDocument();
    });
  });
});
