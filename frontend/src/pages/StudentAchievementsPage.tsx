import { useEffect, useState } from "react";

import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import type {
  StudentAchievementsResponse,
  StudentBadgeItem,
  StudentStreakResponse,
} from "../types/achievements";

function formatAwardedAt(value: string): string {
  const date = new Date(value);
  return date.toLocaleDateString("ru-RU", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

export default function StudentAchievementsPage() {
  const { token } = useAuth();
  const [badges, setBadges] = useState<StudentBadgeItem[]>([]);
  const [streak, setStreak] = useState<StudentStreakResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!token) {
      return;
    }

    Promise.all([
      apiFetch<StudentAchievementsResponse>("/achievements/student", {
        headers: { Authorization: `Bearer ${token}` },
      }),
      apiFetch<StudentStreakResponse>("/achievements/student/streak", {
        headers: { Authorization: `Bearer ${token}` },
      }),
    ])
      .then(([achievements, streakData]) => {
        setBadges(achievements.badges);
        setStreak(streakData);
      })
      .finally(() => setLoading(false));
  }, [token]);

  return (
    <RoleLayout title="Мои достижения">
      {loading ? (
        <p className="text-sm text-slate-600">Загрузка достижений...</p>
      ) : (
        <div className="space-y-4">
          <section className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-orange-200 bg-orange-50 p-4">
              <p className="text-xs uppercase tracking-wide text-orange-700">Текущая серия</p>
              <p className="text-3xl font-bold text-orange-900">{streak?.current_streak ?? 0}</p>
              <p className="text-xs text-orange-700">дней подряд</p>
            </div>
            <div className="rounded-xl border border-sky-200 bg-sky-50 p-4">
              <p className="text-xs uppercase tracking-wide text-sky-700">Лучшая серия</p>
              <p className="text-3xl font-bold text-sky-900">{streak?.longest_streak ?? 0}</p>
              <p className="text-xs text-sky-700">дней подряд</p>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <p className="text-sm font-semibold text-slate-900">Полученные бейджи</p>
            {badges.length === 0 ? (
              <p className="mt-2 text-sm text-slate-600">Пока нет бейджей. Выполни первое задание и возвращайся.</p>
            ) : (
              <ul className="mt-3 grid gap-3 sm:grid-cols-2">
                {badges.map((badge) => (
                  <li key={`${badge.code}-${badge.awarded_at}`} className="rounded-xl border border-emerald-200 bg-white p-3">
                    <div className="flex items-start gap-3">
                      <div className="text-3xl" aria-hidden="true">
                        {badge.icon}
                      </div>
                      <div className="space-y-1">
                        <p className="font-semibold text-slate-900">{badge.title}</p>
                        <p className="text-sm text-slate-700">{badge.description}</p>
                        <p className="text-xs text-slate-500">Получен: {formatAwardedAt(badge.awarded_at)}</p>
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </RoleLayout>
  );
}
