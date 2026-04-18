import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import RichTextEditor from "../components/RichTextEditor";
import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch, resolveApiAssetUrl } from "../lib/api";
import { SCRATCH_BLOCK_GROUPS, getScratchBlockLabel, isScratchEventOpcode } from "../lib/scratchBlocks";
import type {
  ContentStatus,
  Course,
  CourseModule,
  CourseStructure,
  Lesson,
  LessonQuizTeacher,
  LessonStep,
  MediaSize,
  ScratchTaskType,
  StepBlockType,
} from "../types/course";

const STATUS_OPTIONS: Array<{ label: string; value: ContentStatus }> = [
  { label: "Черновик", value: "draft" },
  { label: "Опубликован", value: "published" },
];

const STEP_TYPES: Array<{ value: StepBlockType; label: string }> = [
  { value: "text", label: "Текст" },
  { value: "image", label: "Изображение" },
  { value: "video", label: "Видео" },
  { value: "scratch", label: "Scratch-задание" },
];
const STEP_KIND_OPTIONS: Array<{ value: StepBlockType | "quiz"; label: string }> = [
  ...STEP_TYPES,
  { value: "quiz", label: "Квиз" },
];

const MEDIA_SIZES: Array<{ value: MediaSize; label: string }> = [
  { value: "small", label: "Маленький" },
  { value: "medium", label: "Средний" },
  { value: "large", label: "Большой" },
];

const SCRATCH_TASK_TYPES: Array<{ value: ScratchTaskType; label: string }> = [
  { value: "scratch_structural", label: "Автопроверка" },
  { value: "scratch_creative", label: "Творческое (учителю)" },
];

type TeacherSelection =
  | { type: "course" }
  | { type: "module"; moduleId: number }
  | { type: "lesson"; moduleId: number; lessonId: number }
  | { type: "step"; moduleId: number; lessonId: number; stepId: number }
  | { type: "quiz"; moduleId: number; lessonId: number; quizId: number }
  | { type: "create-module" }
  | { type: "create-lesson"; moduleId: number }
  | { type: "create-step"; moduleId: number; lessonId: number };

type StepPayload = {
  title: string | null;
  block_type: StepBlockType;
  content: string;
  scratch_task_type: ScratchTaskType | null;
  scratch_rules: {
    required_blocks: string[];
    required_events: string[];
    require_loop: boolean;
  } | null;
  media_url: string | null;
  media_size: MediaSize;
  order: number;
};
type TeacherStepKind = StepBlockType | "quiz";
type QuizOptionPayload = {
  text: string;
  is_correct: boolean;
  order: number;
};
type QuizPayload = {
  question: string;
  hint: string | null;
  image_url: string | null;
  order: number;
  options: QuizOptionPayload[];
};
const MAX_QUIZ_OPTIONS = 10;

type UploadedMediaResponse = {
  url: string;
};

function normalizeAuthToken(value: string | null | undefined): string | null {
  if (!value) {
    return null;
  }
  let token = value.trim();
  if (!token) {
    return null;
  }
  if (
    (token.startsWith("\"") && token.endsWith("\"")) ||
    (token.startsWith("'") && token.endsWith("'"))
  ) {
    token = token.slice(1, -1).trim();
  }
  if (token.toLowerCase().startsWith("bearer ")) {
    token = token.slice(7).trim();
  }
  if (!token) {
    return null;
  }
  return token;
}

function splitScratchSelection(opcodes: string[]): { required_blocks: string[]; required_events: string[] } {
  return {
    required_blocks: opcodes.filter((opcode) => !isScratchEventOpcode(opcode)),
    required_events: opcodes.filter((opcode) => isScratchEventOpcode(opcode)),
  };
}

function mergeScratchSelection(step: LessonStep): string[] {
  const selected = new Set([
    ...(step.scratch_rules?.required_blocks ?? []),
    ...(step.scratch_rules?.required_events ?? []),
  ]);
  return Array.from(selected);
}

async function uploadStepImage(lessonId: number, token: string, file: File): Promise<string> {
  const form = new FormData();
  form.append("file", file);
  const response = await apiFetch<UploadedMediaResponse>(`/lessons/${lessonId}/steps/media`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  return response.url;
}

function LessonStepStars({ total = 0, completed = 0 }: { total?: number | null; completed?: number | null }) {
  const totalSteps = Math.max(0, total ?? 0);
  const completedSteps = Math.max(0, Math.min(completed ?? 0, totalSteps));

  if (totalSteps === 0) {
    return <span className="text-xs text-slate-500">Шагов пока нет</span>;
  }

  return (
    <div className="flex flex-wrap gap-1" aria-label={`Пройдено шагов: ${completedSteps} из ${totalSteps}`}>
      {Array.from({ length: totalSteps }).map((_, index) => (
        <span key={`lesson-star-${index}`} className={index < completedSteps ? "text-yellow-400" : "text-slate-300"}>
          ★
        </span>
      ))}
    </div>
  );
}

export default function CoursesPage() {
  const { token, user } = useAuth();

  const [courses, setCourses] = useState<Course[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(null);
  const [selectedCourse, setSelectedCourse] = useState<CourseStructure | null>(null);
  const [selection, setSelection] = useState<TeacherSelection>({ type: "course" });
  const [courseStructures, setCourseStructures] = useState<Record<number, CourseStructure>>({});
  const [lessonStepsMap, setLessonStepsMap] = useState<Record<number, LessonStep[]>>({});
  const [lessonQuizzesMap, setLessonQuizzesMap] = useState<Record<number, LessonQuizTeacher[]>>({});
  const [loadingStepsMap, setLoadingStepsMap] = useState<Record<number, boolean>>({});
  const [expandedCourses, setExpandedCourses] = useState<Record<number, boolean>>({});
  const [expandedModules, setExpandedModules] = useState<Record<number, boolean>>({});
  const [expandedLessons, setExpandedLessons] = useState<Record<number, boolean>>({});

  const [courseTitle, setCourseTitle] = useState("");
  const [courseDescription, setCourseDescription] = useState("");
  const [courseStatus, setCourseStatus] = useState<ContentStatus>("draft");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const isTeacher = user?.role === "teacher";
  const authToken = useMemo(() => {
    const tokenFromState = normalizeAuthToken(token);
    if (tokenFromState) {
      return tokenFromState;
    }
    if (typeof window === "undefined") {
      return null;
    }
    return normalizeAuthToken(window.localStorage.getItem("auth_token"));
  }, [token]);

  const authHeader = useMemo(
    () => (authToken ? { Authorization: `Bearer ${authToken}` } : undefined),
    [authToken]
  );

  const loadCourse = async (courseId: number) => {
    if (!authHeader) {
      return;
    }

    const structure = await apiFetch<CourseStructure>(`/courses/${courseId}`, {
      headers: authHeader,
    });

    setCourseStructures((prev) => ({ ...prev, [courseId]: structure }));
    setSelectedCourse(structure);
    setCourseTitle(structure.title);
    setCourseDescription(structure.description ?? "");
    setCourseStatus(structure.status);
  };

  const loadLessonSteps = async (lessonId: number) => {
    if (!authHeader || !isTeacher) {
      return;
    }
    setLoadingStepsMap((prev) => ({ ...prev, [lessonId]: true }));
    try {
      const steps = await apiFetch<LessonStep[]>(`/lessons/${lessonId}/steps`, {
        headers: authHeader,
      });
      setLessonStepsMap((prev) => ({ ...prev, [lessonId]: steps }));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка загрузки шагов урока");
    } finally {
      setLoadingStepsMap((prev) => ({ ...prev, [lessonId]: false }));
    }
  };

  const loadLessonQuizzes = async (lessonId: number) => {
    if (!authHeader || !isTeacher) {
      return;
    }
    try {
      const quizzes = await apiFetch<LessonQuizTeacher[]>(`/lessons/${lessonId}/quizzes/manage`, {
        headers: authHeader,
      });
      setLessonQuizzesMap((prev) => ({ ...prev, [lessonId]: quizzes }));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка загрузки квизов урока");
    }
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

    if (!isTeacher) {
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
      setSelection({ type: "course" });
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
    setSelection({ type: "course" });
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

  const onSelectCourse = async (courseId: number) => {
    setSelectedCourseId(courseId);
    setSelection({ type: "course" });
    setMessage(null);
    if (!authHeader) {
      return;
    }

    try {
      if (isTeacher) {
        await loadCourse(courseId);
        return;
      }
      const nextExpanded = !(expandedCourses[courseId] ?? false);
      setExpandedCourses((prev) => ({ ...prev, [courseId]: nextExpanded }));
      if (nextExpanded && !courseStructures[courseId]) {
        const structure = await apiFetch<CourseStructure>(`/courses/${courseId}`, {
          headers: authHeader,
        });
        setCourseStructures((prev) => ({ ...prev, [courseId]: structure }));
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка загрузки курса");
    }
  };

  const onDeleteCourse = async (courseId: number, title: string) => {
    if (!authHeader || !isTeacher) {
      return;
    }
    const confirmed = window.confirm(`Удалить курс "${title}"?`);
    if (!confirmed) {
      return;
    }

    setSaving(true);
    setMessage(null);
    try {
      await apiFetch(`/courses/${courseId}`, {
        method: "DELETE",
        headers: authHeader,
      });
      if (selectedCourseId === courseId) {
        setSelectedCourseId(null);
        setSelectedCourse(null);
        setSelection({ type: "course" });
      }
      await loadCourses();
      setMessage("Курс удалён.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка удаления курса");
    } finally {
      setSaving(false);
    }
  };

  const toggleModule = (moduleId: number) => {
    setExpandedModules((prev) => ({ ...prev, [moduleId]: !(prev[moduleId] ?? true) }));
  };

  const toggleLesson = (lessonId: number) => {
    setExpandedLessons((prev) => ({ ...prev, [lessonId]: !(prev[lessonId] ?? true) }));
  };

  const selectedModule = useMemo(() => {
    if (!selectedCourse || (selection.type !== "module" && selection.type !== "lesson" && selection.type !== "step" && selection.type !== "quiz" && selection.type !== "create-lesson" && selection.type !== "create-step")) {
      return null;
    }
    const moduleId = selection.type === "module" ? selection.moduleId : selection.moduleId;
    return selectedCourse.modules.find((module) => module.id === moduleId) ?? null;
  }, [selectedCourse, selection]);

  const selectedLesson = useMemo(() => {
    if (!selectedModule || (selection.type !== "lesson" && selection.type !== "step" && selection.type !== "quiz" && selection.type !== "create-step")) {
      return null;
    }
    const lessonId = selection.type === "lesson" ? selection.lessonId : selection.lessonId;
    return selectedModule.lessons.find((lesson) => lesson.id === lessonId) ?? null;
  }, [selectedModule, selection]);

  const selectedStep = useMemo(() => {
    if (!selectedLesson || selection.type !== "step") {
      return null;
    }
    return (lessonStepsMap[selectedLesson.id] ?? []).find((step) => step.id === selection.stepId) ?? null;
  }, [selectedLesson, selection, lessonStepsMap]);

  const selectedQuiz = useMemo(() => {
    if (!selectedLesson || selection.type !== "quiz") {
      return null;
    }
    return (lessonQuizzesMap[selectedLesson.id] ?? []).find((quiz) => quiz.id === selection.quizId) ?? null;
  }, [selectedLesson, selection, lessonQuizzesMap]);

  if (!user) {
    return null;
  }

  const breadcrumbItems = [
    selectedCourse ? selectedCourse.title : "Курс",
    selectedModule?.title,
    selectedLesson?.title,
    selectedStep?.title ?? (selectedStep ? `Шаг #${selectedStep.id}` : undefined),
    selection.type === "quiz" && selectedQuiz ? `Квиз #${selectedQuiz.id}` : undefined,
  ].filter(Boolean) as string[];

  return (
    <RoleLayout title="Курсы">
      {loading ? (
        <p className="text-sm">Загрузка курсов...</p>
      ) : (
        <div className="space-y-6">
          <section className="space-y-2">
            <h2 className="text-base font-semibold">Список курсов</h2>
            {courses.length === 0 ? (
              <p className="text-sm text-slate-700">
                {isTeacher ? "Курсов пока нет." : "Курсы пока не назначены вашей группе."}
              </p>
            ) : (
              <ul className="grid gap-2 sm:grid-cols-2">
                {courses.map((course) => (
                  <li key={course.id} className={`rounded-lg border p-3 ${selectedCourseId === course.id ? "border-sky-400 bg-sky-50" : "border-slate-200"}`}>
                    <div className="flex items-start gap-2">
                      <button
                        type="button"
                        onClick={() => onSelectCourse(course.id)}
                        className="w-full text-left"
                      >
                        <p className="font-medium">{course.title}</p>
                        {resolveApiAssetUrl(course.banner_url) ? (
                          <img
                            src={resolveApiAssetUrl(course.banner_url) as string}
                            alt={`Баннер курса ${course.title}`}
                            className="mt-2 h-28 w-full rounded-lg object-cover"
                          />
                        ) : null}
                        {isTeacher ? (
                          <p className="text-sm text-slate-600">
                            Статус: {course.status === "published" ? "Опубликован" : "Черновик"}
                          </p>
                        ) : null}
                      </button>
                      {isTeacher ? (
                        <button
                          type="button"
                          onClick={() => void onDeleteCourse(course.id, course.title)}
                          className="rounded-lg border border-rose-200 px-2 py-1 text-sm text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                          aria-label={`Удалить курс ${course.title}`}
                          title="Удалить курс"
                          disabled={saving}
                        >
                          🗑
                        </button>
                      ) : null}
                    </div>
                    {!isTeacher && (expandedCourses[course.id] ?? false) ? (
                      <div className="mt-3 rounded-lg bg-slate-50 p-3">
                        {courseStructures[course.id] ? (
                          <StudentCourseStructure
                            course={courseStructures[course.id]}
                            expandedModules={expandedModules}
                            expandedLessons={expandedLessons}
                            onToggleModule={toggleModule}
                            onToggleLesson={toggleLesson}
                          />
                        ) : (
                          <p className="text-sm text-slate-600">Загрузка структуры курса...</p>
                        )}
                      </div>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </section>

          {isTeacher ? (
            <section className="space-y-4 border-t border-slate-200 pt-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-semibold">Редактор курса</h2>
                <button
                  type="button"
                  onClick={onStartNewCourse}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  Новый курс
                </button>
              </div>
              {!selectedCourse ? (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <p className="mb-3 text-sm text-slate-700">
                    Выберите курс из списка выше или создайте новый.
                  </p>
                  <form className="space-y-3" onSubmit={onCreateCourse}>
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
                      Создать курс
                    </button>
                  </form>
                </div>
              ) : (
                <div className="grid gap-4 lg:grid-cols-[320px,1fr]">
                  <TeacherStructureTree
                    course={selectedCourse}
                    selection={selection}
                    expandedModules={expandedModules}
                    expandedLessons={expandedLessons}
                    lessonStepsMap={lessonStepsMap}
                    lessonQuizzesMap={lessonQuizzesMap}
                    loadingStepsMap={loadingStepsMap}
                    onToggleModule={toggleModule}
                    onToggleLesson={toggleLesson}
                    onSelectModule={(moduleId) => setSelection({ type: "module", moduleId })}
                    onSelectLesson={async (moduleId, lessonId) => {
                      setMessage(null);
                      setSelection({ type: "lesson", moduleId, lessonId });
                      if (!lessonStepsMap[lessonId]) {
                        await loadLessonSteps(lessonId);
                      }
                      if (!lessonQuizzesMap[lessonId]) {
                        await loadLessonQuizzes(lessonId);
                      }
                    }}
                    onSelectStep={(moduleId, lessonId, stepId) => setSelection({ type: "step", moduleId, lessonId, stepId })}
                    onSelectQuiz={(moduleId, lessonId, quizId) => setSelection({ type: "quiz", moduleId, lessonId, quizId })}
                    onCreateModule={() => setSelection({ type: "create-module" })}
                    onCreateLesson={(moduleId) => setSelection({ type: "create-lesson", moduleId })}
                    onCreateStep={async (moduleId, lessonId) => {
                      setMessage(null);
                      setSelection({ type: "create-step", moduleId, lessonId });
                      if (!lessonStepsMap[lessonId]) {
                        await loadLessonSteps(lessonId);
                      }
                      if (!lessonQuizzesMap[lessonId]) {
                        await loadLessonQuizzes(lessonId);
                      }
                    }}
                  />

                  <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
                    <p className="text-xs uppercase tracking-wide text-slate-500">Навигация</p>
                    <p className="text-sm font-medium text-slate-700">{breadcrumbItems.join(" / ")}</p>

                    <TeacherEditorPanel
                      token={authToken}
                      saving={saving}
                      selection={selection}
                      course={selectedCourse}
                      selectedModule={selectedModule}
                      selectedLesson={selectedLesson}
                      selectedStep={selectedStep}
                      selectedQuiz={selectedQuiz}
                      courseTitle={courseTitle}
                      courseDescription={courseDescription}
                      courseStatus={courseStatus}
                      onCourseTitle={setCourseTitle}
                      onCourseDescription={setCourseDescription}
                      onCourseStatus={setCourseStatus}
                      onUpdateCourse={onUpdateCourse}
                      onCreated={async () => {
                        await loadCourse(selectedCourse.id);
                        await refreshCoursesListOnly();
                      }}
                      onChanged={async () => {
                        await loadCourse(selectedCourse.id);
                        if (selectedLesson) {
                          await loadLessonSteps(selectedLesson.id);
                          await loadLessonQuizzes(selectedLesson.id);
                        }
                        await refreshCoursesListOnly();
                      }}
                      setMessage={setMessage}
                      lessonSteps={selectedLesson ? (lessonStepsMap[selectedLesson.id] ?? []) : []}
                      lessonQuizzes={selectedLesson ? (lessonQuizzesMap[selectedLesson.id] ?? []) : []}
                    />
                  </div>
                </div>
              )}
            </section>
          ) : null}

          {message ? <p className="text-sm text-slate-700">{message}</p> : null}
        </div>
      )}
    </RoleLayout>
  );
}

function TeacherStructureTree({
  course,
  selection,
  expandedModules,
  expandedLessons,
  lessonStepsMap,
  lessonQuizzesMap,
  loadingStepsMap,
  onToggleModule,
  onToggleLesson,
  onSelectModule,
  onSelectLesson,
  onSelectStep,
  onSelectQuiz,
  onCreateModule,
  onCreateLesson,
  onCreateStep,
}: {
  course: CourseStructure;
  selection: TeacherSelection;
  expandedModules: Record<number, boolean>;
  expandedLessons: Record<number, boolean>;
  lessonStepsMap: Record<number, LessonStep[]>;
  lessonQuizzesMap: Record<number, LessonQuizTeacher[]>;
  loadingStepsMap: Record<number, boolean>;
  onToggleModule: (moduleId: number) => void;
  onToggleLesson: (lessonId: number) => void;
  onSelectModule: (moduleId: number) => void;
  onSelectLesson: (moduleId: number, lessonId: number) => Promise<void>;
  onSelectStep: (moduleId: number, lessonId: number, stepId: number) => void;
  onSelectQuiz: (moduleId: number, lessonId: number, quizId: number) => void;
  onCreateModule: () => void;
  onCreateLesson: (moduleId: number) => void;
  onCreateStep: (moduleId: number, lessonId: number) => Promise<void>;
}) {
  return (
    <aside className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
      <div className="flex items-center justify-between">
        <p className="text-sm font-semibold text-slate-700">Структура курса</p>
        <button type="button" onClick={onCreateModule} className="rounded border border-slate-300 px-2 py-1 text-xs">
          + Модуль
        </button>
      </div>
      <ul className="space-y-2">
        {course.modules.length === 0 ? (
          <li className="rounded-lg border border-dashed border-slate-300 bg-white p-2 text-xs text-slate-600">
            Добавьте первый модуль.
          </li>
        ) : (
          course.modules.map((module) => (
            <li key={module.id} className="rounded-lg border border-slate-200 bg-white p-2">
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => onToggleModule(module.id)}
                  className="rounded border border-slate-300 px-1 text-xs"
                  aria-label={`toggle-module-${module.id}`}
                >
                  {(expandedModules[module.id] ?? true) ? "−" : "+"}
                </button>
                <button
                  type="button"
                  onClick={() => onSelectModule(module.id)}
                  className={`flex-1 rounded px-2 py-1 text-left text-sm ${selection.type === "module" && selection.moduleId === module.id ? "bg-sky-100 text-sky-900" : "hover:bg-slate-100"}`}
                >
                  Модуль: {module.title}
                </button>
                <button type="button" onClick={() => onCreateLesson(module.id)} className="rounded border border-slate-300 px-1 text-xs">
                  + Урок
                </button>
              </div>
              {(expandedModules[module.id] ?? true) ? (
                <ul className="mt-2 space-y-1 pl-5">
                  {module.lessons.length === 0 ? (
                    <li className="text-xs text-slate-500">Добавьте первый урок.</li>
                  ) : (
                    module.lessons.map((lesson) => (
                      <li key={lesson.id} className="rounded border border-slate-100 bg-slate-50 p-1">
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => onToggleLesson(lesson.id)}
                            className="rounded border border-slate-300 px-1 text-xs"
                            aria-label={`toggle-lesson-${lesson.id}`}
                          >
                            {(expandedLessons[lesson.id] ?? true) ? "−" : "+"}
                          </button>
                          <button
                            type="button"
                            onClick={() => void onSelectLesson(module.id, lesson.id)}
                            className={`flex-1 rounded px-2 py-1 text-left text-xs ${selection.type === "lesson" && selection.lessonId === lesson.id ? "bg-emerald-100 text-emerald-900" : "hover:bg-slate-100"}`}
                          >
                            Урок: {lesson.title}
                          </button>
                          <button type="button" onClick={() => void onCreateStep(module.id, lesson.id)} className="rounded border border-slate-300 px-1 text-[10px]">
                            + Шаг
                          </button>
                        </div>
                        {(expandedLessons[lesson.id] ?? true) ? (
                          <ul className="mt-1 space-y-1 pl-4">
                            {loadingStepsMap[lesson.id] ? (
                              <li className="text-[11px] text-slate-500">Загрузка шагов...</li>
                            ) : (lessonStepsMap[lesson.id] ?? []).length === 0 ? (
                              <li className="text-[11px] text-slate-500">Добавьте первый шаг.</li>
                            ) : (
                              <>
                                {(lessonStepsMap[lesson.id] ?? []).map((step) => (
                                  <li key={`step-${step.id}`}>
                                    <button
                                      type="button"
                                      onClick={() => onSelectStep(module.id, lesson.id, step.id)}
                                      className={`w-full rounded px-2 py-1 text-left text-[11px] ${selection.type === "step" && selection.stepId === step.id ? "bg-amber-100 text-amber-900" : "hover:bg-slate-100"}`}
                                    >
                                      Шаг: {step.title ?? `#${step.id}`} ({step.block_type})
                                    </button>
                                  </li>
                                ))}
                                {(lessonQuizzesMap[lesson.id] ?? []).map((quiz) => (
                                  <li key={`quiz-${quiz.id}`}>
                                    <button
                                      type="button"
                                      onClick={() => onSelectQuiz(module.id, lesson.id, quiz.id)}
                                      className={`w-full rounded px-2 py-1 text-left text-[11px] ${selection.type === "quiz" && selection.quizId === quiz.id ? "bg-violet-100 text-violet-900" : "hover:bg-slate-100"}`}
                                    >
                                      Квиз: {quiz.question || `#${quiz.id}`}
                                    </button>
                                  </li>
                                ))}
                              </>
                            )}
                          </ul>
                        ) : null}
                      </li>
                    ))
                  )}
                </ul>
              ) : null}
            </li>
          ))
        )}
      </ul>
    </aside>
  );
}

function TeacherEditorPanel({
  token,
  saving,
  selection,
  course,
  selectedModule,
  selectedLesson,
  selectedStep,
  selectedQuiz,
  courseTitle,
  courseDescription,
  courseStatus,
  onCourseTitle,
  onCourseDescription,
  onCourseStatus,
  onUpdateCourse,
  onCreated,
  onChanged,
  setMessage,
  lessonSteps,
  lessonQuizzes,
}: {
  token: string | null;
  saving: boolean;
  selection: TeacherSelection;
  course: CourseStructure;
  selectedModule: CourseModule | null;
  selectedLesson: Lesson | null;
  selectedStep: LessonStep | null;
  selectedQuiz: LessonQuizTeacher | null;
  courseTitle: string;
  courseDescription: string;
  courseStatus: ContentStatus;
  onCourseTitle: (value: string) => void;
  onCourseDescription: (value: string) => void;
  onCourseStatus: (value: ContentStatus) => void;
  onUpdateCourse: (event: FormEvent) => Promise<void>;
  onCreated: () => Promise<void>;
  onChanged: () => Promise<void>;
  setMessage: (message: string | null) => void;
  lessonSteps: LessonStep[];
  lessonQuizzes: LessonQuizTeacher[];
}) {
  if (selection.type === "create-module") {
    return (
      <ModuleCreateForm
        token={token}
        courseId={course.id}
        onCreated={async () => {
          await onCreated();
          setMessage("Модуль добавлен.");
        }}
        onError={(msg) => setMessage(msg)}
      />
    );
  }

  if (selection.type === "create-lesson" && selectedModule) {
    return (
      <LessonCreateForm
        token={token}
        courseId={course.id}
        moduleId={selectedModule.id}
        onCreated={async () => {
          await onCreated();
          setMessage("Урок добавлен.");
        }}
        onError={(msg) => setMessage(msg)}
      />
    );
  }

  if (selection.type === "create-step" && selectedLesson) {
    return (
      <StepCreateForm
        token={token}
        lessonId={selectedLesson.id}
        suggestedOrder={lessonSteps.length}
        suggestedQuizOrder={lessonQuizzes.length}
        onCreated={async () => {
          await onChanged();
          setMessage("Шаг добавлен.");
        }}
        onError={(msg) => setMessage(msg)}
      />
    );
  }

  if (selection.type === "module" && selectedModule) {
    return (
      <ModuleEditor
        token={token}
        courseId={course.id}
        module={selectedModule}
        onSaved={async () => {
          await onChanged();
          setMessage("Модуль обновлён.");
        }}
        onDeleted={async () => {
          await onChanged();
          setMessage("Модуль удалён.");
        }}
        onError={(msg) => setMessage(msg)}
      />
    );
  }

  if (selection.type === "lesson" && selectedLesson && selectedModule) {
    return (
      <div className="space-y-3">
        <LessonEditor
          token={token}
          courseId={course.id}
          moduleId={selectedModule.id}
          lesson={selectedLesson}
          onSaved={async () => {
            await onChanged();
            setMessage("Урок обновлён.");
          }}
          onDeleted={async () => {
            await onChanged();
            setMessage("Урок удалён.");
          }}
          onError={(msg) => setMessage(msg)}
        />
        <p className="text-xs text-slate-500">Чтобы редактировать шаг, выберите его в дереве слева.</p>
      </div>
    );
  }

  if (selection.type === "step" && selectedStep && selectedLesson) {
    return (
      <StepEditorForm
        token={token}
        lessonId={selectedLesson.id}
        step={selectedStep}
        onChanged={onChanged}
        onError={(msg) => setMessage(msg)}
      />
    );
  }

  if (selection.type === "quiz" && selectedQuiz && selectedLesson) {
    return (
      <QuizEditorForm
        token={token}
        lessonId={selectedLesson.id}
        quiz={selectedQuiz}
        onChanged={onChanged}
        onError={(msg) => setMessage(msg)}
      />
    );
  }

  return (
    <form className="space-y-3" onSubmit={(event) => void onUpdateCourse(event)}>
      <p className="text-sm font-semibold text-slate-700">Редактирование курса</p>
      <input
        type="text"
        value={courseTitle}
        onChange={(event) => onCourseTitle(event.target.value)}
        placeholder="Название курса"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <textarea
        value={courseDescription}
        onChange={(event) => onCourseDescription(event.target.value)}
        placeholder="Описание курса"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <select
        value={courseStatus}
        onChange={(event) => onCourseStatus(event.target.value as ContentStatus)}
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
        Сохранить курс
      </button>
    </form>
  );
}

function ModuleCreateForm({
  token,
  courseId,
  onCreated,
  onError,
}: {
  token: string | null;
  courseId: number;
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
      await apiFetch(`/courses/${courseId}/modules`, {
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
      onError(error instanceof Error ? error.message : "Ошибка добавления модуля");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2 rounded-lg border border-slate-200 p-3" onSubmit={onSubmit}>
      <p className="text-sm font-medium">Добавить модуль</p>
      <input type="text" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Название модуля" className="w-full rounded-lg border border-slate-300 px-3 py-2" required />
      <textarea value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Описание модуля" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
      <input type="number" min={0} value={order} onChange={(event) => setOrder(Number(event.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2" required />
      <select value={status} onChange={(event) => setStatus(event.target.value as ContentStatus)} className="w-full rounded-lg border border-slate-300 px-3 py-2">
        {STATUS_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <button type="submit" disabled={saving} className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400">Добавить модуль</button>
    </form>
  );
}

function ScratchBlocksSelect({
  selectedOpcodes,
  onToggle,
}: {
  selectedOpcodes: string[];
  onToggle: (opcode: string) => void;
}) {
  const groups = Object.entries(SCRATCH_BLOCK_GROUPS);
  return (
    <details className="rounded-lg border border-slate-300 bg-white">
      <summary className="cursor-pointer px-3 py-2 text-sm font-medium">Выбрать блоки ({selectedOpcodes.length})</summary>
      <div className="max-h-64 space-y-2 overflow-y-auto border-t border-slate-200 px-3 py-2">
        {groups.map(([group, blocks]) => (
          <div key={group}>
            <p className="text-xs font-semibold text-slate-500">{group}</p>
            {blocks.map((block) => (
              <label key={block.opcode} className="flex items-center gap-2 text-xs">
                <input type="checkbox" checked={selectedOpcodes.includes(block.opcode)} onChange={() => onToggle(block.opcode)} />
                <span>{block.label}</span>
              </label>
            ))}
          </div>
        ))}
      </div>
    </details>
  );
}

function StepCreateForm({
  token,
  lessonId,
  suggestedOrder,
  suggestedQuizOrder,
  onCreated,
  onError,
}: {
  token: string | null;
  lessonId: number;
  suggestedOrder: number;
  suggestedQuizOrder: number;
  onCreated: () => Promise<void>;
  onError: (message: string) => void;
}) {
  const [title, setTitle] = useState("");
  const [blockType, setBlockType] = useState<TeacherStepKind>("text");
  const [content, setContent] = useState("<p></p>");
  const [mediaUrl, setMediaUrl] = useState("");
  const [mediaSize, setMediaSize] = useState<MediaSize>("medium");
  const [order, setOrder] = useState(suggestedOrder);
  const [scratchTaskType, setScratchTaskType] = useState<ScratchTaskType>("scratch_creative");
  const [selectedScratchOpcodes, setSelectedScratchOpcodes] = useState<string[]>(["event_whenflagclicked"]);
  const [requireLoop, setRequireLoop] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [quizQuestion, setQuizQuestion] = useState("");
  const [quizHint, setQuizHint] = useState("");
  const [quizImageUrl, setQuizImageUrl] = useState("");
  const [quizOptions, setQuizOptions] = useState<QuizOptionPayload[]>([
    { text: "", is_correct: true, order: 0 },
    { text: "", is_correct: false, order: 1 },
  ]);
  const [quizOrder, setQuizOrder] = useState(suggestedQuizOrder);

  useEffect(() => setOrder(suggestedOrder), [suggestedOrder]);
  useEffect(() => setQuizOrder(suggestedQuizOrder), [suggestedQuizOrder]);

  const updateQuizOptionText = (index: number, text: string) => {
    setQuizOptions((prev) => prev.map((item, idx) => (idx === index ? { ...item, text } : item)));
  };
  const toggleQuizOptionCorrect = (index: number) => {
    setQuizOptions((prev) => prev.map((item, idx) => (idx === index ? { ...item, is_correct: !item.is_correct } : item)));
  };
  const addQuizOption = () => {
    setQuizOptions((prev) => {
      if (prev.length >= MAX_QUIZ_OPTIONS) {
        return prev;
      }
      return [...prev, { text: "", is_correct: false, order: prev.length }];
    });
  };
  const removeQuizOption = (index: number) => {
    setQuizOptions((prev) => {
      if (prev.length <= 2) {
        return prev;
      }
      const next = prev.filter((_, idx) => idx !== index).map((item, idx) => ({ ...item, order: idx }));
      if (!next.some((item) => item.is_correct)) {
        next[0] = { ...next[0], is_correct: true };
      }
      return next;
    });
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }
    setSaving(true);
    onError("");
    try {
      if (blockType === "quiz") {
        const quizPayload: QuizPayload = {
          question: quizQuestion,
          hint: quizHint || null,
          image_url: quizImageUrl || null,
          order: Number(quizOrder),
          options: quizOptions.map((item, idx) => ({ ...item, order: idx })),
        };
        if (!quizPayload.options.some((item) => item.is_correct)) {
          onError("Отметьте хотя бы один правильный вариант.");
          return;
        }
        await apiFetch(`/lessons/${lessonId}/quizzes`, {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
          body: JSON.stringify(quizPayload),
        });
        setQuizQuestion("");
        setQuizHint("");
        setQuizImageUrl("");
        setQuizOrder(suggestedQuizOrder);
        setQuizOptions([
          { text: "", is_correct: true, order: 0 },
          { text: "", is_correct: false, order: 1 },
        ]);
      } else {
        const payload: StepPayload = {
          title: title || null,
          block_type: blockType,
          content,
          scratch_task_type: blockType === "scratch" ? scratchTaskType : null,
          scratch_rules:
            blockType === "scratch" && scratchTaskType === "scratch_structural"
              ? { ...splitScratchSelection(selectedScratchOpcodes), require_loop: requireLoop }
              : null,
          media_url: mediaUrl || null,
          media_size: mediaSize,
          order: Number(order),
        };
        await apiFetch(`/lessons/${lessonId}/steps`, {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
          body: JSON.stringify(payload),
        });
      }
      await onCreated();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка добавления шага");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2 rounded-lg border border-slate-200 p-3" onSubmit={onSubmit}>
      <p className="text-sm font-medium">Добавить шаг</p>
      <input type="text" value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Заголовок шага" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
      <select value={blockType} onChange={(event) => setBlockType(event.target.value as TeacherStepKind)} className="w-full rounded-lg border border-slate-300 px-3 py-2">
        {STEP_KIND_OPTIONS.map((type) => (
          <option key={type.value} value={type.value}>
            {type.label}
          </option>
        ))}
      </select>
      {blockType === "quiz" ? (
        <div className="space-y-2 rounded-lg border border-slate-200 p-2">
          <textarea
            value={quizQuestion}
            onChange={(event) => setQuizQuestion(event.target.value)}
            placeholder="Текст вопроса"
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
            required
          />
          <input
            type="text"
            value={quizHint}
            onChange={(event) => setQuizHint(event.target.value)}
            placeholder="Подсказка (опционально)"
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
          />
          <input
            type="url"
            value={quizImageUrl}
            onChange={(event) => setQuizImageUrl(event.target.value)}
            placeholder="URL изображения к квизу (опционально)"
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
          />
          <input
            type="file"
            accept="image/*"
            onChange={async (event) => {
              const file = event.target.files?.[0];
              if (!file || !token) {
                return;
              }
              setUploading(true);
              onError("");
              try {
                const url = await uploadStepImage(lessonId, token, file);
                setQuizImageUrl(url);
              } catch (error) {
                onError(error instanceof Error ? error.message : "Ошибка загрузки изображения");
              } finally {
                setUploading(false);
                event.currentTarget.value = "";
              }
            }}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="space-y-2">
            {quizOptions.map((option, index) => (
              <div key={`quiz-create-option-${index}`} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={option.is_correct}
                  onChange={() => toggleQuizOptionCorrect(index)}
                  aria-label={`Правильный вариант ${index + 1}`}
                />
                <input
                  type="text"
                  value={option.text}
                  onChange={(event) => updateQuizOptionText(index, event.target.value)}
                  placeholder={`Вариант ${index + 1}`}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2"
                  required
                />
                <button
                  type="button"
                  onClick={() => removeQuizOption(index)}
                  disabled={quizOptions.length <= 2}
                  className="rounded border border-slate-300 px-2 py-1 text-xs disabled:opacity-50"
                >
                  –
                </button>
              </div>
            ))}
          </div>
          <button
            type="button"
            onClick={addQuizOption}
            disabled={quizOptions.length >= MAX_QUIZ_OPTIONS}
            className="rounded border border-slate-300 px-3 py-2 text-xs disabled:opacity-50"
          >
            + Добавить вариант ({quizOptions.length}/{MAX_QUIZ_OPTIONS})
          </button>
          <input
            type="number"
            min={0}
            value={quizOrder}
            onChange={(event) => setQuizOrder(Number(event.target.value))}
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
            required
          />
        </div>
      ) : (
        <RichTextEditor value={content} onChange={setContent} placeholder="Содержимое шага" />
      )}
      {blockType === "scratch" ? (
        <div className="space-y-2 rounded-lg border border-slate-200 p-2">
          <select value={scratchTaskType} onChange={(event) => setScratchTaskType(event.target.value as ScratchTaskType)} className="w-full rounded-lg border border-slate-300 px-3 py-2">
            {SCRATCH_TASK_TYPES.map((type) => (
              <option key={type.value} value={type.value}>
                {type.label}
              </option>
            ))}
          </select>
          {scratchTaskType === "scratch_structural" ? (
            <>
              <ScratchBlocksSelect selectedOpcodes={selectedScratchOpcodes} onToggle={(opcode) => setSelectedScratchOpcodes((prev) => (prev.includes(opcode) ? prev.filter((item) => item !== opcode) : [...prev, opcode]))} />
              <p className="text-xs text-slate-600">Выбрано: {selectedScratchOpcodes.map((opcode) => getScratchBlockLabel(opcode)).join(", ")}</p>
              <label className="flex items-center gap-2 text-xs">
                <input type="checkbox" checked={requireLoop} onChange={(event) => setRequireLoop(event.target.checked)} />
                Требовать цикл
              </label>
            </>
          ) : null}
        </div>
      ) : null}
      {blockType !== "quiz" ? (
        <input type="url" value={mediaUrl} onChange={(event) => setMediaUrl(event.target.value)} placeholder="URL медиа (опционально)" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
      ) : null}
      {blockType !== "quiz" ? (
      <input
        type="file"
        accept="image/*"
        onChange={async (event) => {
          const file = event.target.files?.[0];
          if (!file || !token) {
            return;
          }
          setUploading(true);
          onError("");
          try {
            const url = await uploadStepImage(lessonId, token, file);
            setMediaUrl(url);
          } catch (error) {
            onError(error instanceof Error ? error.message : "Ошибка загрузки изображения");
          } finally {
            setUploading(false);
            event.currentTarget.value = "";
          }
        }}
        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
      />
      ) : null}
      {uploading ? <p className="text-xs text-slate-500">Загрузка фото...</p> : null}
      {blockType !== "quiz" ? (
      <select value={mediaSize} onChange={(event) => setMediaSize(event.target.value as MediaSize)} className="w-full rounded-lg border border-slate-300 px-3 py-2">
        {MEDIA_SIZES.map((size) => (
          <option key={size.value} value={size.value}>
            Размер медиа: {size.label}
          </option>
        ))}
      </select>
      ) : null}
      {blockType !== "quiz" ? (
      <input type="number" min={0} value={order} onChange={(event) => setOrder(Number(event.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2" required />
      ) : null}
      <button type="submit" disabled={saving} className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400">Добавить шаг</button>
    </form>
  );
}

function StepEditorForm({
  token,
  lessonId,
  step,
  onChanged,
  onError,
}: {
  token: string | null;
  lessonId: number;
  step: LessonStep;
  onChanged: () => Promise<void>;
  onError: (message: string) => void;
}) {
  const [title, setTitle] = useState(step.title ?? "");
  const [blockType, setBlockType] = useState<StepBlockType>(step.block_type);
  const [content, setContent] = useState(step.content);
  const [mediaUrl, setMediaUrl] = useState(step.media_url ?? "");
  const [mediaSize, setMediaSize] = useState<MediaSize>(step.media_size);
  const [order, setOrder] = useState(step.order);
  const [scratchTaskType, setScratchTaskType] = useState<ScratchTaskType>(step.scratch_task_type ?? "scratch_creative");
  const [selectedScratchOpcodes, setSelectedScratchOpcodes] = useState<string[]>(mergeScratchSelection(step));
  const [requireLoop, setRequireLoop] = useState(step.scratch_rules?.require_loop ?? false);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setTitle(step.title ?? "");
    setBlockType(step.block_type);
    setContent(step.content);
    setMediaUrl(step.media_url ?? "");
    setMediaSize(step.media_size);
    setOrder(step.order);
    setScratchTaskType(step.scratch_task_type ?? "scratch_creative");
    setSelectedScratchOpcodes(mergeScratchSelection(step));
    setRequireLoop(step.scratch_rules?.require_loop ?? false);
  }, [step]);

  const onSave = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }
    setSaving(true);
    onError("");
    const payload: StepPayload = {
      title: title || null,
      block_type: blockType,
      content,
      scratch_task_type: blockType === "scratch" ? scratchTaskType : null,
      scratch_rules:
        blockType === "scratch" && scratchTaskType === "scratch_structural"
          ? { ...splitScratchSelection(selectedScratchOpcodes), require_loop: requireLoop }
          : null,
      media_url: mediaUrl || null,
      media_size: mediaSize,
      order: Number(order),
    };
    try {
      await apiFetch(`/lessons/${lessonId}/steps/${step.id}`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify(payload),
      });
      await onChanged();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка обновления шага");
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
      await apiFetch(`/lessons/${lessonId}/steps/${step.id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      await onChanged();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка удаления шага");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2 rounded-lg border border-slate-200 p-3" onSubmit={onSave}>
      <p className="text-sm font-medium">Редактирование шага</p>
      <input type="text" value={title} onChange={(event) => setTitle(event.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
      <select value={blockType} onChange={(event) => setBlockType(event.target.value as StepBlockType)} className="w-full rounded-lg border border-slate-300 px-3 py-2">
        {STEP_TYPES.map((type) => (
          <option key={type.value} value={type.value}>
            {type.label}
          </option>
        ))}
      </select>
      <RichTextEditor value={content} onChange={setContent} />
      {blockType === "scratch" ? (
        <div className="space-y-2 rounded-lg border border-slate-200 p-2">
          <select value={scratchTaskType} onChange={(event) => setScratchTaskType(event.target.value as ScratchTaskType)} className="w-full rounded-lg border border-slate-300 px-3 py-2">
            {SCRATCH_TASK_TYPES.map((type) => (
              <option key={type.value} value={type.value}>
                {type.label}
              </option>
            ))}
          </select>
          {scratchTaskType === "scratch_structural" ? (
            <>
              <ScratchBlocksSelect selectedOpcodes={selectedScratchOpcodes} onToggle={(opcode) => setSelectedScratchOpcodes((prev) => (prev.includes(opcode) ? prev.filter((item) => item !== opcode) : [...prev, opcode]))} />
              <p className="text-xs text-slate-600">Выбрано: {selectedScratchOpcodes.map((opcode) => getScratchBlockLabel(opcode)).join(", ")}</p>
              <label className="flex items-center gap-2 text-xs">
                <input type="checkbox" checked={requireLoop} onChange={(event) => setRequireLoop(event.target.checked)} />
                Требовать цикл
              </label>
            </>
          ) : null}
        </div>
      ) : null}
      <input type="url" value={mediaUrl} onChange={(event) => setMediaUrl(event.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2" />
      <input
        type="file"
        accept="image/*"
        onChange={async (event) => {
          const file = event.target.files?.[0];
          if (!file || !token) {
            return;
          }
          setUploading(true);
          onError("");
          try {
            const url = await uploadStepImage(lessonId, token, file);
            setMediaUrl(url);
          } catch (error) {
            onError(error instanceof Error ? error.message : "Ошибка загрузки изображения");
          } finally {
            setUploading(false);
            event.currentTarget.value = "";
          }
        }}
        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
      />
      {uploading ? <p className="text-xs text-slate-500">Загрузка фото...</p> : null}
      <select value={mediaSize} onChange={(event) => setMediaSize(event.target.value as MediaSize)} className="w-full rounded-lg border border-slate-300 px-3 py-2">
        {MEDIA_SIZES.map((size) => (
          <option key={size.value} value={size.value}>
            Размер медиа: {size.label}
          </option>
        ))}
      </select>
      <input type="number" min={0} value={order} onChange={(event) => setOrder(Number(event.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2" required />
      <div className="flex gap-2">
        <button type="submit" disabled={saving} className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400">Сохранить шаг</button>
        <button type="button" onClick={onDelete} disabled={saving} className="rounded-lg bg-rose-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-rose-400">Удалить шаг</button>
      </div>
    </form>
  );
}

function QuizEditorForm({
  token,
  lessonId,
  quiz,
  onChanged,
  onError,
}: {
  token: string | null;
  lessonId: number;
  quiz: LessonQuizTeacher;
  onChanged: () => Promise<void>;
  onError: (message: string) => void;
}) {
  const [question, setQuestion] = useState(quiz.question);
  const [hint, setHint] = useState(quiz.hint ?? "");
  const [imageUrl, setImageUrl] = useState(quiz.image_url ?? "");
  const [order, setOrder] = useState(quiz.order);
  const [options, setOptions] = useState<QuizOptionPayload[]>(
    quiz.options.map((item) => ({ text: item.text, is_correct: item.is_correct, order: item.order }))
  );
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    setQuestion(quiz.question);
    setHint(quiz.hint ?? "");
    setImageUrl(quiz.image_url ?? "");
    setOrder(quiz.order);
    setOptions(quiz.options.map((item) => ({ text: item.text, is_correct: item.is_correct, order: item.order })));
  }, [quiz]);

  const updateOptionText = (index: number, text: string) => {
    setOptions((prev) => prev.map((item, idx) => (idx === index ? { ...item, text } : item)));
  };
  const toggleOptionCorrect = (index: number) => {
    setOptions((prev) => prev.map((item, idx) => (idx === index ? { ...item, is_correct: !item.is_correct } : item)));
  };
  const addOption = () => {
    setOptions((prev) => {
      if (prev.length >= MAX_QUIZ_OPTIONS) {
        return prev;
      }
      return [...prev, { text: "", is_correct: false, order: prev.length }];
    });
  };
  const removeOption = (index: number) => {
    setOptions((prev) => {
      if (prev.length <= 2) {
        return prev;
      }
      const next = prev.filter((_, idx) => idx !== index).map((item, idx) => ({ ...item, order: idx }));
      if (!next.some((item) => item.is_correct)) {
        next[0] = { ...next[0], is_correct: true };
      }
      return next;
    });
  };

  const onSave = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }
    if (!options.some((item) => item.is_correct)) {
      onError("Отметьте хотя бы один правильный вариант.");
      return;
    }
    setSaving(true);
    onError("");
    try {
      await apiFetch(`/lessons/${lessonId}/quizzes/${quiz.id}`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          question,
          hint: hint || null,
          image_url: imageUrl || null,
          order: Number(order),
          options: options.map((item, idx) => ({ ...item, order: idx })),
        } satisfies QuizPayload),
      });
      await onChanged();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка обновления квиза");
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
      await apiFetch(`/lessons/${lessonId}/quizzes/${quiz.id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      await onChanged();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Ошибка удаления квиза");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2 rounded-lg border border-slate-200 p-3" onSubmit={onSave}>
      <p className="text-sm font-medium">Редактирование квиза</p>
      <textarea value={question} onChange={(event) => setQuestion(event.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2" required />
      <input type="text" value={hint} onChange={(event) => setHint(event.target.value)} placeholder="Подсказка" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
      <input type="url" value={imageUrl} onChange={(event) => setImageUrl(event.target.value)} placeholder="URL изображения" className="w-full rounded-lg border border-slate-300 px-3 py-2" />
      <input
        type="file"
        accept="image/*"
        onChange={async (event) => {
          const file = event.target.files?.[0];
          if (!file || !token) {
            return;
          }
          setUploading(true);
          onError("");
          try {
            const url = await uploadStepImage(lessonId, token, file);
            setImageUrl(url);
          } catch (error) {
            onError(error instanceof Error ? error.message : "Ошибка загрузки изображения");
          } finally {
            setUploading(false);
            event.currentTarget.value = "";
          }
        }}
        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
      />
      {uploading ? <p className="text-xs text-slate-500">Загрузка фото...</p> : null}
      <input type="number" min={0} value={order} onChange={(event) => setOrder(Number(event.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2" required />

      <div className="space-y-2">
        {options.map((option, index) => (
          <div key={`quiz-edit-option-${quiz.id}-${index}`} className="flex items-center gap-2">
            <input type="checkbox" checked={option.is_correct} onChange={() => toggleOptionCorrect(index)} />
            <input type="text" value={option.text} onChange={(event) => updateOptionText(index, event.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2" required />
            <button type="button" onClick={() => removeOption(index)} disabled={options.length <= 2} className="rounded border border-slate-300 px-2 py-1 text-xs disabled:opacity-50">-</button>
          </div>
        ))}
      </div>
      <button type="button" onClick={addOption} disabled={options.length >= MAX_QUIZ_OPTIONS} className="rounded border border-slate-300 px-3 py-2 text-xs disabled:opacity-50">
        + Добавить вариант ({options.length}/{MAX_QUIZ_OPTIONS})
      </button>
      <div className="flex gap-2">
        <button type="submit" disabled={saving} className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400">Сохранить квиз</button>
        <button type="button" onClick={onDelete} disabled={saving} className="rounded-lg bg-rose-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-rose-400">Удалить квиз</button>
      </div>
    </form>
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

function StudentCourseStructure({
  course,
  expandedModules,
  expandedLessons,
  onToggleModule,
  onToggleLesson,
}: {
  course: CourseStructure;
  expandedModules: Record<number, boolean>;
  expandedLessons: Record<number, boolean>;
  onToggleModule: (moduleId: number) => void;
  onToggleLesson: (lessonId: number) => void;
}) {
  const isModuleCompleted = (module: CourseModule): boolean =>
    module.lessons.length > 0 && module.lessons.every((lesson) => lesson.is_completed);

  return (
    <div className="space-y-3">
      {course.modules.length === 0 ? (
        <p className="text-sm text-slate-700">Модулей пока нет.</p>
      ) : (
        <ul className="space-y-2">
          {course.modules.map((module) => (
            <li
              key={module.id}
              className={`rounded-lg border p-2 ${
                isModuleCompleted(module) ? "border-emerald-200 bg-emerald-50" : "border-slate-200 bg-white"
              }`}
            >
              <button
                type="button"
                onClick={() => onToggleModule(module.id)}
                className="flex w-full items-center justify-between rounded px-2 py-1 text-left text-sm font-medium"
              >
                <span className="flex items-center gap-2">
                  <span>{module.order}. {module.title}</span>
                  {isModuleCompleted(module) ? <span className="text-emerald-700">✓</span> : null}
                </span>
                <span>{(expandedModules[module.id] ?? true) ? "▲" : "▼"}</span>
              </button>
              {(expandedModules[module.id] ?? true) ? (
                module.lessons.length === 0 ? (
                  <p className="px-2 py-1 text-xs text-slate-600">Уроков пока нет.</p>
                ) : (
                  <ul className="space-y-1 px-2 pb-1 pt-2">
                    {module.lessons.map((lesson) => (
                      <li
                        key={lesson.id}
                        className={`rounded border p-2 ${
                          lesson.is_unlocked
                            ? lesson.is_completed
                              ? "border-emerald-200 bg-emerald-100"
                              : "border-slate-100 bg-white"
                            : "border-slate-200 bg-slate-100 text-slate-500"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => onToggleLesson(lesson.id)}
                          className="flex w-full items-center justify-between text-left text-sm font-medium"
                        >
                          <span className="flex items-center gap-2">
                            <span>{lesson.order}. {lesson.title}</span>
                            {lesson.is_completed ? <span className="text-emerald-700">✓</span> : null}
                          </span>
                          <span>{(expandedLessons[lesson.id] ?? true) ? "▲" : "▼"}</span>
                        </button>
                        {(expandedLessons[lesson.id] ?? true) ? (
                          <div className="mt-1 space-y-1 text-xs text-slate-700">
                            <LessonStepStars
                              completed={lesson.completed_steps_count}
                              total={lesson.total_steps}
                            />
                            {lesson.is_unlocked ? (
                              <Link to={`/lessons/${lesson.id}`} className="inline-block rounded border border-slate-300 px-2 py-1">
                                Открыть урок
                              </Link>
                            ) : (
                              <p className="text-slate-500">Урок пока закрыт</p>
                            )}
                          </div>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </div>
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
