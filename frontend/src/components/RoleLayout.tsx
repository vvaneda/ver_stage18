import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import { dashboardPathByRole } from "../lib/role";

export default function RoleLayout({ title, children }: { title: string; children: ReactNode }) {
  const { user, logout } = useAuth();

  if (!user) {
    return null;
  }

  return (
    <main className="min-h-screen bg-slate-100 px-6 py-8 text-slate-900">
      <section className="mx-auto max-w-5xl">
        <header className="mb-6 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-xl font-bold">{title}</h1>
              <p className="text-sm text-slate-600">{user.email} ({user.role})</p>
            </div>
            <div className="flex gap-2">
              <Link
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                to={dashboardPathByRole(user.role)}
              >
                {user.role === "student" ? "Мой курс" : "Кабинет"}
              </Link>
              <Link className="rounded-lg border border-slate-300 px-3 py-2 text-sm" to="/profile">
                Мой профиль
              </Link>
              {user.role !== "student" ? (
                <Link className="rounded-lg border border-slate-300 px-3 py-2 text-sm" to="/courses">
                  Курсы
                </Link>
              ) : null}
              {user.role === "teacher" ? (
                <Link className="rounded-lg border border-slate-300 px-3 py-2 text-sm" to="/teacher/submissions">
                  Проверка работ
                </Link>
              ) : null}
              <button
                type="button"
                onClick={logout}
                className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white"
              >
                Выйти
              </button>
            </div>
          </div>
        </header>

        <section className="rounded-xl bg-white p-6 shadow-sm ring-1 ring-slate-200">{children}</section>
      </section>
    </main>
  );
}
