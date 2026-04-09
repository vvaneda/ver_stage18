import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";

import App from "./App";

function mockFetchByPath(handlers: Record<string, unknown>) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const path = new URL(url).pathname;
    const method = (init?.method ?? "GET").toUpperCase();
    const key = `${method} ${path}`;

    if (!(key in handlers)) {
      throw new Error(`No mock handler for ${key}`);
    }

    const payload = handlers[key];
    const ok = !(
      payload &&
      typeof payload === "object" &&
      "status" in (payload as Record<string, unknown>) &&
      Number((payload as Record<string, unknown>).status) >= 400
    );

    return {
      ok,
      status: payload && typeof payload === "object" && "status" in (payload as Record<string, unknown>)
        ? Number((payload as Record<string, unknown>).status)
        : 200,
      json: async () => {
        if (payload && typeof payload === "object" && "body" in (payload as Record<string, unknown>)) {
          return (payload as Record<string, unknown>).body;
        }
        return payload;
      },
    } as Response;
  });
}

describe("Auth forms", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders login form on /login", () => {
    window.history.pushState({}, "", "/login");
    render(<App />);

    expect(screen.getByRole("heading", { name: "Вход" })).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toBeInTheDocument();
    expect(screen.getByLabelText("Пароль")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Войти" })).toBeInTheDocument();
  });

  it("renders register form on /register", () => {
    window.history.pushState({}, "", "/register");
    render(<App />);

    expect(screen.getByRole("heading", { name: "Регистрация" })).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toBeInTheDocument();
    expect(screen.getByLabelText("Пароль")).toBeInTheDocument();
    expect(screen.getByLabelText("Роль")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Зарегистрироваться" })).toBeInTheDocument();
  });
});

describe("Role dashboards and join flow", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("shows student join flow", async () => {
    localStorage.setItem("auth_token", "student-token");
    mockFetchByPath({
      "GET /auth/me": { id: 1, email: "s@example.com", role: "student" },
      "GET /groups/student": { group: null },
      "POST /groups/join": { id: 10, name: "4A", join_code: "A1B2C3D4" },
    });

    window.history.pushState({}, "", "/dashboard/student");
    render(<App />);

    expect(await screen.findByText("Код приглашения")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Код приглашения"), { target: { value: "A1B2C3D4" } });
    fireEvent.click(screen.getByRole("button", { name: "Вступить в группу" }));

    expect(await screen.findByText("Вы состоите в группе.")).toBeInTheDocument();
  });

  it("redirects /app to teacher dashboard", async () => {
    localStorage.setItem("auth_token", "teacher-token");
    mockFetchByPath({
      "GET /auth/me": { id: 2, email: "t@example.com", role: "teacher" },
      "GET /groups/teacher": [],
    });

    window.history.pushState({}, "", "/app");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Кабинет учителя" })).toBeInTheDocument();
  });

  it("renders admin dashboard", async () => {
    localStorage.setItem("auth_token", "admin-token");
    mockFetchByPath({
      "GET /auth/me": { id: 3, email: "a@example.com", role: "admin" },
    });

    window.history.pushState({}, "", "/dashboard/admin");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Кабинет администратора" })).toBeInTheDocument();
  });

  it("renders student course structure", async () => {
    localStorage.setItem("auth_token", "student-token");
    mockFetchByPath({
      "GET /auth/me": { id: 4, email: "student@example.com", role: "student" },
      "GET /courses": [
        {
          id: 11,
          title: "Scratch Start",
          description: "Basics",
          status: "published",
          author_id: 2,
        },
      ],
      "GET /courses/11": {
        id: 11,
        title: "Scratch Start",
        description: "Basics",
        status: "published",
        author_id: 2,
        modules: [
          {
            id: 101,
            title: "Module A",
            description: null,
            order: 1,
            status: "published",
            lessons: [
              {
                id: 1001,
                title: "Lesson 1",
                description: null,
                order: 1,
                status: "published",
              },
            ],
          },
        ],
      },
    });

    window.history.pushState({}, "", "/courses");
    render(<App />);

    expect(await screen.findByText("Структура курса: Scratch Start")).toBeInTheDocument();
    expect(screen.getByText("1. Module A")).toBeInTheDocument();
    expect(screen.getByText("1. Lesson 1 (published)")).toBeInTheDocument();
  });

  it("shows create course button in teacher profile", async () => {
    localStorage.setItem("auth_token", "teacher-token");
    mockFetchByPath({
      "GET /auth/me": { id: 7, email: "teacher@example.com", role: "teacher" },
      "GET /profile/me": {
        id: 7,
        email: "teacher@example.com",
        role: "teacher",
        full_name: "Teacher Name",
        student_grade: null,
        teacher_subject: "Informatics",
        admin_note: null,
      },
    });

    window.history.pushState({}, "", "/profile");
    render(<App />);

    expect(await screen.findByRole("link", { name: "Создать курс" })).toBeInTheDocument();
  });

  it("shows module and lesson management controls for teacher", async () => {
    localStorage.setItem("auth_token", "teacher-token");
    mockFetchByPath({
      "GET /auth/me": { id: 9, email: "teacher2@example.com", role: "teacher" },
      "GET /courses": [
        {
          id: 77,
          title: "Teacher Course",
          description: null,
          status: "draft",
          author_id: 9,
        },
      ],
      "GET /courses/77": {
        id: 77,
        title: "Teacher Course",
        description: null,
        status: "draft",
        author_id: 9,
        modules: [
          {
            id: 501,
            title: "Module Manage",
            description: null,
            order: 1,
            status: "draft",
            lessons: [
              {
                id: 801,
                title: "Lesson Manage",
                description: null,
                order: 1,
                status: "draft",
              },
            ],
          },
        ],
      },
    });

    window.history.pushState({}, "", "/courses");
    render(<App />);

    expect(await screen.findByRole("button", { name: "Сохранить модуль" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Удалить модуль" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Сохранить урок" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Удалить урок" })).toBeInTheDocument();
  });

  it("navigates lesson steps for student", async () => {
    localStorage.setItem("auth_token", "student-token");

    let phase: "not_started" | "in_progress_first" | "in_progress_second" | "completed" = "not_started";

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input.toString();
      const path = new URL(url).pathname;
      const method = (init?.method ?? "GET").toUpperCase();

      if (method === "GET" && path === "/auth/me") {
        return { ok: true, status: 200, json: async () => ({ id: 20, email: "s2@example.com", role: "student" }) } as Response;
      }

      if (method === "GET" && path === "/lessons/42") {
        return { ok: true, status: 200, json: async () => ({ id: 42, title: "Lesson Flow" }) } as Response;
      }

      if (method === "GET" && path === "/lessons/42/learn") {
        if (phase === "not_started") {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              lesson_id: 42,
              lesson_title: "Lesson Flow",
              total_steps: 2,
              status: "not_started",
              current_step_index: 0,
              completed_steps_count: 0,
              current_step: null,
              steps: [],
            }),
          } as Response;
        }

        if (phase === "in_progress_first") {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              lesson_id: 42,
              lesson_title: "Lesson Flow",
              total_steps: 2,
              status: "in_progress",
              current_step_index: 0,
              completed_steps_count: 0,
              current_step: {
                id: 1,
                lesson_id: 42,
                title: "Step 1",
                block_type: "text",
                content: "First content",
                media_url: null,
                media_size: "medium",
                order: 0,
              },
              steps: [],
            }),
          } as Response;
        }

        if (phase === "in_progress_second") {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              lesson_id: 42,
              lesson_title: "Lesson Flow",
              total_steps: 2,
              status: "in_progress",
              current_step_index: 1,
              completed_steps_count: 1,
              current_step: {
                id: 2,
                lesson_id: 42,
                title: "Step 2",
                block_type: "text",
                content: "Second content",
                media_url: null,
                media_size: "medium",
                order: 1,
              },
              steps: [],
            }),
          } as Response;
        }

        return {
          ok: true,
          status: 200,
          json: async () => ({
            lesson_id: 42,
            lesson_title: "Lesson Flow",
            total_steps: 2,
            status: "completed",
            current_step_index: 1,
            completed_steps_count: 2,
            current_step: {
              id: 2,
              lesson_id: 42,
              title: "Step 2",
              block_type: "text",
              content: "Second content",
              media_url: null,
              media_size: "medium",
              order: 1,
            },
            steps: [],
          }),
        } as Response;
      }

      if (method === "POST" && path === "/lessons/42/start") {
        phase = "in_progress_first";
        return {
          ok: true,
          status: 200,
          json: async () => ({
            lesson_id: 42,
            status: "in_progress",
            current_step_index: 0,
            completed_steps_count: 0,
            total_steps: 2,
            completed: false,
          }),
        } as Response;
      }

      if (method === "POST" && path === "/lessons/42/next") {
        phase = phase === "in_progress_first" ? "in_progress_second" : "completed";
        return {
          ok: true,
          status: 200,
          json: async () => ({
            lesson_id: 42,
            status: phase === "completed" ? "completed" : "in_progress",
            current_step_index: phase === "completed" ? 1 : 1,
            completed_steps_count: phase === "completed" ? 2 : 1,
            total_steps: 2,
            completed: phase === "completed",
          }),
        } as Response;
      }

      throw new Error(`No mock handler for ${method} ${path}`);
    });

    window.history.pushState({}, "", "/lessons/42");
    render(<App />);

    expect(await screen.findByRole("button", { name: "Начать урок" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Начать урок" }));
    expect(await screen.findByText("Step 1")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Следующий шаг" }));
    expect(await screen.findByText("Step 2")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Следующий шаг" }));
    expect(await screen.findByText(/Урок завершён/)).toBeInTheDocument();
  });
});
