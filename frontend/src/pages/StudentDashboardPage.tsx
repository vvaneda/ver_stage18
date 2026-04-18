import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import RoleLayout from "../components/RoleLayout";
import ScratchAvatarPreview from "../components/ScratchAvatarPreview";
import { useAuth } from "../context/AuthContext";
import { apiFetch, resolveApiAssetUrl } from "../lib/api";
import type { StudentAchievementsResponse, StudentBadgeItem, StudentStreakResponse } from "../types/achievements";
import type { StudentGamificationResponse } from "../types/gamification";
import type { StudentGroupInfo, TeacherGroup } from "../types/group";
import type { StudentLeaderboard } from "../types/leaderboard";
import type { AvatarAppearance } from "../types/shop";

function taskStatusClass(status: string): string {
  if (status === "выполнено") return "bg-emerald-100 text-emerald-800 border-emerald-300";
  if (status === "проверяется") return "bg-sky-100 text-sky-800 border-sky-300";
  if (status === "попробуй еще") return "bg-amber-100 text-amber-800 border-amber-300";
  if (status === "в процессе") return "bg-violet-100 text-violet-800 border-violet-300";
  return "bg-slate-100 text-slate-700 border-slate-300";
}

function formatAwardedAt(value: string): string {
  const date = new Date(value);
  return date.toLocaleDateString("ru-RU", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

export default function StudentDashboardPage() {
  const { token } = useAuth();

  const [group, setGroup] = useState<TeacherGroup | null>(null);
  const [joinCode, setJoinCode] = useState("");
  const [loading, setLoading] = useState(true);
  const [joining, setJoining] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [gamification, setGamification] = useState<StudentGamificationResponse | null>(null);
  const [badges, setBadges] = useState<StudentBadgeItem[]>([]);
  const [streak, setStreak] = useState<StudentStreakResponse | null>(null);
  const [leaderboard, setLeaderboard] = useState<StudentLeaderboard | null>(null);
  const [previewStudent, setPreviewStudent] = useState<{ userId: number; nickname: string } | null>(null);
  const [previewAppearance, setPreviewAppearance] = useState<AvatarAppearance | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [showAllAchievements, setShowAllAchievements] = useState(false);
  const [selectedAchievement, setSelectedAchievement] = useState<{
    title: string;
    icon: string;
    levelText: string;
    progressText: string;
    description: string;
    unlocked: boolean;
  } | null>(null);

  useEffect(() => {
    if (!token) {
      return;
    }

    Promise.all([
      apiFetch<StudentGroupInfo>("/groups/student", {
        headers: { Authorization: `Bearer ${token}` },
      }),
      apiFetch<StudentGamificationResponse>("/cabinet/student/progress", {
        headers: { Authorization: `Bearer ${token}` },
      }),
    ])
      .then(async ([groupInfo, progress]) => {
        setGroup(groupInfo.group);
        setGamification(progress);
        if (groupInfo.group) {
          const [achievements, streakData, leaderboardData] = await Promise.all([
            apiFetch<StudentAchievementsResponse>("/achievements/student", {
              headers: { Authorization: `Bearer ${token}` },
            }),
            apiFetch<StudentStreakResponse>("/achievements/student/streak", {
              headers: { Authorization: `Bearer ${token}` },
            }),
            apiFetch<StudentLeaderboard>("/leaderboards/student/me?top=5", {
              headers: { Authorization: `Bearer ${token}` },
            }),
          ]);
          setBadges(achievements.badges);
          setStreak(streakData);
          setLeaderboard(leaderboardData);
        } else {
          setLeaderboard(null);
        }
      })
      .finally(() => setLoading(false));
  }, [token]);

  const onJoin = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }

    setJoining(true);
    setMessage(null);

    try {
      const joined = await apiFetch<TeacherGroup>("/groups/join", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({ join_code: joinCode }),
      });
      setGroup(joined);
      const progress = await apiFetch<StudentGamificationResponse>("/cabinet/student/progress", {
        headers: { Authorization: `Bearer ${token}` },
      });
      const [achievements, streakData, leaderboardData] = await Promise.all([
        apiFetch<StudentAchievementsResponse>("/achievements/student", {
          headers: { Authorization: `Bearer ${token}` },
        }),
        apiFetch<StudentStreakResponse>("/achievements/student/streak", {
          headers: { Authorization: `Bearer ${token}` },
        }),
        apiFetch<StudentLeaderboard>("/leaderboards/student/me?top=5", {
          headers: { Authorization: `Bearer ${token}` },
        }),
      ]);
      setGamification(progress);
      setBadges(achievements.badges);
      setStreak(streakData);
      setLeaderboard(leaderboardData);
      setJoinCode("");
      setMessage("Вы успешно вступили в группу.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка вступления в группу");
    } finally {
      setJoining(false);
    }
  };

  const onOpenParticipantPreview = async (userId: number, nickname: string) => {
    if (!token) {
      return;
    }
    setPreviewStudent({ userId, nickname });
    setPreviewAppearance(null);
    setPreviewError(null);
    setPreviewLoading(true);
    try {
      const appearance = await apiFetch<AvatarAppearance>(`/shop/appearance/students/${userId}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      setPreviewAppearance(appearance);
    } catch (error) {
      setPreviewError(error instanceof Error ? error.message : "Не удалось загрузить внешний вид");
    } finally {
      setPreviewLoading(false);
    }
  };

  const closeParticipantPreview = () => {
    setPreviewStudent(null);
    setPreviewAppearance(null);
    setPreviewError(null);
    setPreviewLoading(false);
  };

  return (
    <RoleLayout title="Кабинет ученика">
      {loading ? (
        <p className="text-sm">Загрузка данных...</p>
      ) : group ? (
        <div className="space-y-4">
          <div className="rounded-xl border border-sky-200 bg-sky-50 p-4">
            <p className="text-sm text-sky-700">Вы состоите в группе</p>
            <p className="text-lg font-semibold">{group.name}</p>
            <p className="text-sm">
              Код группы: <span className="font-mono">{group.join_code}</span>
            </p>
          </div>

          {group.assigned_course_id ? (
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-sm text-slate-600">Ваш учебный курс</p>
              <p className="text-lg font-semibold">{group.assigned_course_title ?? `Курс #${group.assigned_course_id}`}</p>
              {resolveApiAssetUrl(group.assigned_course_banner_url) ? (
                <img
                  src={resolveApiAssetUrl(group.assigned_course_banner_url) as string}
                  alt="Баннер курса"
                  className="mt-3 h-40 w-full rounded-lg object-cover"
                />
              ) : null}
              <Link
                to="/courses"
                className="mt-3 inline-flex rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white"
              >
                Перейти к курсу
              </Link>
            </div>
          ) : (
            <p className="text-sm text-amber-700">Учитель пока не назначил курс вашей группе.</p>
          )}

          <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
            <h2 className="text-base font-semibold">Твой рейтинг в группе</h2>
            {!leaderboard || leaderboard.participants_count === 0 ? (
              <p className="text-sm text-slate-600">
                Рейтинг появится после первых учебных шагов в группе.
              </p>
            ) : (
              <>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-lg border border-sky-200 bg-sky-50 p-3">
                    <p className="text-xs uppercase tracking-wide text-sky-700">Твоя позиция</p>
                    <p className="text-2xl font-bold text-sky-900">
                      {leaderboard.my_position ? `#${leaderboard.my_position.rank}` : "—"}
                    </p>
                    <p className="text-xs text-sky-700">{leaderboard.encouragement}</p>
                  </div>
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3">
                    <p className="text-xs uppercase tracking-wide text-emerald-700">Твой рейтинг-балл</p>
                    <p className="text-2xl font-bold text-emerald-900">
                      {leaderboard.my_position ? leaderboard.my_position.score.toFixed(3) : "0.000"}
                    </p>
                    <p className="text-xs text-emerald-700">Опора на XP, прогресс и регулярность.</p>
                  </div>
                </div>

                <div className="space-y-2">
                  <p className="text-sm font-medium text-slate-800">Топ группы</p>
                  <ul className="space-y-1">
                    {leaderboard.top.map((entry) => (
                      <li key={entry.user_id} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-sm">
                        <div className="flex items-center gap-2">
                          <span aria-hidden="true">{entry.avatar}</span>
                          <button
                            type="button"
                            className="rounded px-1 py-0.5 text-left text-sky-700 underline-offset-2 hover:underline"
                            onClick={() => void onOpenParticipantPreview(entry.user_id, entry.nickname)}
                          >
                            {entry.nickname}
                          </button>
                        </div>
                        <div className="flex items-center gap-3 text-xs text-slate-600">
                          <span>#{entry.rank}</span>
                          <span>{entry.score.toFixed(3)}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              </>
            )}
          </section>

          {gamification ? (
            <section className="space-y-4 rounded-xl border border-slate-200 bg-gradient-to-b from-white to-slate-50 p-4">
              {(() => {
                type AchievementGroup = {
                  baseKey: string;
                  title: string;
                  icon: string;
                  totalLevels: number;
                  unlockedLevels: number;
                  currentLevel: number;
                  nextTarget: number;
                  currentValue: number;
                  remaining: number;
                  metricUnit: string;
                  progressPercent: number;
                  description: string;
                  unlocked: boolean;
                };

                const groupedMap = new Map<
                  string,
                  {
                    baseKey: string;
                    title: string;
                    icon: string;
                    levels: Array<{
                      level: number;
                      unlocked: boolean;
                      current: number;
                      target: number;
                      metricUnit: string;
                      description: string;
                    }>;
                  }
                >();
                for (const achievement of gamification.achievements) {
                  const baseKey = achievement.group_key ?? achievement.key.replace(/_\\d+$/, "");
                  const existing = groupedMap.get(baseKey);
                  const level = achievement.level ?? 1;
                  const levelItem = {
                    level,
                    unlocked: achievement.unlocked,
                    current: achievement.current_value ?? 0,
                    target: achievement.target_value ?? 1,
                    metricUnit: achievement.metric_unit ?? "действий",
                    description: achievement.description,
                  };
                  if (!existing) {
                    groupedMap.set(baseKey, {
                      baseKey,
                      title: achievement.title.replace(/\\s+[IVX]+$/, ""),
                      icon: achievement.icon,
                      levels: [levelItem],
                    });
                    continue;
                  }
                  existing.levels.push(levelItem);
                }

                const grouped: AchievementGroup[] = Array.from(groupedMap.values()).map((item) => {
                  const sortedLevels = [...item.levels].sort((a, b) => a.level - b.level);
                  const unlockedLevels = sortedLevels.filter((lvl) => lvl.unlocked).length;
                  const currentLevel = unlockedLevels;
                  const nextLevel = sortedLevels.find((lvl) => !lvl.unlocked);
                  const currentValue = nextLevel
                    ? nextLevel.current
                    : sortedLevels[sortedLevels.length - 1]?.target ?? 0;
                  const nextTarget = nextLevel
                    ? nextLevel.target
                    : sortedLevels[sortedLevels.length - 1]?.target ?? 0;
                  const remaining = Math.max(0, nextTarget - currentValue);
                  const progressPercent = nextTarget > 0 ? Math.min(100, Math.round((currentValue / nextTarget) * 100)) : 100;

                  return {
                    baseKey: item.baseKey,
                    title: item.title,
                    icon: item.icon,
                    totalLevels: sortedLevels.length,
                    unlockedLevels,
                    currentLevel,
                    nextTarget,
                    currentValue,
                    remaining,
                    metricUnit: nextLevel?.metricUnit ?? sortedLevels[sortedLevels.length - 1]?.metricUnit ?? "действий",
                    progressPercent,
                    description: sortedLevels.map((lvl) => `• ${lvl.description}`).join("\n"),
                    unlocked: unlockedLevels > 0,
                  };
                });

                const visible = showAllAchievements ? grouped : grouped.slice(0, 3);

                return (
                  <>
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-3">
                  <p className="text-xs uppercase tracking-wide text-indigo-700">Уровень</p>
                  <p className="text-2xl font-bold text-indigo-900">{gamification.level}</p>
                  <p className="text-xs text-indigo-700">
                    XP: {gamification.current_level_xp} / {gamification.next_level_xp}
                  </p>
                </div>
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3">
                  <p className="text-xs uppercase tracking-wide text-amber-700">Доступные XP</p>
                  <p className="text-2xl font-bold text-amber-900">{gamification.available_xp}</p>
                </div>
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3">
                  <p className="text-xs uppercase tracking-wide text-emerald-700">Прогресс</p>
                  <p className="text-2xl font-bold text-emerald-900">{gamification.progress_percent}%</p>
                </div>
              </div>

              <section className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border border-orange-200 bg-orange-50 p-3">
                    <p className="text-xs uppercase tracking-wide text-orange-700">Текущая серия</p>
                    <p className="text-2xl font-bold text-orange-900">{streak?.current_streak ?? 0}</p>
                    <p className="text-xs text-orange-700">дней подряд</p>
                  </div>
                  <div className="rounded-xl border border-sky-200 bg-sky-50 p-3">
                    <p className="text-xs uppercase tracking-wide text-sky-700">Лучшая серия</p>
                    <p className="text-2xl font-bold text-sky-900">{streak?.longest_streak ?? 0}</p>
                    <p className="text-xs text-sky-700">дней подряд</p>
                  </div>
                </div>

                <div className="space-y-2">
                  <p className="text-sm font-semibold text-slate-800">Полученные бейджи</p>
                  {badges.length === 0 ? (
                    <p className="text-sm text-slate-600">Пока нет бейджей. Выполни первое задание и возвращайся.</p>
                  ) : (
                    <ul className="grid gap-2 sm:grid-cols-2">
                      {badges.map((badge) => (
                        <li key={`${badge.code}-${badge.awarded_at}`} className="rounded-lg border border-emerald-200 bg-white p-3">
                          <div className="flex items-start gap-3">
                            <div className="text-2xl" aria-hidden="true">{badge.icon}</div>
                            <div>
                              <p className="font-medium text-slate-900">{badge.title}</p>
                              <p className="text-xs text-slate-700">{badge.description}</p>
                              <p className="text-xs text-slate-500">Получен: {formatAwardedAt(badge.awarded_at)}</p>
                            </div>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </section>

              <div className="space-y-2">
                <p className="text-sm font-medium text-slate-800">
                  Ты прошел {gamification.completed_tasks} из {gamification.total_tasks} заданий
                </p>
                <div className="h-4 w-full overflow-hidden rounded-full bg-slate-200">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-emerald-400 to-sky-500 transition-all"
                    style={{ width: `${gamification.progress_percent}%` }}
                  />
                </div>
                <p className="text-sm text-slate-700">{gamification.motivational_message}</p>
                <p className="text-xs text-slate-500">
                  До следующего уровня: {Math.max(0, gamification.next_level_xp - gamification.current_level_xp)} XP
                </p>
              </div>

              <div className="space-y-2">
                <p className="text-sm font-semibold text-slate-800">Достижения</p>
                <div className="grid gap-2 sm:grid-cols-3">
                  {visible.map((achievement) => (
                    <div
                      key={achievement.baseKey}
                      role="button"
                      tabIndex={0}
                      onClick={() =>
                        setSelectedAchievement({
                          title: achievement.title,
                          icon: achievement.icon,
                          levelText:
                            achievement.totalLevels > 1
                              ? `Уровень ${achievement.currentLevel}/${achievement.totalLevels}`
                              : achievement.unlocked
                                ? "Уровень 1/1"
                                : "Уровень 0/1",
                          progressText:
                            achievement.remaining > 0
                              ? `Осталось: ${achievement.remaining} ${achievement.metricUnit}`
                              : "Максимальный уровень достигнут",
                          description: achievement.description,
                          unlocked: achievement.unlocked,
                        })
                      }
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          setSelectedAchievement({
                            title: achievement.title,
                            icon: achievement.icon,
                            levelText:
                              achievement.totalLevels > 1
                                ? `Уровень ${achievement.currentLevel}/${achievement.totalLevels}`
                                : achievement.unlocked
                                  ? "Уровень 1/1"
                                  : "Уровень 0/1",
                            progressText:
                              achievement.remaining > 0
                                ? `Осталось: ${achievement.remaining} ${achievement.metricUnit}`
                                : "Максимальный уровень достигнут",
                            description: achievement.description,
                            unlocked: achievement.unlocked,
                          });
                        }
                      }}
                      className={`rounded-lg border p-3 text-sm ${
                        achievement.unlocked
                          ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                          : "border-slate-200 bg-slate-100 text-slate-500"
                      } cursor-pointer`}
                    >
                      <div className="relative w-fit">
                        <p className="text-4xl">{achievement.icon}</p>
                        <span className="absolute -right-4 -top-2 rounded-full bg-slate-900 px-2 py-0.5 text-[10px] font-bold text-white">
                          {achievement.currentLevel}/{achievement.totalLevels}
                        </span>
                      </div>
                      <p className="font-medium">{achievement.title}</p>
                      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-sky-400 to-emerald-500"
                          style={{ width: `${achievement.progressPercent}%` }}
                        />
                      </div>
                      <p className="mt-1 text-xs">
                        {achievement.remaining > 0
                          ? `Осталось ${achievement.remaining} ${achievement.metricUnit}`
                          : "Максимум"}
                      </p>
                    </div>
                  ))}
                </div>
                {grouped.length > 3 ? (
                  <button
                    type="button"
                    onClick={() => setShowAllAchievements((prev) => !prev)}
                    className="rounded-lg border border-slate-300 px-3 py-1 text-xs"
                  >
                    {showAllAchievements ? "Свернуть награды" : "Показать все награды"}
                  </button>
                ) : null}
              </div>

              <div className="space-y-2">
                <p className="text-sm font-semibold text-slate-800">Мои задания</p>
                {gamification.tasks.length === 0 ? (
                  <p className="text-sm text-slate-600">Пока нет заданий. Скоро начнем!</p>
                ) : (
                  <ul className="space-y-2">
                    {gamification.tasks.map((task) => (
                      <li key={task.unit_id} className="rounded-lg border border-slate-200 bg-white p-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <p className="font-medium text-slate-900">{task.task_title}</p>
                            <p className="text-xs text-slate-500">{task.lesson_title}</p>
                          </div>
                          <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${taskStatusClass(task.status)}`}>
                            {task.status}
                          </span>
                        </div>
                        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                          <span>
                            XP: {task.xp_earned}/{task.max_xp}
                          </span>
                          <Link to={`/lessons/${task.lesson_id}`} className="rounded-md border border-slate-300 px-2 py-1">
                            Открыть урок
                          </Link>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
                  </>
                );
              })()}
            </section>
          ) : null}
        </div>
      ) : (
        <form className="space-y-4" onSubmit={onJoin}>
          <p className="text-sm text-slate-700">Вы пока не состоите в группе. Введите код приглашения от учителя.</p>
          <label className="block text-sm font-medium text-slate-700" htmlFor="join-code">
            Код приглашения
          </label>
          <input
            id="join-code"
            type="text"
            value={joinCode}
            onChange={(event) => setJoinCode(event.target.value.toUpperCase())}
            className="w-full max-w-xs rounded-lg border border-slate-300 px-3 py-2"
            placeholder="Например: A1B2C3D4"
            required
          />
          <button
            type="submit"
            disabled={joining}
            className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
          >
            {joining ? "Вступаем..." : "Вступить в группу"}
          </button>
          {message ? <p className="text-sm text-slate-700">{message}</p> : null}
        </form>
      )}
      {previewStudent ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4"
          onClick={closeParticipantPreview}
        >
          <div
            className="w-full max-w-xl rounded-xl bg-white p-5 shadow-xl"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-2 flex items-center justify-between">
              <p className="text-lg font-semibold">Котик участника: {previewStudent.nickname}</p>
              <button
                type="button"
                onClick={closeParticipantPreview}
                className="rounded-lg border border-slate-300 px-3 py-1 text-sm"
              >
                Закрыть
              </button>
            </div>
            {previewLoading ? <p className="text-sm text-slate-600">Загрузка внешнего вида...</p> : null}
            {!previewLoading && previewError ? <p className="text-sm text-rose-700">{previewError}</p> : null}
            {!previewLoading && !previewError ? (
              <div className="space-y-2">
                <ScratchAvatarPreview appearance={previewAppearance} />
                <p className="text-xs text-slate-500">
                  Показан текущий внешний вид котика участника вашей группы.
                </p>
              </div>
            ) : null}
          </div>
        </div>
      ) : null}
      {selectedAchievement ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4"
          onClick={() => setSelectedAchievement(null)}
        >
          <div
            className="w-full max-w-md rounded-xl bg-white p-5 shadow-xl"
            onClick={(event) => event.stopPropagation()}
          >
            <p className="text-4xl">{selectedAchievement.icon}</p>
            <p className="mt-2 text-lg font-semibold">{selectedAchievement.title}</p>
            <p className="mt-1 text-sm text-slate-600">{selectedAchievement.levelText}</p>
            <p className="mt-1 text-xs text-slate-500">{selectedAchievement.progressText}</p>
            <p className="mt-3 whitespace-pre-line text-sm text-slate-700">{selectedAchievement.description}</p>
            <p className={`mt-2 text-xs ${selectedAchievement.unlocked ? "text-emerald-700" : "text-slate-500"}`}>
              {selectedAchievement.unlocked ? "Награда уже открыта" : "Награда пока не открыта"}
            </p>
            <button
              type="button"
              onClick={() => setSelectedAchievement(null)}
              className="mt-4 rounded-lg border border-slate-300 px-3 py-1 text-sm"
            >
              Закрыть
            </button>
          </div>
        </div>
      ) : null}
    </RoleLayout>
  );
}
