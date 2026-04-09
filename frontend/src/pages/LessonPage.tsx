import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

import RichTextEditor from "../components/RichTextEditor";
import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import type { LessonLearnState, LessonMeta, LessonStep, MediaSize, StepBlockType } from "../types/course";

const STEP_TYPES: Array<{ value: StepBlockType; label: string }> = [
  { value: "text", label: "Текст" },
  { value: "image", label: "Изображение" },
  { value: "video", label: "Видео" },
];

const MEDIA_SIZES: Array<{ value: MediaSize; label: string }> = [
  { value: "small", label: "Маленький" },
  { value: "medium", label: "Средний" },
  { value: "large", label: "Большой" },
];

type StepPayload = {
  title: string | null;
  block_type: StepBlockType;
  content: string;
  media_url: string | null;
  media_size: MediaSize;
  order: number;
};

function mediaClassBySize(size: MediaSize): string {
  if (size === "small") {
    return "max-h-56 max-w-md";
  }
  if (size === "large") {
    return "max-h-[32rem] max-w-5xl";
  }
  return "max-h-80 max-w-3xl";
}

function getEmbedVideoUrl(url: string): string | null {
  try {
    const parsed = new URL(url);

    if (parsed.hostname.includes("youtu.be")) {
      const id = parsed.pathname.replace("/", "");
      return id ? `https://www.youtube.com/embed/${id}` : null;
    }

    if (parsed.hostname.includes("youtube.com")) {
      const id = parsed.searchParams.get("v");
      return id ? `https://www.youtube.com/embed/${id}` : null;
    }

    if (parsed.hostname.includes("vimeo.com")) {
      const id = parsed.pathname.split("/").filter(Boolean).pop();
      return id ? `https://player.vimeo.com/video/${id}` : null;
    }

    return null;
  } catch {
    return null;
  }
}

export default function LessonPage() {
  const { lessonId } = useParams();
  const { token, user } = useAuth();

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const [lessonMeta, setLessonMeta] = useState<LessonMeta | null>(null);
  const [steps, setSteps] = useState<LessonStep[]>([]);
  const [learnState, setLearnState] = useState<LessonLearnState | null>(null);

  const authHeader = useMemo(
    () => (token ? { Authorization: `Bearer ${token}` } : undefined),
    [token]
  );

  const parsedLessonId = Number(lessonId);
  const isTeacher = user?.role === "teacher";
  const isStudent = user?.role === "student";

  const loadMeta = async () => {
    if (!authHeader || !parsedLessonId) {
      return;
    }

    const meta = await apiFetch<LessonMeta>(`/lessons/${parsedLessonId}`, {
      headers: authHeader,
    });
    setLessonMeta(meta);
  };

  const loadTeacherSteps = async () => {
    if (!authHeader || !parsedLessonId) {
      return;
    }
    const data = await apiFetch<LessonStep[]>(`/lessons/${parsedLessonId}/steps`, {
      headers: authHeader,
    });
    setSteps(data);
  };

  const loadStudentState = async () => {
    if (!authHeader || !parsedLessonId) {
      return;
    }
    const data = await apiFetch<LessonLearnState>(`/lessons/${parsedLessonId}/learn`, {
      headers: authHeader,
    });
    setLearnState(data);
  };

  const reload = async () => {
    await loadMeta();
    if (isTeacher) {
      await loadTeacherSteps();
    }
    if (isStudent) {
      await loadStudentState();
    }
  };

  useEffect(() => {
    if (!authHeader || !parsedLessonId) {
      setLoading(false);
      return;
    }

    reload()
      .catch((error) => {
        setMessage(error instanceof Error ? error.message : "Не удалось загрузить урок");
      })
      .finally(() => setLoading(false));
  }, [authHeader, parsedLessonId, user?.role]);

  const onStartLesson = async () => {
    if (!authHeader || !parsedLessonId) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      await apiFetch(`/lessons/${parsedLessonId}/start`, {
        method: "POST",
        headers: authHeader,
      });
      await loadStudentState();
      setMessage("Урок начат.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка старта урока");
    } finally {
      setSaving(false);
    }
  };

  const onPreviousStep = async () => {
    if (!authHeader || !parsedLessonId) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      await apiFetch(`/lessons/${parsedLessonId}/previous`, {
        method: "POST",
        headers: authHeader,
      });
      await loadStudentState();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка перехода к предыдущему шагу");
    } finally {
      setSaving(false);
    }
  };

  const onNextStep = async () => {
    if (!authHeader || !parsedLessonId) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      await apiFetch(`/lessons/${parsedLessonId}/next`, {
        method: "POST",
        headers: authHeader,
      });
      await loadStudentState();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка перехода к следующему шагу");
    } finally {
      setSaving(false);
    }
  };

  const onGoToStep = async (stepIndex: number) => {
    if (!authHeader || !parsedLessonId) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      await apiFetch(`/lessons/${parsedLessonId}/go-to`, {
        method: "POST",
        headers: authHeader,
        body: JSON.stringify({ step_index: stepIndex }),
      });
      await loadStudentState();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка перехода к шагу");
    } finally {
      setSaving(false);
    }
  };

  if (!user) {
    return null;
  }

  const title = lessonMeta?.title ? `Урок: ${lessonMeta.title}` : `Урок #${Number.isNaN(parsedLessonId) ? "" : parsedLessonId}`;

  return (
    <RoleLayout title={title}>
      <div className="space-y-4">
        <Link to="/courses" className="inline-flex rounded-lg border border-slate-300 px-3 py-2 text-sm">
          Вернуться к курсам
        </Link>

        {loading ? <p className="text-sm">Загрузка урока...</p> : null}

        {!loading && isTeacher ? (
          <TeacherLessonSteps
            lessonId={parsedLessonId}
            token={token}
            steps={steps}
            setMessage={setMessage}
            onChanged={loadTeacherSteps}
          />
        ) : null}

        {!loading && isStudent ? (
          <StudentLessonFlow
            state={learnState}
            saving={saving}
            onStart={onStartLesson}
            onPrevious={onPreviousStep}
            onNext={onNextStep}
            onGoTo={onGoToStep}
          />
        ) : null}

        {message ? <p className="text-sm text-slate-700">{message}</p> : null}
      </div>
    </RoleLayout>
  );
}

function TeacherLessonSteps({
  lessonId,
  token,
  steps,
  setMessage,
  onChanged,
}: {
  lessonId: number;
  token: string | null;
  steps: LessonStep[];
  setMessage: (msg: string | null) => void;
  onChanged: () => Promise<void>;
}) {
  return (
    <div className="space-y-4">
      <h2 className="text-base font-semibold">Шаги урока</h2>

      <CreateStepForm
        lessonId={lessonId}
        token={token}
        onCreated={async () => {
          await onChanged();
          setMessage("Шаг добавлен.");
        }}
        setMessage={setMessage}
      />

      {steps.length === 0 ? (
        <p className="text-sm text-slate-700">Шагов пока нет.</p>
      ) : (
        <ul className="space-y-3">
          {steps.map((step) => (
            <li key={step.id} className="rounded-lg border border-slate-200 p-3">
              <EditStepForm
                lessonId={lessonId}
                token={token}
                step={step}
                onChanged={onChanged}
                setMessage={setMessage}
              />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function CreateStepForm({
  lessonId,
  token,
  onCreated,
  setMessage,
}: {
  lessonId: number;
  token: string | null;
  onCreated: () => Promise<void>;
  setMessage: (msg: string | null) => void;
}) {
  const [title, setTitle] = useState("");
  const [blockType, setBlockType] = useState<StepBlockType>("text");
  const [content, setContent] = useState("<p></p>");
  const [mediaUrl, setMediaUrl] = useState("");
  const [mediaSize, setMediaSize] = useState<MediaSize>("medium");
  const [order, setOrder] = useState(0);
  const [saving, setSaving] = useState(false);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }

    setSaving(true);
    setMessage(null);

    const payload: StepPayload = {
      title: title || null,
      block_type: blockType,
      content,
      media_url: mediaUrl || null,
      media_size: mediaSize,
      order,
    };

    try {
      await apiFetch(`/lessons/${lessonId}/steps`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify(payload),
      });
      setTitle("");
      setBlockType("text");
      setContent("<p></p>");
      setMediaUrl("");
      setMediaSize("medium");
      setOrder(0);
      await onCreated();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка создания шага");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2 rounded-lg border border-slate-200 p-3" onSubmit={onSubmit}>
      <p className="text-sm font-medium">Добавить шаг</p>
      <input
        type="text"
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        placeholder="Заголовок шага"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <select
        value={blockType}
        onChange={(event) => setBlockType(event.target.value as StepBlockType)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      >
        {STEP_TYPES.map((type) => (
          <option key={type.value} value={type.value}>
            {type.label}
          </option>
        ))}
      </select>

      <RichTextEditor value={content} onChange={setContent} placeholder="Содержимое шага" />

      <input
        type="url"
        value={mediaUrl}
        onChange={(event) => setMediaUrl(event.target.value)}
        placeholder="URL медиа (опционально)"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />

      <select
        value={mediaSize}
        onChange={(event) => setMediaSize(event.target.value as MediaSize)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      >
        {MEDIA_SIZES.map((size) => (
          <option key={size.value} value={size.value}>
            Размер медиа: {size.label}
          </option>
        ))}
      </select>

      <input
        type="number"
        min={0}
        value={order}
        onChange={(event) => setOrder(Number(event.target.value))}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <button
        type="submit"
        disabled={saving}
        className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
      >
        Добавить шаг
      </button>
    </form>
  );
}

function EditStepForm({
  lessonId,
  token,
  step,
  onChanged,
  setMessage,
}: {
  lessonId: number;
  token: string | null;
  step: LessonStep;
  onChanged: () => Promise<void>;
  setMessage: (msg: string | null) => void;
}) {
  const [title, setTitle] = useState(step.title ?? "");
  const [blockType, setBlockType] = useState<StepBlockType>(step.block_type);
  const [content, setContent] = useState(step.content);
  const [mediaUrl, setMediaUrl] = useState(step.media_url ?? "");
  const [mediaSize, setMediaSize] = useState<MediaSize>(step.media_size);
  const [order, setOrder] = useState(step.order);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setTitle(step.title ?? "");
    setBlockType(step.block_type);
    setContent(step.content);
    setMediaUrl(step.media_url ?? "");
    setMediaSize(step.media_size);
    setOrder(step.order);
  }, [step]);

  const onSave = async (event: FormEvent) => {
    event.preventDefault();
    if (!token) {
      return;
    }

    setSaving(true);
    setMessage(null);

    const payload: StepPayload = {
      title: title || null,
      block_type: blockType,
      content,
      media_url: mediaUrl || null,
      media_size: mediaSize,
      order,
    };

    try {
      await apiFetch(`/lessons/${lessonId}/steps/${step.id}`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify(payload),
      });
      await onChanged();
      setMessage("Шаг обновлён.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка обновления шага");
    } finally {
      setSaving(false);
    }
  };

  const onDelete = async () => {
    if (!token) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      await apiFetch(`/lessons/${lessonId}/steps/${step.id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      await onChanged();
      setMessage("Шаг удалён.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка удаления шага");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2" onSubmit={onSave}>
      <p className="text-sm font-medium">Редактирование шага</p>
      <input
        type="text"
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <select
        value={blockType}
        onChange={(event) => setBlockType(event.target.value as StepBlockType)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      >
        {STEP_TYPES.map((type) => (
          <option key={type.value} value={type.value}>
            {type.label}
          </option>
        ))}
      </select>

      <RichTextEditor value={content} onChange={setContent} placeholder="Содержимое шага" />

      <input
        type="url"
        value={mediaUrl}
        onChange={(event) => setMediaUrl(event.target.value)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />

      <select
        value={mediaSize}
        onChange={(event) => setMediaSize(event.target.value as MediaSize)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      >
        {MEDIA_SIZES.map((size) => (
          <option key={size.value} value={size.value}>
            Размер медиа: {size.label}
          </option>
        ))}
      </select>

      <input
        type="number"
        min={0}
        value={order}
        onChange={(event) => setOrder(Number(event.target.value))}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
        >
          Сохранить шаг
        </button>
        <button
          type="button"
          onClick={onDelete}
          disabled={saving}
          className="rounded-lg bg-rose-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-rose-400"
        >
          Удалить шаг
        </button>
      </div>
    </form>
  );
}

function StarProgressBar({
  total,
  completed,
  current,
  disabled,
  onSelect,
}: {
  total: number;
  completed: number;
  current: number;
  disabled: boolean;
  onSelect: (index: number) => void;
}) {
  if (total <= 0) {
    return null;
  }

  return (
    <div className="flex flex-wrap gap-2">
      {Array.from({ length: total }).map((_, index) => {
        const done = index < completed;
        const active = index === current;
        return (
          <button
            key={`star-${index}`}
            type="button"
            onClick={() => onSelect(index)}
            disabled={disabled}
            className={`text-2xl leading-none ${done ? "text-yellow-400" : "text-slate-300"} ${active ? "scale-110" : ""}`}
            aria-label={`Шаг ${index + 1}`}
          >
            ★
          </button>
        );
      })}
    </div>
  );
}

function StudentLessonFlow({
  state,
  saving,
  onStart,
  onPrevious,
  onNext,
  onGoTo,
}: {
  state: LessonLearnState | null;
  saving: boolean;
  onStart: () => Promise<void>;
  onPrevious: () => Promise<void>;
  onNext: () => Promise<void>;
  onGoTo: (index: number) => Promise<void>;
}) {
  if (!state) {
    return <p className="text-sm text-slate-700">Данные урока недоступны.</p>;
  }

  const current = state.current_step;
  const currentStepNumber = state.total_steps === 0 ? 0 : state.current_step_index + 1;

  return (
    <div className="space-y-4">
      <h2 className="text-base font-semibold">{state.lesson_title}</h2>
      <p className="text-sm text-slate-600">Шаг {currentStepNumber} из {state.total_steps}</p>

      <StarProgressBar
        total={state.total_steps}
        completed={state.completed_steps_count}
        current={state.current_step_index}
        disabled={saving || state.status === "not_started"}
        onSelect={(index) => void onGoTo(index)}
      />

      {state.status === "not_started" ? (
        <button
          type="button"
          onClick={onStart}
          disabled={saving}
          className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
        >
          Начать урок
        </button>
      ) : null}

      {current ? (
        <article className="space-y-3 rounded-lg border border-slate-200 p-4">
          {current.title ? <h3 className="text-base font-semibold">{current.title}</h3> : null}

          {current.block_type === "text" ? (
            <div className="prose prose-slate max-w-none text-sm" dangerouslySetInnerHTML={{ __html: current.content }} />
          ) : (
            <div className="text-sm text-slate-800 whitespace-pre-wrap">{current.content}</div>
          )}

          {current.block_type === "image" && current.media_url ? (
            <img
              src={current.media_url}
              alt={current.title ?? "Изображение шага"}
              className={`w-full object-contain rounded-lg ${mediaClassBySize(current.media_size)}`}
            />
          ) : null}

          {current.block_type === "video" && current.media_url ? (
            (() => {
              const embed = getEmbedVideoUrl(current.media_url);
              if (embed) {
                return (
                  <iframe
                    src={embed}
                    title={current.title ?? "Видео шага"}
                    className={`w-full aspect-video rounded-lg ${mediaClassBySize(current.media_size)}`}
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                    allowFullScreen
                  />
                );
              }
              return (
                <video
                  src={current.media_url}
                  controls
                  preload="metadata"
                  className={`w-full rounded-lg ${mediaClassBySize(current.media_size)}`}
                />
              );
            })()
          ) : null}
        </article>
      ) : null}

      {state.status !== "not_started" ? (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={onPrevious}
            disabled={saving || state.current_step_index === 0}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold disabled:opacity-50"
          >
            Предыдущий шаг
          </button>
          <button
            type="button"
            onClick={onNext}
            disabled={saving || state.total_steps === 0}
            className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
          >
            Следующий шаг
          </button>
        </div>
      ) : null}

      {state.status === "completed" ? (
        <p className="rounded-lg bg-emerald-100 px-3 py-2 text-sm text-emerald-800">
          Урок завершён. Просмотр и навигация по шагам доступны.
        </p>
      ) : null}
    </div>
  );
}
