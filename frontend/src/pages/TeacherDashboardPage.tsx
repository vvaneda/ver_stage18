import { FormEvent, useEffect, useState } from "react";

import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch, resolveApiAssetUrl } from "../lib/api";
import type { Course } from "../types/course";
import type { GroupProgressSummary, GroupWithMembers, TeacherGroup } from "../types/group";

export default function TeacherDashboardPage() {
  const { token } = useAuth();

  const [groups, setGroups] = useState<TeacherGroup[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [groupName, setGroupName] = useState("");
  const [selectedGroup, setSelectedGroup] = useState<GroupWithMembers | null>(null);
  const [groupProgress, setGroupProgress] = useState<GroupProgressSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [assigningGroupId, setAssigningGroupId] = useState<number | null>(null);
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

    const [details, progress] = await Promise.all([
      apiFetch<GroupWithMembers>(`/groups/teacher/${group.id}/members`, {
        headers: { Authorization: `Bearer ${token}` },
      }),
      apiFetch<GroupProgressSummary>(`/groups/teacher/${group.id}/progress`, {
        headers: { Authorization: `Bearer ${token}` },
      }),
    ]);
    setSelectedGroup(details);
    setGroupProgress(progress);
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
                    <li key={student.id} className="text-sm">
                      {student.full_name ?? "Без имени"} ({student.email})
                    </li>
                  ))}
                </ul>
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
