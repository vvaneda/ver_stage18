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
      "GET /cabinet/student/progress": {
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
      "GET /achievements/student/new": { items: [] },
      "POST /groups/join": { id: 10, name: "4A", join_code: "A1B2C3D4" },
    });

    window.history.pushState({}, "", "/dashboard/student");
    render(<App />);

    expect(await screen.findByText("Код приглашения")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Код приглашения"), { target: { value: "A1B2C3D4" } });
    fireEvent.click(screen.getByRole("button", { name: "Вступить в группу" }));

    expect(await screen.findByText(/Вы состоите в группе/i)).toBeInTheDocument();
  });

  it("redirects /app to teacher dashboard", async () => {
    localStorage.setItem("auth_token", "teacher-token");
    mockFetchByPath({
      "GET /auth/me": { id: 2, email: "t@example.com", role: "teacher" },
      "GET /groups/teacher": [],
      "GET /courses": [],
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
                completed_steps_count: 2,
                total_steps: 2,
                is_completed: true,
                is_unlocked: true,
                progress_percent: 100,
              },
            ],
          },
        ],
        progress_percent: 100,
        completed_lessons_count: 1,
        total_lessons_count: 1,
      },
    });

    window.history.pushState({}, "", "/courses");
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: /Scratch Start/i }));
    expect(await screen.findByText("1. Module A")).toBeInTheDocument();
    expect(screen.getByText("1. Lesson 1")).toBeInTheDocument();
    expect(screen.getByLabelText("Пройдено шагов: 2 из 2")).toBeInTheDocument();
    expect(screen.queryByText(/Прогресс курса:/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Прогресс урока:/)).not.toBeInTheDocument();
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

  it("shows hierarchical teacher editor and switches form by selected node", async () => {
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
      "GET /lessons/801/steps": [],
      "GET /lessons/801/quizzes/manage": [],
    });

    window.history.pushState({}, "", "/courses");
    render(<App />);

    expect(await screen.findByText("Структура курса")).toBeInTheDocument();
    expect(screen.getByText("Навигация")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Сохранить курс" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Удалить курс Teacher Course/i })).toBeInTheDocument();
    expect(screen.getByText("Добавьте первый шаг.")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Модуль: Module Manage/i }));
    expect(await screen.findByRole("button", { name: "Сохранить модуль" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Удалить модуль" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Урок: Lesson Manage/i }));
    expect(await screen.findByRole("button", { name: "Сохранить урок" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Удалить урок" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "+ Шаг" }));
    expect(await screen.findByPlaceholderText("Заголовок шага")).toBeInTheDocument();
    const stepTitleInput = screen.getByPlaceholderText("Заголовок шага");
    const stepForm = stepTitleInput.closest("form");
    if (!stepForm) {
      throw new Error("Step form not found");
    }
    const stepType = stepForm.querySelector("select");
    if (!stepType) {
      throw new Error("Step type select not found");
    }
    fireEvent.change(stepType, { target: { value: "quiz" } });
    expect(await screen.findByPlaceholderText("Текст вопроса")).toBeInTheDocument();
    expect(screen.getByText(/\+ Добавить вариант/)).toBeInTheDocument();
  });

  it("shows locked next lesson for student progress flow", async () => {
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
        progress_percent: 50,
        completed_lessons_count: 1,
        total_lessons_count: 2,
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
                completed_steps_count: 1,
                total_steps: 1,
                is_completed: true,
                is_unlocked: true,
                progress_percent: 100,
              },
              {
                id: 1002,
                title: "Lesson 2",
                description: null,
                order: 2,
                status: "published",
                completed_steps_count: 0,
                total_steps: 1,
                is_completed: false,
                is_unlocked: false,
                progress_percent: 0,
              },
            ],
          },
        ],
      },
    });

    window.history.pushState({}, "", "/courses");
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: /Scratch Start/i }));
    expect(await screen.findByText(/Lesson 2/)).toBeInTheDocument();
    expect(screen.getByText("Урок пока закрыт")).toBeInTheDocument();
    expect(screen.getByLabelText("Пройдено шагов: 0 из 1")).toBeInTheDocument();
  });

  it("renders teacher submissions page with attempt history", async () => {
    localStorage.setItem("auth_token", "teacher-token");
    mockFetchByPath({
      "GET /auth/me": { id: 2, email: "teacher@example.com", role: "teacher" },
      "GET /groups/teacher": [{ id: 50, name: "4A", join_code: "ABCD1234" }],
      "GET /scratch-submissions": [
        {
          id: 9002,
          attempt_number: 2,
          user_id: 101,
          student_name: "Петя",
          group_id: 50,
          group_name: "4A",
          lesson_id: 200,
          lesson_title: "Урок Scratch",
          task_id: 300,
          task_title: "Сделай анимацию",
          status: "submitted",
          result: "needs_review",
          score: null,
          created_at: "2026-04-12T10:00:00Z",
          reviewed_at: null,
        },
      ],
      "GET /scratch-submissions/9002": {
        id: 9002,
        attempt_number: 2,
        user_id: 101,
        student_name: "Петя",
        student_email: "petya@example.com",
        group_id: 50,
        group_name: "4A",
        lesson_id: 200,
        lesson_title: "Урок Scratch",
        task_id: 300,
        task_title: "Сделай анимацию",
        task_content: "<p>Собери анимацию и добавь цикл.</p>",
        task_type: "scratch_creative",
        status: "submitted",
        result: "needs_review",
        score: null,
        feedback: "Ожидает проверки",
        reviewed_by_id: null,
        reviewed_by_name: null,
        project_data: {
          targets: [
            {
              name: "Sprite1",
              blocks: {
                a: { opcode: "event_whenflagclicked", topLevel: true, next: "b" },
                b: { opcode: "motion_movesteps", topLevel: false, next: null },
              },
            },
          ],
          meta: { semver: "3.0.0" },
        },
        created_at: "2026-04-12T10:00:00Z",
        reviewed_at: null,
      },
      "GET /scratch-submissions/9002/history": {
        task_id: 300,
        user_id: 101,
        attempts: [
          {
            id: 9002,
            user_id: 101,
            task_id: 300,
            status: "submitted",
            result: "needs_review",
            feedback: "Ожидает проверки",
            score: null,
            reviewed_by_id: null,
            reviewed_at: null,
            attempt_number: 2,
            created_at: "2026-04-12T10:00:00Z",
          },
          {
            id: 9001,
            user_id: 101,
            task_id: 300,
            status: "submitted",
            result: "needs_review",
            feedback: "Ожидает проверки",
            score: null,
            reviewed_by_id: null,
            reviewed_at: null,
            attempt_number: 1,
            created_at: "2026-04-12T09:00:00Z",
          },
        ],
      },
    });

    window.history.pushState({}, "", "/teacher/submissions");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Проверка Scratch-работ" })).toBeInTheDocument();
    expect(await screen.findByText("Попытка #2")).toBeInTheDocument();
    expect(await screen.findByText("История попыток")).toBeInTheDocument();
    expect(await screen.findByText("Что нужно было сделать")).toBeInTheDocument();
    expect(screen.getByText("Собери анимацию и добавь цикл.")).toBeInTheDocument();
    expect(screen.getByText("Код проекта (понятный вид)")).toBeInTheDocument();
    expect(screen.getByText(/#1 · Отправлено · Нужно доработать/)).toBeInTheDocument();
  });

  it("renders scratch lesson step with embedded editor smoke", async () => {
    localStorage.setItem("auth_token", "student-token");
    mockFetchByPath({
      "GET /auth/me": { id: 42, email: "student@example.com", role: "student" },
      "GET /lessons/100": { id: 100, title: "Lesson Scratch" },
      "GET /lessons/100/learn": {
        lesson_id: 100,
        lesson_title: "Lesson Scratch",
        total_steps: 1,
        total_items: 1,
        status: "in_progress",
        current_step_index: 0,
        completed_steps_count: 0,
        completed_items_count: 0,
        total_quizzes: 0,
        completed_quizzes_count: 0,
        progress_percent: 0,
        task_progress_percent: 0,
        current_item_type: "step",
        current_item_id: 501,
        current_step: {
          id: 501,
          lesson_id: 100,
          title: "Scratch Task",
          block_type: "scratch",
          content: "<p>Собери проект</p>",
          media_url: null,
          media_size: "medium",
          order: 0,
        },
        current_quiz: null,
        steps: [
          {
            id: 501,
            lesson_id: 100,
            title: "Scratch Task",
            block_type: "scratch",
            content: "<p>Собери проект</p>",
            media_url: null,
            media_size: "medium",
            order: 0,
          },
        ],
      },
      "GET /lessons/100/quizzes": [],
      "GET /lessons/100/scratch-steps/501/project": {
        lesson_id: 100,
        lesson_step_id: 501,
        student_id: 42,
        source: "template",
        project_json: { targets: [], monitors: [], extensions: [], meta: { semver: "3.0.0" } },
      },
      "GET /lessons/100/scratch-steps/501/submission/latest": {
        id: 77,
        user_id: 42,
        task_id: 501,
        status: "checked",
        result: "needs_review",
        feedback: "Добавь цикл и второй спрайт.",
        score: 65,
        created_at: "2026-04-12T11:00:00Z",
      },
    });

    window.history.pushState({}, "", "/lessons/100");
    render(<App />);

    expect(await screen.findByRole("heading", { name: /Урок: Lesson Scratch/i })).toBeInTheDocument();
    expect(await screen.findByTestId("scratch-editor-smoke")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Сохранить" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Загрузить" })).toBeInTheDocument();
    expect(screen.getByText("Результат: попробуй еще")).toBeInTheDocument();
    expect(screen.getByText("Комментарий: Добавь цикл и второй спрайт.")).toBeInTheDocument();
    expect(screen.getByText("Баллы: 65")).toBeInTheDocument();
  });

  it("navigates lesson steps and quiz flow for student", async () => {
    localStorage.setItem("auth_token", "student-token");

    let phase: "not_started" | "in_progress_first" | "in_progress_second" | "in_progress_quiz" | "completed" = "not_started";
    let quizAttempts = 0;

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
              total_items: 3,
              status: "not_started",
              current_step_index: 0,
              completed_steps_count: 0,
              completed_items_count: 0,
              total_quizzes: 1,
              completed_quizzes_count: 0,
              progress_percent: 0,
              task_progress_percent: 0,
              current_item_type: "step",
              current_item_id: 1,
              current_step: null,
              current_quiz: null,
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
              total_items: 3,
              status: "in_progress",
              current_step_index: 0,
              completed_steps_count: 0,
              completed_items_count: 0,
              total_quizzes: 1,
              completed_quizzes_count: 0,
              progress_percent: 0,
              task_progress_percent: 0,
              current_item_type: "step",
              current_item_id: 1,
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
              current_quiz: null,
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
              total_items: 3,
              status: "in_progress",
              current_step_index: 1,
              completed_steps_count: 1,
              completed_items_count: 1,
              total_quizzes: 1,
              completed_quizzes_count: 0,
              progress_percent: 25,
              task_progress_percent: 0,
              current_item_type: "step",
              current_item_id: 2,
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
              current_quiz: null,
              steps: [],
            }),
          } as Response;
        }

        if (phase === "in_progress_quiz") {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              lesson_id: 42,
              lesson_title: "Lesson Flow",
              total_steps: 2,
              total_items: 3,
              status: "in_progress",
              current_step_index: 2,
              completed_steps_count: 2,
              completed_items_count: 2,
              total_quizzes: 1,
              completed_quizzes_count: 0,
              progress_percent: 50,
              task_progress_percent: 0,
              current_item_type: "quiz",
              current_item_id: 10,
              current_step: null,
              current_quiz: {
                id: 10,
                lesson_id: 42,
                question: "2 + 2 = ?",
                hint: "Сложи два и два",
                image_url: null,
                order: 2,
                options: [
                  { id: 100, text: "3", order: 0 },
                  { id: 101, text: "4", order: 1 },
                ],
                attempts_count: quizAttempts,
                passed: false,
                last_result: null,
                last_selected_option_id: null,
                correct_option_id: null,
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
            total_items: 3,
            status: "completed",
            current_step_index: 2,
            completed_steps_count: 2,
            completed_items_count: 3,
            total_quizzes: 1,
            completed_quizzes_count: 1,
            progress_percent: 100,
            task_progress_percent: 100,
            current_item_type: "quiz",
            current_item_id: 10,
            current_step: null,
            current_quiz: null,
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
        phase = phase === "in_progress_first" ? "in_progress_second" : "in_progress_quiz";
        return {
          ok: true,
          status: 200,
          json: async () => ({
            lesson_id: 42,
            status: "in_progress",
            current_step_index: phase === "in_progress_second" ? 1 : 2,
            completed_steps_count: phase === "in_progress_second" ? 1 : 2,
            completed_quizzes_count: 0,
            progress_percent: phase === "in_progress_second" ? 25 : 50,
            total_steps: 2,
            total_quizzes: 1,
            completed: false,
          }),
        } as Response;
      }

      if (method === "GET" && path === "/lessons/42/quizzes") {
        return {
          ok: true,
          status: 200,
          json: async () => [
            {
              id: 10,
              lesson_id: 42,
              question: "2 + 2 = ?",
              hint: "Сложи два и два",
              image_url: null,
              order: 2,
              options: [
                { id: 100, text: "3", order: 0 },
                { id: 101, text: "4", order: 1 },
              ],
              attempts_count: quizAttempts,
              passed: phase === "completed",
              last_result: quizAttempts === 0 ? null : phase === "completed" ? "correct" : "incorrect",
              last_selected_option_id: quizAttempts === 0 ? null : phase === "completed" ? 101 : 100,
              last_selected_option_ids: quizAttempts === 0 ? [] : [phase === "completed" ? 101 : 100],
              correct_option_id: phase === "completed" ? 101 : null,
              correct_option_ids: [101],
            },
          ],
        } as Response;
      }

      if (method === "POST" && path === "/lessons/42/quizzes/10/submit") {
        const body = JSON.parse(String(init?.body ?? "{}")) as {
          selected_option_id?: number;
          selected_option_ids?: number[];
        };
        quizAttempts += 1;
        const selectedIds = body.selected_option_ids ?? [];
        const includesCorrect =
          selectedIds.length > 0 ? selectedIds.length === 1 && selectedIds[0] === 101 : body.selected_option_id === 101;
        if (includesCorrect) {
          phase = "completed";
          return {
            ok: true,
            status: 200,
            json: async () => ({
              quiz_id: 10,
              correct: true,
              attempt_number: quizAttempts,
              attempts_count: quizAttempts,
              passed: true,
              message: "Верно!",
              hint: null,
              lesson_progress: {
                lesson_id: 42,
                status: "completed",
                current_step_index: 1,
                completed_steps_count: 2,
                completed_quizzes_count: 1,
                progress_percent: 100,
                total_steps: 2,
                total_quizzes: 1,
                completed: true,
              },
            }),
          } as Response;
        }

        return {
          ok: true,
          status: 200,
          json: async () => ({
            quiz_id: 10,
            correct: false,
            attempt_number: quizAttempts,
            attempts_count: quizAttempts,
            passed: false,
            message: "Неверно, попробуйте ещё раз.",
            hint: quizAttempts >= 2 ? "Сложи два и два" : null,
            lesson_progress: {
              lesson_id: 42,
              status: "in_progress",
              current_step_index: 1,
              completed_steps_count: 1,
              completed_quizzes_count: 0,
              progress_percent: 25,
              total_steps: 2,
              total_quizzes: 1,
              completed: false,
            },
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
    expect(await screen.findByText("2 + 2 = ?")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("checkbox", { name: "4" }));
    fireEvent.click(screen.getByRole("button", { name: "Проверить ответ" }));
    expect(await screen.findByText(/Урок завершён/)).toBeInTheDocument();
  });
});
