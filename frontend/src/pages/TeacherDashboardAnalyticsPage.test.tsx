import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";

import App from "../App";

function installTeacherAnalyticsMock() {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const path = new URL(url).pathname;
    const method = (init?.method ?? "GET").toUpperCase();

    if (method === "GET" && path === "/auth/me") {
      return { ok: true, status: 200, json: async () => ({ id: 1, email: "t@example.com", role: "teacher" }) } as Response;
    }
    if (method === "GET" && path === "/groups/teacher") {
      return {
        ok: true,
        status: 200,
        json: async () => [
          {
            id: 7,
            name: "4Б",
            join_code: "ABCD1234",
            assigned_course_id: 12,
            assigned_course_title: "Scratch",
            assigned_course_banner_url: null,
          },
        ],
      } as Response;
    }
    if (method === "GET" && path === "/courses") {
      return {
        ok: true,
        status: 200,
        json: async () => [{ id: 12, title: "Scratch", description: "", status: "published", author_id: 1 }],
      } as Response;
    }
    if (method === "GET" && path === "/groups/teacher/7/members") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          id: 7,
          name: "4Б",
          join_code: "ABCD1234",
          students: [{ id: 22, email: "s@example.com", full_name: "Ира", student_grade: 3 }],
        }),
      } as Response;
    }
    if (method === "GET" && path === "/groups/teacher/7/progress") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          group_id: 7,
          group_name: "4Б",
          students_count: 1,
          group_average_progress_percent: 66,
          students: [
            {
              student_id: 22,
              student_email: "s@example.com",
              student_name: "Ира",
              average_progress_percent: 66,
              courses: [
                {
                  course_id: 12,
                  course_title: "Scratch",
                  progress_percent: 66,
                  completed_lessons_count: 2,
                  total_lessons_count: 3,
                },
              ],
            },
          ],
        }),
      } as Response;
    }
    if (method === "GET" && path === "/leaderboards/groups/7") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          group_id: 7,
          group_name: "4Б",
          participants_count: 1,
          entries: [
            {
              user_id: 22,
              nickname: "Ира",
              avatar: "🐼",
              rank: 1,
              score: 0.7812,
              xp_norm: 0.8,
              progress_norm: 0.66,
              activity_norm: 0.9,
            },
          ],
          last_calculated_at: "2026-04-19T10:00:00Z",
        }),
      } as Response;
    }
    if (method === "GET" && path === "/teacher-analytics/groups/7/engagement") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          group_id: 7,
          group_name: "4Б",
          window_days: 14,
          students_count: 1,
          average_m_f: 61.2,
          high_risk_students: 0,
          students: [
            {
              student_id: 22,
              student_name: "Ира",
              student_email: "s@example.com",
              progress_percent: 66,
              m_f: 61.2,
              m_lin: 0.59,
              category: "moderate",
              risk_level: "medium",
              risk_flags: ["M_f ниже 45: риск снижения вовлеченности"],
            },
          ],
        }),
      } as Response;
    }
    if (method === "GET" && path === "/teacher-analytics/groups/7/students/22") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          student_id: 22,
          student_name: "Ира",
          student_email: "s@example.com",
          group_id: 7,
          group_name: "4Б",
          progress_percent: 66,
          m_f: 61.2,
          m_lin: 0.59,
          category: "moderate",
          category_label: "умеренная вовлеченность",
          components: {
            b: 0.56,
            c: 0.62,
            e: 0.58,
            b1: 0.5,
            b2: 0.7,
            b3: 0.4,
            c1: 0.7,
            c2: 0.55,
            c3: 0.6,
            e1: 0.6,
            e2: 0.4,
            e3: 0.7,
          },
          risk_level: "medium",
          risk_flags: ["Низкий B при нормальном/высоком E"],
          interpretation: ["Ученик активен, но освоение материала пока ниже ожидаемого."],
          trend: [
            { window_start: "2026-04-01", window_end: "2026-04-14", computed_at: "2026-04-14T10:00:00Z", m_f: 58.2, category: "moderate" },
            { window_start: "2026-04-02", window_end: "2026-04-15", computed_at: "2026-04-15T10:00:00Z", m_f: 61.2, category: "moderate" },
          ],
          recent_submissions: [
            { submission_id: 11, task_id: 9, lesson_id: 4, status: "checked", result: "pass", score: 80, created_at: "2026-04-15T09:00:00Z" },
          ],
          recent_quiz_attempts: [
            { attempt_id: 42, lesson_id: 4, quiz_id: 3, is_correct: true, attempt_number: 2, created_at: "2026-04-15T09:30:00Z" },
          ],
        }),
      } as Response;
    }

    throw new Error(`No mock for ${method} ${path}`);
  });
}

function installTeacherGroupManagementMock() {
  let groups = [
    {
      id: 7,
      name: "4Б",
      join_code: "ABCD1234",
      assigned_course_id: 12,
      assigned_course_title: "Scratch",
      assigned_course_banner_url: null,
    },
  ];
  let students = [
    { id: 22, email: "s1@example.com", full_name: "Ира", student_grade: 3 },
    { id: 23, email: "s2@example.com", full_name: "Миша", student_grade: 3 },
  ];

  vi.spyOn(globalThis, "fetch").mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const path = new URL(url).pathname;
    const method = (init?.method ?? "GET").toUpperCase();

    if (method === "GET" && path === "/auth/me") {
      return { ok: true, status: 200, json: async () => ({ id: 1, email: "t@example.com", role: "teacher" }) } as Response;
    }
    if (method === "GET" && path === "/groups/teacher") {
      return { ok: true, status: 200, json: async () => groups } as Response;
    }
    if (method === "DELETE" && path === "/groups/teacher/7/students/22") {
      students = students.filter((item) => item.id !== 22);
      return { ok: true, status: 200, json: async () => ({ detail: "Student removed from group" }) } as Response;
    }
    if (method === "DELETE" && path === "/groups/teacher/7") {
      groups = [];
      students = [];
      return { ok: true, status: 200, json: async () => ({ detail: "Group deleted" }) } as Response;
    }
    if (method === "GET" && path === "/groups/teacher/7/members") {
      return {
        ok: true,
        status: 200,
        json: async () => ({ id: 7, name: "4Б", join_code: "ABCD1234", students }),
      } as Response;
    }
    if (method === "GET" && path === "/groups/teacher/7/progress") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          group_id: 7,
          group_name: "4Б",
          students_count: students.length,
          group_average_progress_percent: 50,
          students: students.map((student) => ({
            student_id: student.id,
            student_email: student.email,
            student_name: student.full_name,
            average_progress_percent: 50,
            courses: [],
          })),
        }),
      } as Response;
    }
    if (method === "GET" && path === "/leaderboards/groups/7") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          group_id: 7,
          group_name: "4Б",
          participants_count: students.length,
          entries: students.map((student, index) => ({
            user_id: student.id,
            nickname: student.full_name,
            avatar: "🐼",
            rank: index + 1,
            score: 0.5,
            xp_norm: 0.5,
            progress_norm: 0.5,
            activity_norm: 0.5,
          })),
          last_calculated_at: "2026-04-19T10:00:00Z",
        }),
      } as Response;
    }
    if (method === "GET" && path === "/teacher-analytics/groups/7/engagement") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          group_id: 7,
          group_name: "4Б",
          window_days: 14,
          students_count: students.length,
          average_m_f: 50,
          high_risk_students: 0,
          students: students.map((student) => ({
            student_id: student.id,
            student_name: student.full_name,
            student_email: student.email,
            progress_percent: 50,
            m_f: 50,
            m_lin: 0.5,
            category: "moderate",
            risk_level: "low",
            risk_flags: [],
          })),
        }),
      } as Response;
    }
    if (method === "GET" && path.startsWith("/teacher-analytics/groups/7/students/")) {
      const studentId = Number(path.split("/").pop());
      const student = students.find((item) => item.id === studentId);
      if (!student) {
        return { ok: false, status: 404, json: async () => ({ detail: "Not found" }) } as Response;
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          student_id: student.id,
          student_name: student.full_name,
          student_email: student.email,
          group_id: 7,
          group_name: "4Б",
          progress_percent: 50,
          m_f: 50,
          m_lin: 0.5,
          category: "moderate",
          category_label: "умеренная вовлеченность",
          components: { b: 0.5, c: 0.5, e: 0.5, b1: 0.5, b2: 0.5, b3: 0.5, c1: 0.5, c2: 0.5, c3: 0.5, e1: 0.5, e2: 0.5, e3: 0.5 },
          risk_level: "low",
          risk_flags: [],
          interpretation: [],
          trend: [],
          recent_submissions: [],
          recent_quiz_attempts: [],
        }),
      } as Response;
    }
    if (method === "GET" && path === "/courses") {
      return {
        ok: true,
        status: 200,
        json: async () => [{ id: 12, title: "Scratch", description: "", status: "published", author_id: 1 }],
      } as Response;
    }

    throw new Error(`No mock for ${method} ${path}`);
  });
}

describe("Teacher analytics dashboard", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders group analytics table and student card", async () => {
    localStorage.setItem("auth_token", "teacher-token");
    installTeacherAnalyticsMock();

    window.history.pushState({}, "", "/dashboard/teacher");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Кабинет учителя" })).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: "Состав" }));

    expect(await screen.findByText("Рейтинг внутри группы")).toBeInTheDocument();
    expect(screen.getAllByText("Ира").length).toBeGreaterThan(0);
    expect(screen.getByText("0.781")).toBeInTheDocument();

    expect(await screen.findByText("Аналитика вовлеченности группы")).toBeInTheDocument();
    expect(screen.getByText("61.20")).toBeInTheDocument();
    expect(screen.getByText("Умеренная")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Открыть" }));
    expect(await screen.findByText(/Карточка ученика/)).toBeInTheDocument();
    expect(screen.getAllByText(/M_f:/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Компоненты M/)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "График динамики M_f" })).toBeInTheDocument();
    expect(screen.getByText(/Низкий B при нормальном/)).toBeInTheDocument();
  });

  it("allows teacher to remove student from group and delete group", async () => {
    localStorage.setItem("auth_token", "teacher-token");
    installTeacherGroupManagementMock();
    vi.spyOn(window, "confirm").mockReturnValue(true);

    window.history.pushState({}, "", "/dashboard/teacher");
    render(<App />);

    fireEvent.click(await screen.findByRole("button", { name: "Состав" }));
    expect(await screen.findByText(/Состав группы: 4Б/)).toBeInTheDocument();
    expect(screen.getByText(/Ира \(s1@example.com\)/)).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: "Удалить из группы" })[0]);
    expect(await screen.findByText("Ученик удалён из группы.")).toBeInTheDocument();
    expect(screen.queryByText(/Ира \(s1@example.com\)/)).not.toBeInTheDocument();
    expect(screen.getByText(/Миша \(s2@example.com\)/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Удалить группу" }));
    expect(await screen.findByText("Группа удалена.")).toBeInTheDocument();
    expect(screen.getByText("Групп пока нет.")).toBeInTheDocument();
    expect(screen.queryByText(/Состав группы:/)).not.toBeInTheDocument();
  });
});
