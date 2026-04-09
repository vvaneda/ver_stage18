import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import type { ContentStatus, Course, CourseModule, CourseStructure, Lesson } from "../types/course";

const STATUS_OPTIONS: Array<{ label: string; value: ContentStatus }> = [
  { label: "Черновик", value: "draft" },
  { label: "Опубликован", value: "published" },
];

export default function CoursesPage() {
  const { token, user } = useAuth();

  const [courses, setCourses] = useState<Course[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(null);
  const [selectedCourse, setSelectedCourse] = useState<CourseStructure | null>(null);

  const [courseTitle, setCourseTitle] = useState("");
  const [courseDescription, setCourseDescription] = useState("");
  const [courseStatus, setCourseStatus] = useState<ContentStatus>("draft");

  const [moduleTitle, setModuleTitle] = useState("");
  const [moduleDescription, setModuleDescription] = useState("");
  const [moduleOrder, setModuleOrder] = useState(0);
  const [moduleStatus, setModuleStatus] = useState<ContentStatus>("draft");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const isTeacher = user?.role === "teacher";

  const authHeader = useMemo(
    () => (token ? { Authorization: `Bearer ${token}` } : undefined),
    [token]
  );

  const loadCourse = async (courseId: number) => {
    if (!authHeader) {
      return;
    }

    const structure = await apiFetch<CourseStructure>(`/courses/${courseId}`, {
      headers: authHeader,
    });

    setSelectedCourse(structure);
    setCourseTitle(structure.title);
    setCourseDescription(structure.description ?? "");
    setCourseStatus(structure.status);
  };

  const loadCourses = async () => {
    if (!authHeader) {
      return;
    }

    const list = await apiFetch<Course[]>("/courses", {
      headers: authHeader,
    });
    setCourses(list);

    if (list.length === 0) {
      setSelectedCourseId(null);
      setSelectedCourse(null);
      return;
    }

    const nextCourseId = list.some((item) => item.id === selectedCourseId)
      ? selectedCourseId
      : list[0].id;

    if (nextCourseId) {
      setSelectedCourseId(nextCourseId);
      await loadCourse(nextCourseId);
    }
  };

  const refreshCoursesListOnly = async () => {
    if (!authHeader) {
      return;
    }

    const list = await apiFetch<Course[]>("/courses", {
      headers: authHeader,
    });
    setCourses(list);
  };

  useEffect(() => {
    if (!authHeader) {
      return;
    }

    loadCourses()
      .catch(() => setMessage("Не удалось загрузить курсы"))
      .finally(() => setLoading(false));
  }, [authHeader]);

  const onCreateCourse = async (event: FormEvent) => {
    event.preventDefault();
    if (!authHeader || !isTeacher) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      await apiFetch<Course>("/courses", {
        method: "POST",
        headers: authHeader,
        body: JSON.stringify({
          title: courseTitle,
          description: courseDescription || null,
          status: courseStatus,
        }),
      });
      await loadCourses();
      setMessage("Курс создан.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка создания курса");
    } finally {
      setSaving(false);
    }
  };

  const onStartNewCourse = () => {
    setSelectedCourseId(null);
    setSelectedCourse(null);
    setCourseTitle("");
    setCourseDescription("");
    setCourseStatus("draft");
    setMessage(null);
  };

  const onUpdateCourse = async (event: FormEvent) => {
    event.preventDefault();
    if (!authHeader || !isTeacher || !selectedCourse) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      await apiFetch<Course>(`/courses/${selectedCourse.id}`, {
        method: "PATCH",
        headers: authHeader,
        body: JSON.stringify({
          title: courseTitle,
          description: courseDescription || null,
          status: courseStatus,
        }),
      });
      await loadCourses();
      setMessage("Курс обновлён.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка обновления курса");
    } finally {
      setSaving(false);
    }
  };

  const onCreateModule = async (event: FormEvent) => {
    event.preventDefault();
    if (!authHeader || !isTeacher || !selectedCourse) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      await apiFetch(`/courses/${selectedCourse.id}/modules`, {
        method: "POST",
        headers: authHeader,
        body: JSON.stringify({
          title: moduleTitle,
          description: moduleDescription || null,
          order: Number(moduleOrder),
          status: moduleStatus,
        }),
      });

      setModuleTitle("");
      setModuleDescription("");
      setModuleOrder(0);
      setModuleStatus("draft");

      await loadCourse(selectedCourse.id);
      await refreshCoursesListOnly();
      setMessage("Модуль добавлен.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка добавления модуля");
    } finally {
      setSaving(false);
    }
  };

  const onSelectCourse = async (courseId: number) => {
    setSelectedCourseId(courseId);
    setMessage(null);
    if (!authHeader) {
      return;
    }

    try {
      await loadCourse(courseId);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка загрузки курса");
    }
  };

  if (!user) {
    return null;
  }

  return (
    <RoleLayout title="Курсы">
      {loading ? (
        <p className="text-sm">Загрузка курсов...</p>
      ) : (
        <div className="space-y-6">
          <section className="space-y-2">
            <h2 className="text-base font-semibold">Список курсов</h2>
            {courses.length === 0 ? (
              <p className="text-sm text-slate-700">Курсов пока нет.</p>
            ) : (
              <ul className="space-y-2">
                {courses.map((course) => (
                  <li key={course.id} className="rounded-lg border border-slate-200 p-3">
                    <button
                      type="button"
                      onClick={() => onSelectCourse(course.id)}
                      className="w-full text-left"
                    >
                      <p className="font-medium">{course.title}</p>
                      <p className="text-sm text-slate-600">
                        Статус: {course.status === "published" ? "Опубликован" : "Черновик"}
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {isTeacher ? (
            <section className="space-y-4 border-t border-slate-200 pt-4">
              <h2 className="text-base font-semibold">Создать или редактировать курс</h2>
              <button
                type="button"
                onClick={onStartNewCourse}
                className="rounded-lg border border-slate-300 px-4 py-2 text-sm"
              >
                Новый курс
              </button>
              <form className="space-y-3" onSubmit={selectedCourse ? onUpdateCourse : onCreateCourse}>
                <input
                  type="text"
                  value={courseTitle}
                  onChange={(event) => setCourseTitle(event.target.value)}
                  placeholder="Название курса"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2"
                  required
                />
                <textarea
                  value={courseDescription}
                  onChange={(event) => setCourseDescription(event.target.value)}
                  placeholder="Описание курса"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2"
                />
                <select
                  value={courseStatus}
                  onChange={(event) => setCourseStatus(event.target.value as ContentStatus)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2"
                >
                  {STATUS_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
                >
                  {selectedCourse ? "Сохранить курс" : "Создать курс"}
                </button>
              </form>
            </section>
          ) : null}

          {selectedCourse ? (
            <section className="space-y-4 border-t border-slate-200 pt-4">
              <h2 className="text-base font-semibold">Структура курса: {selectedCourse.title}</h2>

              {isTeacher ? (
                <form className="space-y-3 rounded-lg border border-slate-200 p-3" onSubmit={onCreateModule}>
                  <h3 className="font-medium">Добавить модуль</h3>
                  <input
                    type="text"
                    value={moduleTitle}
                    onChange={(event) => setModuleTitle(event.target.value)}
                    placeholder="Название модуля"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2"
                    required
                  />
                  <textarea
                    value={moduleDescription}
                    onChange={(event) => setModuleDescription(event.target.value)}
                    placeholder="Описание модуля"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2"
                  />
                  <input
                    type="number"
                    min={0}
                    value={moduleOrder}
                    onChange={(event) => setModuleOrder(Number(event.target.value))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2"
                    required
                  />
                  <select
                    value={moduleStatus}
                    onChange={(event) => setModuleStatus(event.target.value as ContentStatus)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2"
                  >
                    {STATUS_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                  <button
                    type="submit"
                    disabled={saving}
                    className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
                  >
                    Добавить модуль
                  </button>
                </form>
              ) : null}

              {selectedCourse.modules.length === 0 ? (
                <p className="text-sm text-slate-700">Модулей пока нет.</p>
              ) : (
                <ul className="space-y-3">
                  {selectedCourse.modules.map((module) => (
                    <li key={module.id} className="space-y-3 rounded-lg border border-slate-200 p-3">
                      {isTeacher ? (
                        <ModuleEditor
                          token={token}
                          courseId={selectedCourse.id}
                          module={module}
                          onSaved={async () => {
                            await loadCourse(selectedCourse.id);
                            await refreshCoursesListOnly();
                            setMessage("Модуль обновлён.");
                          }}
                          onDeleted={async () => {
                            await loadCourse(selectedCourse.id);
                            await refreshCoursesListOnly();
                            setMessage("Модуль удалён.");
                          }}
                          onError={(nextMessage) => setMessage(nextMessage)}
                        />
                      ) : (
                        <div>
                          <p className="font-medium">
                            {module.order}. {module.title}
                          </p>
                          <p className="text-sm text-slate-600">
                            Статус: {module.status === "published" ? "Опубликован" : "Черновик"}
                          </p>
                        </div>
                      )}

                      {module.lessons.length === 0 ? (
                        <p className="text-sm text-slate-700">В модуле пока нет уроков.</p>
                      ) : (
                        <ul className="space-y-2">
                          {module.lessons.map((lesson) => (
                            <li key={lesson.id} className="rounded-lg border border-slate-100 p-2">
                              {isTeacher ? (
                                <LessonEditor
                                  token={token}
                                  courseId={selectedCourse.id}
                                  moduleId={module.id}
                                  lesson={lesson}
                                  onSaved={async () => {
                                    await loadCourse(selectedCourse.id);
                                    setMessage("Урок обновлён.");
                                  }}
                                  onDeleted={async () => {
                                    await loadCourse(selectedCourse.id);
                                    setMessage("Урок удалён.");
                                  }}
                                  onError={(nextMessage) => setMessage(nextMessage)}
                                />
                              ) : (
                                <div className="space-y-2">
                                  <p className="text-sm">
                                    {lesson.order}. {lesson.title} ({lesson.status})
                                  </p>
                                  <Link
                                    to={`/lessons/${lesson.id}`}
                                    className="inline-flex rounded-lg border border-slate-300 px-3 py-1 text-xs"
                                  >
                                    Открыть урок
                                  </Link>
                                </div>
                              )}
                            </li>
                          ))}
                        </ul>
                      )}

                      {isTeacher ? (
                        <div className="space-y-2">
                          <LessonCreateForm
                            token={token}
                            courseId={selectedCourse.id}
                            moduleId={module.id}
                            onCreated={async () => {
                              await loadCourse(selectedCourse.id);
                              await refreshCoursesListOnly();
                            }}
                            onError={(nextMessage) => setMessage(nextMessage)}
                          />
                          <div className="flex flex-wrap gap-2">
                            {module.lessons.map((lesson) => (
                              <Link
                                key={`manage-${lesson.id}`}
                                to={`/lessons/${lesson.id}`}
                                className="inline-flex rounded-lg border border-slate-300 px-3 py-1 text-xs"
                              >
                                Шаги урока: {lesson.title}
                              </Link>
                            ))}
                          </div>
                        </div>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ) : null}

          {message ? <p className="text-sm text-slate-700">{message}</p> : null}
        </div>
      )}
    </RoleLayout>
  );
}

function ModuleEditor({
  token,
  courseId,
  module,
  onSaved,
  onDeleted,
  onError,
}: {
  token: string | null;
  courseId: number;
  module: CourseModule;
  onSaved: () => Promise<void>;
  onDeleted: () => Promise<void>;
  onError: (message: string) => void;
}) {
  const [title, setTitle] = useState(module.title);
  const [description, setDescription] = useState(module.description ?? "");
  const [order, setOrder] = useState(module.order);
  const [status, setStatus] = useState<ContentStatus>(module.status);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setTitle(module.title);
    setDescription(module.description ?? "");
    setOrder(module.order);
    setStatus(module.status);
  }, [module]);

  const onSave = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }

    setSaving(true);
    onError("");

    try {
      await apiFetch(`/courses/${courseId}/modules/${module.id}`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          title,
          description: description || null,
          order: Number(order),
          status,
        }),
      });
      await onSaved();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка обновления модуля");
    } finally {
      setSaving(false);
    }
  };

  const onDelete = async () => {
    if (!token) {
      return;
    }

    setSaving(true);
    onError("");

    try {
      await apiFetch(`/courses/${courseId}/modules/${module.id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      await onDeleted();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка удаления модуля");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2 rounded-lg border border-slate-100 p-2" onSubmit={onSave}>
      <p className="text-sm font-medium">Редактирование модуля</p>
      <input
        type="text"
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <textarea
        value={description}
        onChange={(event) => setDescription(event.target.value)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <input
        type="number"
        min={0}
        value={order}
        onChange={(event) => setOrder(Number(event.target.value))}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <select
        value={status}
        onChange={(event) => setStatus(event.target.value as ContentStatus)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      >
        {STATUS_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
        >
          Сохранить модуль
        </button>
        <button
          type="button"
          onClick={onDelete}
          disabled={saving}
          className="rounded-lg bg-rose-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-rose-400"
        >
          Удалить модуль
        </button>
      </div>
    </form>
  );
}

function LessonEditor({
  token,
  courseId,
  moduleId,
  lesson,
  onSaved,
  onDeleted,
  onError,
}: {
  token: string | null;
  courseId: number;
  moduleId: number;
  lesson: Lesson;
  onSaved: () => Promise<void>;
  onDeleted: () => Promise<void>;
  onError: (message: string) => void;
}) {
  const [title, setTitle] = useState(lesson.title);
  const [description, setDescription] = useState(lesson.description ?? "");
  const [order, setOrder] = useState(lesson.order);
  const [status, setStatus] = useState<ContentStatus>(lesson.status);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setTitle(lesson.title);
    setDescription(lesson.description ?? "");
    setOrder(lesson.order);
    setStatus(lesson.status);
  }, [lesson]);

  const onSave = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }

    setSaving(true);
    onError("");

    try {
      await apiFetch(`/courses/${courseId}/modules/${moduleId}/lessons/${lesson.id}`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          title,
          description: description || null,
          order: Number(order),
          status,
        }),
      });
      await onSaved();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка обновления урока");
    } finally {
      setSaving(false);
    }
  };

  const onDelete = async () => {
    if (!token) {
      return;
    }

    setSaving(true);
    onError("");

    try {
      await apiFetch(`/courses/${courseId}/modules/${moduleId}/lessons/${lesson.id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      await onDeleted();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка удаления урока");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2" onSubmit={onSave}>
      <p className="text-sm font-medium">Редактирование урока</p>
      <input
        type="text"
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <textarea
        value={description}
        onChange={(event) => setDescription(event.target.value)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <input
        type="number"
        min={0}
        value={order}
        onChange={(event) => setOrder(Number(event.target.value))}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <select
        value={status}
        onChange={(event) => setStatus(event.target.value as ContentStatus)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      >
        {STATUS_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
        >
          Сохранить урок
        </button>
        <button
          type="button"
          onClick={onDelete}
          disabled={saving}
          className="rounded-lg bg-rose-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-rose-400"
        >
          Удалить урок
        </button>
      </div>
    </form>
  );
}

function LessonCreateForm({
  token,
  courseId,
  moduleId,
  onCreated,
  onError,
}: {
  token: string | null;
  courseId: number;
  moduleId: number;
  onCreated: () => Promise<void>;
  onError: (message: string) => void;
}) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [order, setOrder] = useState(0);
  const [status, setStatus] = useState<ContentStatus>("draft");
  const [saving, setSaving] = useState(false);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }

    setSaving(true);
    onError("");

    try {
      await apiFetch(`/courses/${courseId}/modules/${moduleId}/lessons`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          title,
          description: description || null,
          order: Number(order),
          status,
        }),
      });

      setTitle("");
      setDescription("");
      setOrder(0);
      setStatus("draft");

      await onCreated();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка добавления урока");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2 rounded-lg border border-slate-200 p-3" onSubmit={onSubmit}>
      <p className="text-sm font-medium">Добавить урок</p>
      <input
        type="text"
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        placeholder="Название урока"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <textarea
        value={description}
        onChange={(event) => setDescription(event.target.value)}
        placeholder="Описание урока"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <input
        type="number"
        min={0}
        value={order}
        onChange={(event) => setOrder(Number(event.target.value))}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <select
        value={status}
        onChange={(event) => setStatus(event.target.value as ContentStatus)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      >
        {STATUS_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <button
        type="submit"
        disabled={saving}
        className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
      >
        Добавить урок
      </button>
    </form>
  );
}
