import { FormEvent, useEffect, useMemo, useState } from "react";

import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch, resolveApiAssetUrl } from "../lib/api";
import type { Course } from "../types/course";
import type { GroupEngagementDashboard, StudentEngagementCard } from "../types/engagement";
import type { GroupProgressSummary, GroupWithMembers, TeacherGroup } from "../types/group";
import type { TeacherLeaderboard } from "../types/leaderboard";

function categoryBadge(category: string): string {
  if (category === "critical") {
    return "bg-red-100 text-red-700";
  }
  if (category === "low") {
    return "bg-orange-100 text-orange-700";
  }
  if (category === "moderate") {
    return "bg-amber-100 text-amber-700";
  }
  if (category === "high") {
    return "bg-emerald-100 text-emerald-700";
  }
  return "bg-green-100 text-green-700";
}

function categoryLabel(category: string): string {
  if (category === "critical") {
    return "Критически низкая";
  }
  if (category === "low") {
    return "Низкая";
  }
  if (category === "moderate") {
    return "Умеренная";
  }
  if (category === "high") {
    return "Высокая";
  }
  return "Очень высокая";
}

function riskLabel(level: string): string {
  if (level === "high") {
    return "Высокий риск";
  }
  if (level === "medium") {
    return "Есть риски";
  }
  return "Риск низкий";
}

function TrendSparkline({ values }: { values: number[] }) {
  const points = useMemo(() => {
    if (values.length === 0) {
      return "";
    }
    if (values.length === 1) {
      return `0,36 180,36`;
    }
    return values
      .map((value, index) => {
        const x = Math.round((index / (values.length - 1)) * 180);
        const y = Math.round(72 - (Math.max(0, Math.min(100, value)) / 100) * 72);
        return `${x},${y}`;
      })
      .join(" ");
  }, [values]);

  return (
    <svg viewBox="0 0 180 72" className="h-20 w-full rounded border border-slate-200 bg-slate-50" role="img" aria-label="График динамики M_f">
      <polyline points={points} fill="none" stroke="#0ea5e9" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default function TeacherDashboardPage() {
  const { token } = useAuth();

  const [groups, setGroups] = useState<TeacherGroup[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [groupName, setGroupName] = useState("");
  const [selectedGroup, setSelectedGroup] = useState<GroupWithMembers | null>(null);
  const [groupProgress, setGroupProgress] = useState<GroupProgressSummary | null>(null);
  const [groupLeaderboard, setGroupLeaderboard] = useState<TeacherLeaderboard | null>(null);
  const [groupEngagement, setGroupEngagement] = useState<GroupEngagementDashboard | null>(null);
  const [selectedStudentCard, setSelectedStudentCard] = useState<StudentEngagementCard | null>(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [assigningGroupId, setAssigningGroupId] = useState<number | null>(null);
  const [deletingGroupId, setDeletingGroupId] = useState<number | null>(null);
  const [removingStudentId, setRemovingStudentId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [bannerModalCourseId, setBannerModalCourseId] = useState<number | null>(null);
  const [bannerUrlInput, setBannerUrlInput] = useState("");
  const [bannerFile, setBannerFile] = useState<File | null>(null);
  const [bannerSaving, setBannerSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const loadGroups = async () => {
    if (!token) {
      return;
    }

    const teacherGroups = await apiFetch<TeacherGroup[]>("/groups/teacher", {
      headers: { Authorization: `Bearer ${token}` },
    });
    setGroups(teacherGroups);
  };

  const loadCourses = async () => {
    if (!token) {
      return;
    }
    const teacherCourses = await apiFetch<Course[]>("/courses", {
      headers: { Authorization: `Bearer ${token}` },
    });
    setCourses(teacherCourses);
  };

  useEffect(() => {
    if (!token) {
      return;
    }

    Promise.all([loadGroups(), loadCourses()]).finally(() => setLoading(false));
  }, [token]);

  const onCreateGroup = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }

    setCreating(true);
    setMessage(null);

    try {
      await apiFetch<TeacherGroup>("/groups/teacher", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({ name: groupName }),
      });
      setGroupName("");
      await loadGroups();
      setMessage("Группа создана.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка создания группы");
    } finally {
      setCreating(false);
    }
  };

  const onSelectGroup = async (group: TeacherGroup) => {
    if (!token) {
      return;
    }

    setAnalyticsLoading(true);
    setSelectedStudentCard(null);
    try {
      const [details, progress, leaderboard, engagement] = await Promise.all([
        apiFetch<GroupWithMembers>(`/groups/teacher/${group.id}/members`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
        apiFetch<GroupProgressSummary>(`/groups/teacher/${group.id}/progress`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
        apiFetch<TeacherLeaderboard>(`/leaderboards/groups/${group.id}`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
        apiFetch<GroupEngagementDashboard>(`/teacher-analytics/groups/${group.id}/engagement`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
      ]);
      setSelectedGroup(details);
      setGroupProgress(progress);
      setGroupLeaderboard(leaderboard);
      setGroupEngagement(engagement);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка загрузки аналитики группы");
    } finally {
      setAnalyticsLoading(false);
    }
  };

  const onOpenStudentCard = async (groupId: number, studentId: number) => {
    if (!token) {
      return;
    }
    setAnalyticsLoading(true);
    try {
      const card = await apiFetch<StudentEngagementCard>(`/teacher-analytics/groups/${groupId}/students/${studentId}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      setSelectedStudentCard(card);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка загрузки карточки ученика");
    } finally {
      setAnalyticsLoading(false);
    }
  };

  const onAssignCourse = async (groupId: number, courseId: number | null) => {
    if (!token) {
      return;
    }
    setAssigningGroupId(groupId);
    setMessage(null);
    try {
      await apiFetch<TeacherGroup>(`/groups/teacher/${groupId}/assign-course`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({ course_id: courseId }),
      });
      await loadGroups();
      if (selectedGroup?.id === groupId) {
        const group = groups.find((item) => item.id === groupId);
        if (group) {
          await onSelectGroup(group);
        }
      }
      setMessage("Курс для группы обновлён.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка назначения курса");
    } finally {
      setAssigningGroupId(null);
    }
  };

  const onDeleteGroup = async (groupId: number, groupName: string) => {
    if (!token) {
      return;
    }
    const confirmed = window.confirm(`Удалить группу "${groupName}"? Все ученики будут удалены из группы.`);
    if (!confirmed) {
      return;
    }
    setDeletingGroupId(groupId);
    setMessage(null);
    try {
      await apiFetch<{ detail: string }>(`/groups/teacher/${groupId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      await loadGroups();
      if (selectedGroup?.id === groupId) {
        setSelectedGroup(null);
        setGroupProgress(null);
        setGroupLeaderboard(null);
        setGroupEngagement(null);
        setSelectedStudentCard(null);
      }
      setMessage("Группа удалена.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка удаления группы");
    } finally {
      setDeletingGroupId(null);
    }
  };

  const onRemoveStudent = async (groupId: number, studentId: number, studentName: string) => {
    if (!token) {
      return;
    }
    const confirmed = window.confirm(`Удалить ученика "${studentName}" из группы?`);
    if (!confirmed) {
      return;
    }
    setRemovingStudentId(studentId);
    setMessage(null);
    try {
      await apiFetch<{ detail: string }>(`/groups/teacher/${groupId}/students/${studentId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      const groupMeta = groups.find((item) => item.id === groupId);
      if (groupMeta) {
        await onSelectGroup(groupMeta);
      }
      if (selectedStudentCard?.student_id === studentId) {
        setSelectedStudentCard(null);
      }
      setMessage("Ученик удалён из группы.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка удаления ученика");
    } finally {
      setRemovingStudentId(null);
    }
  };

  const onOpenBannerModal = (courseId: number) => {
    const course = courses.find((item) => item.id === courseId);
    setBannerModalCourseId(courseId);
    setBannerUrlInput(course?.banner_url ?? "");
    setBannerFile(null);
  };

  const onSaveBanner = async (event: FormEvent) => {
    event.preventDefault();
    if (!token || !bannerModalCourseId) {
      return;
    }
    setBannerSaving(true);
    setMessage(null);
    try {
      const formData = new FormData();
      if (bannerFile) {
        formData.append("file", bannerFile);
      } else {
        formData.append("banner_url", bannerUrlInput);
      }
      await apiFetch<Course>(`/courses/${bannerModalCourseId}/banner`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });
      await loadCourses();
      setBannerModalCourseId(null);
      setMessage("Баннер курса обновлён.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка сохранения баннера");
    } finally {
      setBannerSaving(false);
    }
  };

  return (
    <RoleLayout title="Кабинет учителя">
      {loading ? (
        <p className="text-sm">Загрузка групп...</p>
      ) : (
        <div className="space-y-6">
          <form className="space-y-3" onSubmit={onCreateGroup}>
            <h2 className="text-base font-semibold">Создать группу</h2>
            <input
              type="text"
              value={groupName}
              onChange={(event) => setGroupName(event.target.value)}
              placeholder="Например: 4А"
              className="w-full max-w-sm rounded-lg border border-slate-300 px-3 py-2"
              required
            />
            <button
              type="submit"
              disabled={creating}
              className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
            >
              {creating ? "Создаём..." : "Создать группу"}
            </button>
            {message ? <p className="text-sm text-slate-700">{message}</p> : null}
          </form>

          <section className="space-y-3">
            <h2 className="text-base font-semibold">Мои группы</h2>
            {groups.length === 0 ? (
              <p className="text-sm text-slate-700">Групп пока нет.</p>
            ) : (
              <ul className="space-y-2">
                {groups.map((group) => (
                  <li key={group.id} className="rounded-lg border border-slate-200 p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="font-medium">{group.name}</p>
                        <p className="text-sm">Код: <span className="font-mono">{group.join_code}</span></p>
                        <p className="text-xs text-slate-600">
                          Курс: {group.assigned_course_title ?? "не назначен"}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <select
                          value={group.assigned_course_id ?? ""}
                          onChange={(event) => {
                            const value = event.target.value;
                            void onAssignCourse(group.id, value ? Number(value) : null);
                          }}
                          disabled={assigningGroupId === group.id}
                          className="rounded-lg border border-slate-300 px-2 py-2 text-sm"
                        >
                          <option value="">Без курса</option>
                          {courses.map((course) => (
                            <option key={course.id} value={course.id}>
                              {course.title}
                            </option>
                          ))}
                        </select>
                        {group.assigned_course_id ? (
                          <button
                            type="button"
                            aria-label="Загрузить баннер"
                            title="Загрузить баннер"
                            onClick={() => onOpenBannerModal(group.assigned_course_id as number)}
                            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                          >
                            Фото
                          </button>
                        ) : null}
                        <button
                          type="button"
                          onClick={() => onSelectGroup(group)}
                          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                        >
                          Состав
                        </button>
                        <button
                          type="button"
                          disabled={deletingGroupId === group.id}
                          onClick={() => void onDeleteGroup(group.id, group.name)}
                          className="rounded-lg border border-rose-300 px-3 py-2 text-sm text-rose-700 disabled:opacity-60"
                        >
                          {deletingGroupId === group.id ? "Удаляем..." : "Удалить группу"}
                        </button>
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {selectedGroup ? (
            <section className="space-y-2">
              <h3 className="text-base font-semibold">Состав группы: {selectedGroup.name}</h3>
              {selectedGroup.students.length === 0 ? (
                <p className="text-sm text-slate-700">В группе пока нет учеников.</p>
              ) : (
                <ul className="space-y-1">
                  {selectedGroup.students.map((student) => (
                    <li key={student.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-100 px-2 py-1 text-sm">
                      <span>
                        {student.full_name ?? "Без имени"} ({student.email})
                      </span>
                      <button
                        type="button"
                        disabled={removingStudentId === student.id}
                        onClick={() => void onRemoveStudent(selectedGroup.id, student.id, student.full_name ?? student.email)}
                        className="rounded border border-rose-300 px-2 py-1 text-xs text-rose-700 disabled:opacity-60"
                      >
                        {removingStudentId === student.id ? "Удаляем..." : "Удалить из группы"}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ) : null}

          {groupLeaderboard ? (
            <section className="space-y-3 rounded-lg border border-slate-200 p-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-base font-semibold">Рейтинг внутри группы</h3>
                <p className="text-xs text-slate-600">
                  Участников: {groupLeaderboard.participants_count}
                </p>
              </div>
              {groupLeaderboard.entries.length === 0 ? (
                <p className="text-sm text-slate-600">
                  Рейтинг появится, когда ученики начнут выполнять задания.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
                        <th className="px-2 py-2">Позиция</th>
                        <th className="px-2 py-2">Ученик</th>
                        <th className="px-2 py-2">Score</th>
                        <th className="px-2 py-2">XP</th>
                        <th className="px-2 py-2">Прогресс</th>
                        <th className="px-2 py-2">Активность</th>
                      </tr>
                    </thead>
                    <tbody>
                      {groupLeaderboard.entries.map((entry) => (
                        <tr key={`leaderboard-${entry.user_id}`} className="border-b border-slate-100">
                          <td className="px-2 py-2 font-semibold">#{entry.rank}</td>
                          <td className="px-2 py-2">
                            <span className="mr-2" aria-hidden="true">{entry.avatar}</span>
                            {entry.nickname}
                          </td>
                          <td className="px-2 py-2">{entry.score.toFixed(3)}</td>
                          <td className="px-2 py-2">{(entry.xp_norm * 100).toFixed(0)}%</td>
                          <td className="px-2 py-2">{(entry.progress_norm * 100).toFixed(0)}%</td>
                          <td className="px-2 py-2">{(entry.activity_norm * 100).toFixed(0)}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ) : null}

          {groupProgress ? (
            <section className="space-y-2 rounded-lg border border-slate-200 p-3">
              <h3 className="text-base font-semibold">Прогресс группы</h3>
              <p className="text-sm text-slate-700">Средний прогресс: {groupProgress.group_average_progress_percent}%</p>
              {groupProgress.students.length === 0 ? (
                <p className="text-sm text-slate-600">Нет данных по прогрессу.</p>
              ) : (
                <ul className="space-y-3">
                  {groupProgress.students.map((student) => (
                    <li key={student.student_id} className="rounded border border-slate-100 p-2">
                      <p className="text-sm font-medium">
                        {student.student_name ?? student.student_email} — {student.average_progress_percent}%
                      </p>
                      {student.courses.length === 0 ? (
                        <p className="text-xs text-slate-500">Нет назначенных курсов.</p>
                      ) : (
                        <ul className="mt-1 space-y-1">
                          {student.courses.map((course) => (
                            <li key={`${student.student_id}-${course.course_id}`} className="text-xs text-slate-700">
                              {course.course_title}: {course.progress_percent}% ({course.completed_lessons_count}/
                              {course.total_lessons_count})
                            </li>
                          ))}
                        </ul>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ) : null}

          {groupEngagement ? (
            <section className="space-y-3 rounded-lg border border-slate-200 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-semibold">Аналитика вовлеченности группы</h3>
                <p className="text-xs text-slate-600">
                  Средний M_f: <span className="font-semibold">{groupEngagement.average_m_f}</span> · Высокий риск: {groupEngagement.high_risk_students}
                </p>
              </div>

              {analyticsLoading ? <p className="text-sm text-slate-600">Обновляем аналитику...</p> : null}

              {groupEngagement.students.length === 0 ? (
                <p className="text-sm text-slate-600">Для группы пока нет аналитических данных.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
                        <th className="px-2 py-2">Ученик</th>
                        <th className="px-2 py-2">Прогресс</th>
                        <th className="px-2 py-2">M_f</th>
                        <th className="px-2 py-2">Категория</th>
                        <th className="px-2 py-2">Риск</th>
                        <th className="px-2 py-2">Карточка</th>
                      </tr>
                    </thead>
                    <tbody>
                      {groupEngagement.students.map((student) => (
                        <tr key={student.student_id} className="border-b border-slate-100">
                          <td className="px-2 py-2">{student.student_name ?? student.student_email}</td>
                          <td className="px-2 py-2">{student.progress_percent}%</td>
                          <td className="px-2 py-2 font-semibold">{student.m_f.toFixed(2)}</td>
                          <td className="px-2 py-2">
                            <span className={`rounded px-2 py-1 text-xs font-medium ${categoryBadge(student.category)}`}>
                              {categoryLabel(student.category)}
                            </span>
                          </td>
                          <td className="px-2 py-2">{riskLabel(student.risk_level)}</td>
                          <td className="px-2 py-2">
                            <button
                              type="button"
                              className="rounded border border-slate-300 px-2 py-1 text-xs"
                              onClick={() => void onOpenStudentCard(groupEngagement.group_id, student.student_id)}
                            >
                              Открыть
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ) : null}

          {selectedStudentCard ? (
            <section className="space-y-3 rounded-lg border border-slate-200 p-3">
              <h3 className="text-base font-semibold">Карточка ученика: {selectedStudentCard.student_name ?? selectedStudentCard.student_email}</h3>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded border border-slate-100 p-3">
                  <p className="text-sm">Прогресс: <span className="font-semibold">{selectedStudentCard.progress_percent}%</span></p>
                  <p className="text-sm">M_f: <span className="font-semibold">{selectedStudentCard.m_f.toFixed(2)}</span></p>
                  <p className="text-sm">M_lin: <span className="font-semibold">{(selectedStudentCard.m_lin * 100).toFixed(2)}</span></p>
                  <p className="mt-1 text-sm">
                    Категория:
                    <span className={`ml-2 rounded px-2 py-1 text-xs font-medium ${categoryBadge(selectedStudentCard.category)}`}>
                      {selectedStudentCard.category_label}
                    </span>
                  </p>
                  <p className="mt-1 text-sm">Риск: {riskLabel(selectedStudentCard.risk_level)}</p>
                </div>

                <div className="rounded border border-slate-100 p-3">
                  <p className="text-sm font-semibold">Компоненты M</p>
                  <p className="text-sm">B: {(selectedStudentCard.components.b * 100).toFixed(1)}%</p>
                  <p className="text-sm">C: {(selectedStudentCard.components.c * 100).toFixed(1)}%</p>
                  <p className="text-sm">E: {(selectedStudentCard.components.e * 100).toFixed(1)}%</p>
                  <p className="mt-1 text-xs text-slate-600">
                    B1/B2/B3: {selectedStudentCard.components.b1.toFixed(2)} / {selectedStudentCard.components.b2.toFixed(2)} / {selectedStudentCard.components.b3.toFixed(2)}
                  </p>
                  <p className="text-xs text-slate-600">
                    C1/C2/C3: {selectedStudentCard.components.c1.toFixed(2)} / {selectedStudentCard.components.c2.toFixed(2)} / {selectedStudentCard.components.c3.toFixed(2)}
                  </p>
                  <p className="text-xs text-slate-600">
                    E1/E2/E3: {selectedStudentCard.components.e1.toFixed(2)} / {selectedStudentCard.components.e2.toFixed(2)} / {selectedStudentCard.components.e3.toFixed(2)}
                  </p>
                </div>
              </div>

              <div className="space-y-2 rounded border border-slate-100 p-3">
                <p className="text-sm font-semibold">Динамика M_f</p>
                <TrendSparkline values={selectedStudentCard.trend.map((point) => point.m_f)} />
                <ul className="space-y-1 text-xs text-slate-600">
                  {selectedStudentCard.trend.map((point) => (
                    <li key={`${point.window_start}-${point.window_end}-${point.computed_at}`}>
                      {point.window_start} - {point.window_end}: {point.m_f.toFixed(2)} ({categoryLabel(point.category)})
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded border border-slate-100 p-3">
                <p className="text-sm font-semibold">Индикаторы риска и интерпретация</p>
                {selectedStudentCard.risk_flags.length === 0 ? (
                  <p className="text-sm text-emerald-700">Явных риск-индикаторов не выявлено.</p>
                ) : (
                  <ul className="mt-1 space-y-1 text-sm text-orange-700">
                    {selectedStudentCard.risk_flags.map((flag) => (
                      <li key={flag}>• {flag}</li>
                    ))}
                  </ul>
                )}
                <ul className="mt-2 space-y-1 text-sm text-slate-700">
                  {selectedStudentCard.interpretation.map((line) => (
                    <li key={line}>• {line}</li>
                  ))}
                </ul>
              </div>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded border border-slate-100 p-3">
                  <p className="text-sm font-semibold">Последние Scratch submissions</p>
                  {selectedStudentCard.recent_submissions.length === 0 ? (
                    <p className="text-xs text-slate-500">Пока нет попыток.</p>
                  ) : (
                    <ul className="mt-1 space-y-1 text-xs text-slate-700">
                      {selectedStudentCard.recent_submissions.map((item) => (
                        <li key={item.submission_id}>
                          #{item.submission_id}: lesson {item.lesson_id}, step {item.task_id}, {item.status}/{item.result ?? "-"}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded border border-slate-100 p-3">
                  <p className="text-sm font-semibold">Последние попытки квизов</p>
                  {selectedStudentCard.recent_quiz_attempts.length === 0 ? (
                    <p className="text-xs text-slate-500">Пока нет попыток.</p>
                  ) : (
                    <ul className="mt-1 space-y-1 text-xs text-slate-700">
                      {selectedStudentCard.recent_quiz_attempts.map((item) => (
                        <li key={item.attempt_id}>
                          quiz {item.quiz_id}: попытка {item.attempt_number}, {item.is_correct ? "верно" : "ошибка"}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </section>
          ) : null}
        </div>
      )}

      {bannerModalCourseId ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-lg rounded-xl bg-white p-4">
            <h3 className="text-base font-semibold">Баннер курса</h3>
            <form className="mt-3 space-y-3" onSubmit={onSaveBanner}>
              <label className="block text-sm">
                Ссылка на фото
                <input
                  type="url"
                  value={bannerUrlInput}
                  onChange={(event) => {
                    setBannerUrlInput(event.target.value);
                    setBannerFile(null);
                  }}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
                  placeholder="https://..."
                />
              </label>
              <label className="block text-sm">
                Или загрузить файл
                <input
                  type="file"
                  accept="image/*"
                  onChange={(event) => {
                    const file = event.target.files?.[0] ?? null;
                    setBannerFile(file);
                  }}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
                />
              </label>
              {bannerModalCourseId ? (
                (() => {
                  const course = courses.find((item) => item.id === bannerModalCourseId);
                  const preview = resolveApiAssetUrl(course?.banner_url);
                  if (!preview) {
                    return null;
                  }
                  return <img src={preview} alt="Текущий баннер курса" className="h-36 w-full rounded-lg object-cover" />;
                })()
              ) : null}
              <div className="flex gap-2">
                <button
                  type="submit"
                  disabled={bannerSaving}
                  className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
                >
                  Сохранить
                </button>
                <button
                  type="button"
                  onClick={() => setBannerModalCourseId(null)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm"
                >
                  Отмена
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}
    </RoleLayout>
  );
}
