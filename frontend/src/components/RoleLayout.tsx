import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useLocation } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import { dashboardPathByRole } from "../lib/role";
import type { StudentBadgePopupResponse } from "../types/achievements";

export default function RoleLayout({ title, children }: { title: string; children: ReactNode }) {
  const { user, token, logout } = useAuth();
  const location = useLocation();
  const [popupItems, setPopupItems] = useState<Array<{ id: string; title: string; icon: string }>>([]);

  const popupEnabled = useMemo(() => user?.role === "student" && Boolean(token), [token, user?.role]);

  useEffect(() => {
    if (!popupEnabled || !token || !user) {
      return;
    }

    let alive = true;

    const fetchNewBadges = async () => {
      try {
        const response = await apiFetch<StudentBadgePopupResponse>("/achievements/student/new", {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!alive || response.items.length === 0) {
          return;
        }
        const now = Date.now();
        setPopupItems((prev) => [
          ...prev,
          ...response.items.map((item, index) => ({
            id: `${item.code}-${now}-${index}`,
            title: item.title,
            icon: item.icon,
          })),
        ]);
      } catch {
        // Silent fallback: popup system must not break the page.
      }
    };

    fetchNewBadges();
    const timer = window.setInterval(fetchNewBadges, 15000);

    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [popupEnabled, token, location.pathname]);

  useEffect(() => {
    if (popupItems.length === 0) {
      return;
    }

    const first = popupItems[0];
    const timer = window.setTimeout(() => {
      setPopupItems((prev) => prev.filter((item) => item.id !== first.id));
    }, 3500);

    return () => window.clearTimeout(timer);
  }, [popupItems]);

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
              {user.role === "student" ? (
                <Link className="rounded-lg border border-slate-300 px-3 py-2 text-sm" to="/dashboard/student/shop">
                  Магазин
                </Link>
              ) : null}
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
      {popupItems.length > 0 ? (
        <aside className="fixed right-4 top-4 z-50 flex w-72 flex-col gap-2">
          {popupItems.map((item) => (
            <div key={item.id} className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 shadow-lg">
              <p className="text-xs font-semibold uppercase tracking-wide text-emerald-700">Новый бейдж</p>
              <p className="mt-1 text-sm font-semibold text-emerald-900">
                <span className="mr-2" aria-hidden="true">
                  {item.icon}
                </span>
                {item.title}
              </p>
            </div>
          ))}
        </aside>
      ) : null}
    </main>
  );
}
