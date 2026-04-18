import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

import RichTextEditor from "../components/RichTextEditor";
import RoleLayout from "../components/RoleLayout";
import ScratchStepEditor from "../components/ScratchStepEditor";
import { useAuth } from "../context/AuthContext";
import { apiFetch, resolveApiAssetUrl } from "../lib/api";
import {
  SCRATCH_BLOCK_GROUPS,
  getScratchBlockLabel,
  isScratchEventOpcode,
} from "../lib/scratchBlocks";
import type {
  LessonLearnState,
  LessonMeta,
  LessonQuizStudent,
  LessonQuizSubmitResult,
  LessonQuizTeacher,
  LessonStep,
  MediaSize,
  ScratchTaskType,
  StepBlockType,
} from "../types/course";

const STEP_TYPES: Array<{ value: StepBlockType; label: string }> = [
  { value: "text", label: "Текст" },
  { value: "image", label: "Изображение" },
  { value: "video", label: "Видео" },
  { value: "scratch", label: "Scratch-задание" },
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

type UploadedMediaResponse = {
  url: string;
};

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
      <summary className="cursor-pointer px-3 py-2 text-sm font-medium">
        Выбрать блоки ({selectedOpcodes.length})
      </summary>
      <div className="max-h-72 space-y-3 overflow-y-auto border-t border-slate-200 px-3 py-3">
        {groups.map(([group, blocks]) => (
          <div key={group} className="space-y-1">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{group}</p>
            {blocks.map((block) => (
              <label key={block.opcode} className="flex items-center gap-2 text-sm text-slate-800">
                <input
                  type="checkbox"
                  checked={selectedOpcodes.includes(block.opcode)}
                  onChange={() => onToggle(block.opcode)}
                />
                <span>{block.label}</span>
              </label>
            ))}
          </div>
        ))}
      </div>
    </details>
  );
}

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

function isMeaningfulRichText(content: string | null | undefined): boolean {
  if (!content) {
    return false;
  }
  const normalized = content
    .replace(/<br\s*\/?>/gi, "")
    .replace(/&nbsp;/gi, " ")
    .replace(/<[^>]*>/g, "")
    .trim();
  return normalized.length > 0;
}

async function uploadStepImage(
  lessonId: number,
  token: string,
  file: File,
): Promise<string> {
  const form = new FormData();
  form.append("file", file);
  const response = await apiFetch<UploadedMediaResponse>(`/lessons/${lessonId}/steps/media`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  return response.url;
}

export default function LessonPage() {
  const { lessonId } = useParams();
  const { token, user } = useAuth();

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const [lessonMeta, setLessonMeta] = useState<LessonMeta | null>(null);
  const [steps, setSteps] = useState<LessonStep[]>([]);
  const [teacherQuizzes, setTeacherQuizzes] = useState<LessonQuizTeacher[]>([]);
  const [studentQuizzes, setStudentQuizzes] = useState<LessonQuizStudent[]>([]);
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

  const loadTeacherQuizzes = async () => {
    if (!authHeader || !parsedLessonId) {
      return;
    }
    const data = await apiFetch<LessonQuizTeacher[]>(`/lessons/${parsedLessonId}/quizzes/manage`, {
      headers: authHeader,
    });
    setTeacherQuizzes(data);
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

  const loadStudentQuizzes = async () => {
    if (!authHeader || !parsedLessonId) {
      return;
    }
    const data = await apiFetch<LessonQuizStudent[]>(`/lessons/${parsedLessonId}/quizzes`, {
      headers: authHeader,
    });
    setStudentQuizzes(data);
  };

  const reload = async () => {
    await loadMeta();
    if (isTeacher) {
      await loadTeacherSteps();
      await loadTeacherQuizzes();
    }
    if (isStudent) {
      await loadStudentState();
      await loadStudentQuizzes();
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

  const onSubmitQuiz = async (quizId: number, selectedOptionIds: number[]) => {
    if (!authHeader || !parsedLessonId) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      const result = await apiFetch<LessonQuizSubmitResult>(`/lessons/${parsedLessonId}/quizzes/${quizId}/submit`, {
        method: "POST",
        headers: authHeader,
        body: JSON.stringify({ selected_option_ids: selectedOptionIds }),
      });
      await loadStudentState();
      await loadStudentQuizzes();
      setMessage(result.hint ? `${result.message} Подсказка: ${result.hint}` : result.message);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка отправки ответа");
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
        <div className="flex flex-wrap gap-2">
          <Link
            to={isStudent ? "/dashboard/student" : "/courses"}
            className="inline-flex rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {isStudent ? "В мой курс" : "Вернуться к курсам"}
          </Link>
        </div>

        {loading ? <p className="text-sm">Загрузка урока...</p> : null}

        {!loading && isTeacher ? (
          <TeacherLessonSteps
            lessonId={parsedLessonId}
            token={token}
            steps={steps}
            quizzes={teacherQuizzes}
            setMessage={setMessage}
            onChanged={async () => {
              await loadTeacherSteps();
              await loadTeacherQuizzes();
            }}
          />
        ) : null}

        {!loading && isStudent ? (
          <StudentLessonFlow
            token={token}
            state={learnState}
            saving={saving}
            onStart={onStartLesson}
            onPrevious={onPreviousStep}
            onNext={onNextStep}
            onGoTo={onGoToStep}
            quizzes={studentQuizzes}
            onSubmitQuiz={onSubmitQuiz}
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
  quizzes,
  setMessage,
  onChanged,
}: {
  lessonId: number;
  token: string | null;
  steps: LessonStep[];
  quizzes: LessonQuizTeacher[];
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
              <details>
                <summary className="cursor-pointer text-sm font-medium">
                  {step.order}. {step.title ?? "Шаг"} ▾
                </summary>
                <div className="mt-2">
                  <EditStepForm
                    lessonId={lessonId}
                    token={token}
                    step={step}
                    onChanged={onChanged}
                    setMessage={setMessage}
                  />
                </div>
              </details>
            </li>
          ))}
        </ul>
      )}

      <h2 className="text-base font-semibold">Квизы урока</h2>
      <CreateQuizForm
        lessonId={lessonId}
        token={token}
        onCreated={async () => {
          await onChanged();
          setMessage("Квиз добавлен.");
        }}
        setMessage={setMessage}
      />

      {quizzes.length === 0 ? (
        <p className="text-sm text-slate-700">Квизов пока нет.</p>
      ) : (
        <ul className="space-y-3">
          {quizzes.map((quiz) => (
            <li key={quiz.id} className="rounded-lg border border-slate-200 p-3">
              <details>
                <summary className="cursor-pointer text-sm font-medium">
                  {quiz.order}. Квиз ▾
                </summary>
                <div className="mt-2">
                  <EditQuizForm
                    lessonId={lessonId}
                    token={token}
                    quiz={quiz}
                    onChanged={onChanged}
                    setMessage={setMessage}
                  />
                </div>
              </details>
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
  const [scratchTaskType, setScratchTaskType] = useState<ScratchTaskType>("scratch_creative");
  const [selectedScratchOpcodes, setSelectedScratchOpcodes] = useState<string[]>(["event_whenflagclicked"]);
  const [requireLoop, setRequireLoop] = useState(false);
  const [content, setContent] = useState("<p></p>");
  const [mediaUrl, setMediaUrl] = useState("");
  const [mediaSize, setMediaSize] = useState<MediaSize>("medium");
  const [order, setOrder] = useState(0);
  const [uploadingStepMedia, setUploadingStepMedia] = useState(false);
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
      scratch_task_type: blockType === "scratch" ? scratchTaskType : null,
      scratch_rules:
        blockType === "scratch" && scratchTaskType === "scratch_structural"
          ? {
              ...splitScratchSelection(selectedScratchOpcodes),
              require_loop: requireLoop,
            }
          : null,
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
      setScratchTaskType("scratch_creative");
      setSelectedScratchOpcodes(["event_whenflagclicked"]);
      setRequireLoop(false);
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

      {blockType === "scratch" ? (
        <div className="space-y-2 rounded-lg border border-slate-200 p-3">
          <p className="text-sm font-medium">Параметры Scratch-задания</p>
          <select
            value={scratchTaskType}
            onChange={(event) => setScratchTaskType(event.target.value as ScratchTaskType)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
          >
            {SCRATCH_TASK_TYPES.map((type) => (
              <option key={type.value} value={type.value}>
                {type.label}
              </option>
            ))}
          </select>
          {scratchTaskType === "scratch_structural" ? (
            <>
              <ScratchBlocksSelect
                selectedOpcodes={selectedScratchOpcodes}
                onToggle={(opcode) =>
                  setSelectedScratchOpcodes((prev) =>
                    prev.includes(opcode) ? prev.filter((item) => item !== opcode) : [...prev, opcode]
                  )
                }
              />
              <div className="rounded-lg bg-slate-100 px-3 py-2 text-xs text-slate-700">
                Выбрано:{" "}
                {selectedScratchOpcodes.length > 0
                  ? selectedScratchOpcodes.map((opcode) => getScratchBlockLabel(opcode)).join(", ")
                  : "ничего"}
              </div>
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={requireLoop}
                  onChange={(event) => setRequireLoop(event.target.checked)}
                />
                Требовать наличие цикла
              </label>
            </>
          ) : null}
        </div>
      ) : null}

      <input
        type="url"
        value={mediaUrl}
        onChange={(event) => setMediaUrl(event.target.value)}
        placeholder="URL медиа (опционально)"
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
          setUploadingStepMedia(true);
          setMessage(null);
          try {
            const url = await uploadStepImage(lessonId, token, file);
            setMediaUrl(url);
          } catch (error) {
            setMessage(error instanceof Error ? error.message : "Ошибка загрузки изображения");
          } finally {
            setUploadingStepMedia(false);
            event.currentTarget.value = "";
          }
        }}
        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
      />
      {uploadingStepMedia ? <p className="text-xs text-slate-500">Загрузка фото...</p> : null}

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
  const [scratchTaskType, setScratchTaskType] = useState<ScratchTaskType>(step.scratch_task_type ?? "scratch_creative");
  const [selectedScratchOpcodes, setSelectedScratchOpcodes] = useState<string[]>(mergeScratchSelection(step));
  const [requireLoop, setRequireLoop] = useState(step.scratch_rules?.require_loop ?? false);
  const [content, setContent] = useState(step.content);
  const [mediaUrl, setMediaUrl] = useState(step.media_url ?? "");
  const [mediaSize, setMediaSize] = useState<MediaSize>(step.media_size);
  const [order, setOrder] = useState(step.order);
  const [uploadingStepMedia, setUploadingStepMedia] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setTitle(step.title ?? "");
    setBlockType(step.block_type);
    setScratchTaskType(step.scratch_task_type ?? "scratch_creative");
    setSelectedScratchOpcodes(mergeScratchSelection(step));
    setRequireLoop(step.scratch_rules?.require_loop ?? false);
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
      scratch_task_type: blockType === "scratch" ? scratchTaskType : null,
      scratch_rules:
        blockType === "scratch" && scratchTaskType === "scratch_structural"
          ? {
              ...splitScratchSelection(selectedScratchOpcodes),
              require_loop: requireLoop,
            }
          : null,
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

      {blockType === "scratch" ? (
        <div className="space-y-2 rounded-lg border border-slate-200 p-3">
          <p className="text-sm font-medium">Параметры Scratch-задания</p>
          <select
            value={scratchTaskType}
            onChange={(event) => setScratchTaskType(event.target.value as ScratchTaskType)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
          >
            {SCRATCH_TASK_TYPES.map((type) => (
              <option key={type.value} value={type.value}>
                {type.label}
              </option>
            ))}
          </select>
          {scratchTaskType === "scratch_structural" ? (
            <>
              <ScratchBlocksSelect
                selectedOpcodes={selectedScratchOpcodes}
                onToggle={(opcode) =>
                  setSelectedScratchOpcodes((prev) =>
                    prev.includes(opcode) ? prev.filter((item) => item !== opcode) : [...prev, opcode]
                  )
                }
              />
              <div className="rounded-lg bg-slate-100 px-3 py-2 text-xs text-slate-700">
                Выбрано:{" "}
                {selectedScratchOpcodes.length > 0
                  ? selectedScratchOpcodes.map((opcode) => getScratchBlockLabel(opcode)).join(", ")
                  : "ничего"}
              </div>
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={requireLoop}
                  onChange={(event) => setRequireLoop(event.target.checked)}
                />
                Требовать наличие цикла
              </label>
            </>
          ) : null}
        </div>
      ) : null}

      <input
        type="url"
        value={mediaUrl}
        onChange={(event) => setMediaUrl(event.target.value)}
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
          setUploadingStepMedia(true);
          setMessage(null);
          try {
            const url = await uploadStepImage(lessonId, token, file);
            setMediaUrl(url);
          } catch (error) {
            setMessage(error instanceof Error ? error.message : "Ошибка загрузки изображения");
          } finally {
            setUploadingStepMedia(false);
            event.currentTarget.value = "";
          }
        }}
        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
      />
      {uploadingStepMedia ? <p className="text-xs text-slate-500">Загрузка фото...</p> : null}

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

function buildDefaultOptions(): QuizOptionPayload[] {
  return [
    { text: "", is_correct: true, order: 0 },
    { text: "", is_correct: false, order: 1 },
  ];
}

function CreateQuizForm({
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
  const [question, setQuestion] = useState("");
  const [hint, setHint] = useState("");
  const [imageUrl, setImageUrl] = useState("");
  const [order, setOrder] = useState(0);
  const [options, setOptions] = useState<QuizOptionPayload[]>(buildDefaultOptions());
  const [saving, setSaving] = useState(false);

  const updateOptionText = (index: number, text: string) => {
    setOptions((prev) => prev.map((option, idx) => (idx === index ? { ...option, text } : option)));
  };

  const toggleCorrectOption = (index: number) => {
    setOptions((prev) => prev.map((option, idx) => (idx === index ? { ...option, is_correct: !option.is_correct } : option)));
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
      const next = prev.filter((_, idx) => idx !== index).map((option, idx) => ({ ...option, order: idx }));
      if (!next.some((option) => option.is_correct)) {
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

    const payload: QuizPayload = {
      question,
      hint: hint || null,
      image_url: imageUrl || null,
      order,
      options: options.map((option, idx) => ({ ...option, order: idx })),
    };
    if (!payload.options.some((option) => option.is_correct)) {
      setMessage("Отметьте хотя бы один правильный вариант.");
      return;
    }

    setSaving(true);
    setMessage(null);
    try {
      await apiFetch(`/lessons/${lessonId}/quizzes`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify(payload),
      });
      setQuestion("");
      setHint("");
      setImageUrl("");
      setOrder(0);
      setOptions(buildDefaultOptions());
      await onCreated();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка создания квиза");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2 rounded-lg border border-slate-200 p-3" onSubmit={onSubmit}>
      <p className="text-sm font-medium">Добавить квиз</p>
      <textarea
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        placeholder="Вопрос квиза"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <input
        type="text"
        value={hint}
        onChange={(event) => setHint(event.target.value)}
        placeholder="Подсказка (опционально)"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <input
        type="url"
        value={imageUrl}
        onChange={(event) => setImageUrl(event.target.value)}
        placeholder="URL изображения для квиза (опционально)"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <input
        type="number"
        min={0}
        value={order}
        onChange={(event) => setOrder(Number(event.target.value))}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />

      <div className="space-y-2">
        {options.map((option, index) => (
          <div key={`create-quiz-option-${index}`} className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={option.is_correct}
              onChange={() => toggleCorrectOption(index)}
              aria-label={`Правильный вариант ${index + 1}`}
            />
            <input
              type="text"
              value={option.text}
              onChange={(event) => updateOptionText(index, event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2"
              placeholder={`Вариант ${index + 1}`}
              required
            />
            <button
              type="button"
              onClick={() => removeOption(index)}
              disabled={options.length <= 2}
              className="rounded-lg border border-slate-300 px-2 py-1 text-xs disabled:opacity-50"
            >
              –
            </button>
          </div>
        ))}
      </div>
      <button
        type="button"
        onClick={addOption}
        disabled={options.length >= MAX_QUIZ_OPTIONS}
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:opacity-50"
      >
        + Добавить вариант ответа ({options.length}/{MAX_QUIZ_OPTIONS})
      </button>

      <button
        type="submit"
        disabled={saving}
        className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
      >
        Добавить квиз
      </button>
    </form>
  );
}

function EditQuizForm({
  lessonId,
  token,
  quiz,
  onChanged,
  setMessage,
}: {
  lessonId: number;
  token: string | null;
  quiz: LessonQuizTeacher;
  onChanged: () => Promise<void>;
  setMessage: (msg: string | null) => void;
}) {
  const [question, setQuestion] = useState(quiz.question);
  const [hint, setHint] = useState(quiz.hint ?? "");
  const [imageUrl, setImageUrl] = useState(quiz.image_url ?? "");
  const [order, setOrder] = useState(quiz.order);
  const [options, setOptions] = useState<QuizOptionPayload[]>(
    quiz.options.map((option) => ({
      text: option.text,
      is_correct: option.is_correct,
      order: option.order,
    }))
  );
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setQuestion(quiz.question);
    setHint(quiz.hint ?? "");
    setImageUrl(quiz.image_url ?? "");
    setOrder(quiz.order);
    setOptions(
      quiz.options.map((option) => ({
        text: option.text,
        is_correct: option.is_correct,
        order: option.order,
      }))
    );
  }, [quiz]);

  const updateOptionText = (index: number, text: string) => {
    setOptions((prev) => prev.map((option, idx) => (idx === index ? { ...option, text } : option)));
  };

  const toggleCorrectOption = (index: number) => {
    setOptions((prev) => prev.map((option, idx) => (idx === index ? { ...option, is_correct: !option.is_correct } : option)));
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
      const next = prev.filter((_, idx) => idx !== index).map((option, idx) => ({ ...option, order: idx }));
      if (!next.some((option) => option.is_correct)) {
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

    setSaving(true);
    setMessage(null);
    if (!options.some((option) => option.is_correct)) {
      setSaving(false);
      setMessage("Отметьте хотя бы один правильный вариант.");
      return;
    }
    try {
      await apiFetch(`/lessons/${lessonId}/quizzes/${quiz.id}`, {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          question,
          hint: hint || null,
          image_url: imageUrl || null,
          order,
          options: options.map((option, idx) => ({ ...option, order: idx })),
        } satisfies QuizPayload),
      });
      await onChanged();
      setMessage("Квиз обновлён.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка обновления квиза");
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
      await apiFetch(`/lessons/${lessonId}/quizzes/${quiz.id}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      await onChanged();
      setMessage("Квиз удалён.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка удаления квиза");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="space-y-2" onSubmit={onSave}>
      <p className="text-sm font-medium">Редактирование квиза</p>
      <textarea
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
        required
      />
      <input
        type="text"
        value={hint}
        onChange={(event) => setHint(event.target.value)}
        placeholder="Подсказка"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <input
        type="url"
        value={imageUrl}
        onChange={(event) => setImageUrl(event.target.value)}
        placeholder="URL изображения для квиза"
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <input
        type="number"
        min={0}
        value={order}
        onChange={(event) => setOrder(Number(event.target.value))}
        className="w-full rounded-lg border border-slate-300 px-3 py-2"
      />
      <div className="space-y-2">
        {options.map((option, index) => (
          <div key={`edit-quiz-option-${quiz.id}-${index}`} className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={option.is_correct}
              onChange={() => toggleCorrectOption(index)}
              aria-label={`Правильный вариант ${index + 1}`}
            />
            <input
              type="text"
              value={option.text}
              onChange={(event) => updateOptionText(index, event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2"
              required
            />
            <button
              type="button"
              onClick={() => removeOption(index)}
              disabled={options.length <= 2}
              className="rounded-lg border border-slate-300 px-2 py-1 text-xs disabled:opacity-50"
            >
              –
            </button>
          </div>
        ))}
      </div>
      <button
        type="button"
        onClick={addOption}
        disabled={options.length >= MAX_QUIZ_OPTIONS}
        className="rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:opacity-50"
      >
        + Добавить вариант ответа ({options.length}/{MAX_QUIZ_OPTIONS})
      </button>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
        >
          Сохранить квиз
        </button>
        <button
          type="button"
          onClick={onDelete}
          disabled={saving}
          className="rounded-lg bg-rose-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-rose-400"
        >
          Удалить квиз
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
  token,
  state,
  saving,
  onStart,
  onPrevious,
  onNext,
  onGoTo,
  quizzes,
  onSubmitQuiz,
}: {
  token: string | null;
  state: LessonLearnState | null;
  saving: boolean;
  onStart: () => Promise<void>;
  onPrevious: () => Promise<void>;
  onNext: () => Promise<void>;
  onGoTo: (index: number) => Promise<void>;
  quizzes: LessonQuizStudent[];
  onSubmitQuiz: (quizId: number, selectedOptionIds: number[]) => Promise<void>;
}) {
  if (!state) {
    return <p className="text-sm text-slate-700">Данные урока недоступны.</p>;
  }

  const current = state.current_step;
  const isScratchStep = current?.block_type === "scratch";
  const currentQuiz = state.current_item_type === "quiz"
    ? quizzes.find((quiz) => quiz.id === state.current_item_id) ?? state.current_quiz
    : null;
  const currentStepNumber = state.total_items === 0 ? 0 : state.current_step_index + 1;
  const quizGateBlocked = state.current_item_type === "quiz" && !!currentQuiz && !currentQuiz.passed;
  const hasTextContent = isMeaningfulRichText(current?.content);
  const mediaUrl = current?.media_url ? resolveApiAssetUrl(current.media_url) : null;
  const showImage = !!current && !!mediaUrl && (current.block_type === "image" || current.block_type === "text");
  const showVideo = !!current && current.block_type === "video" && !!mediaUrl;

  return (
    <div className="space-y-4">
      <h2 className="text-base font-semibold">{state.lesson_title}</h2>
      <p className="text-sm text-slate-600">Шаг {currentStepNumber} из {state.total_items}</p>
      <p className="text-sm text-slate-600">
        Прогресс урока: {state.progress_percent}% · Прогресс заданий: {state.task_progress_percent}%
      </p>

      <StarProgressBar
        total={state.total_items}
        completed={state.completed_items_count}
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

      {current && !isScratchStep ? (
        <article className="space-y-3 rounded-lg border border-slate-200 p-4">
          {current.title ? <h3 className="text-base font-semibold">{current.title}</h3> : null}

          {current.block_type === "text" && hasTextContent ? (
            <div className="prose prose-slate max-w-none text-sm" dangerouslySetInnerHTML={{ __html: current.content }} />
          ) : null}

          {current.block_type !== "text" && current.block_type !== "image" && current.block_type !== "video" ? (
            <div className="text-sm text-slate-800 whitespace-pre-wrap">{current.content}</div>
          ) : null}

          {showImage ? (
            <img
              src={mediaUrl as string}
              alt={current.title ?? "Изображение шага"}
              className={`w-full object-contain rounded-lg ${mediaClassBySize(current.media_size)}`}
            />
          ) : null}

          {showVideo ? (
            (() => {
              const embed = getEmbedVideoUrl(mediaUrl as string);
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
                  src={mediaUrl as string}
                  controls
                  preload="metadata"
                  className={`w-full rounded-lg ${mediaClassBySize(current.media_size)}`}
                />
              );
            })()
          ) : null}
        </article>
      ) : null}

      {current && isScratchStep ? (
        <article className="space-y-3 rounded-lg border border-slate-200 p-4">
          {current.title ? <h3 className="text-base font-semibold">{current.title}</h3> : null}
          <div className="prose prose-slate max-w-none text-sm" dangerouslySetInnerHTML={{ __html: current.content }} />
          <ScratchStepEditor
            lessonId={state.lesson_id}
            stepId={current.id}
            token={token}
            taskType={current.scratch_task_type}
            scratchRules={current.scratch_rules}
          />
        </article>
      ) : null}

      {state.current_item_type === "quiz" && currentQuiz ? (
        <StudentQuizCard
          quiz={currentQuiz}
          saving={saving}
          onSubmit={(optionIds) => void onSubmitQuiz(currentQuiz.id, optionIds)}
        />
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
            disabled={saving || state.total_items === 0 || quizGateBlocked}
            className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
          >
            Следующий шаг
          </button>
        </div>
      ) : null}

      {quizGateBlocked ? <p className="text-sm text-amber-700">Сначала ответьте правильно на квиз, чтобы перейти дальше.</p> : null}

      {state.status === "completed" ? (
        <p className="rounded-lg bg-emerald-100 px-3 py-2 text-sm text-emerald-800">
          Урок завершён. Просмотр и навигация по шагам доступны.
        </p>
      ) : null}

      {state.total_quizzes > 0 && state.completed_quizzes_count < state.total_quizzes ? (
        <p className="text-sm text-amber-700">
          Для завершения урока нужно пройти все квизы: {state.completed_quizzes_count} из {state.total_quizzes}.
        </p>
      ) : null}
    </div>
  );
}

function StudentQuizCard({
  quiz,
  saving,
  onSubmit,
}: {
  quiz: LessonQuizStudent;
  saving: boolean;
  onSubmit: (optionIds: number[]) => void;
}) {
  const [selectedOptionIds, setSelectedOptionIds] = useState<number[]>([]);
  const [isHintOpen, setIsHintOpen] = useState(false);
  const correctIds = quiz.correct_option_ids ?? (quiz.correct_option_id ? [quiz.correct_option_id] : []);

  useEffect(() => {
    const remembered = (quiz.last_selected_option_ids ?? []).length > 0
      ? (quiz.last_selected_option_ids ?? [])
      : (quiz.last_selected_option_id ? [quiz.last_selected_option_id] : []);
    setSelectedOptionIds(remembered);
  }, [quiz.id, quiz.attempts_count, quiz.last_result, quiz.last_selected_option_id, quiz.last_selected_option_ids]);

  useEffect(() => {
    if (!quiz.hint || quiz.last_result !== "incorrect" || quiz.passed) {
      setIsHintOpen(false);
    }
  }, [quiz.hint, quiz.last_result, quiz.passed]);

  return (
    <article className="space-y-2 rounded-lg border border-slate-200 p-3">
      <p className="text-sm font-medium">{quiz.question}</p>
      {quiz.image_url ? (
        <img
          src={quiz.image_url}
          alt="Иллюстрация к квизу"
          className="max-h-56 w-full max-w-md rounded-lg object-contain"
        />
      ) : null}
      {!quiz.passed && quiz.last_result === "incorrect" && quiz.hint ? (
        <div className="relative inline-block">
          <button
            type="button"
            onClick={() => setIsHintOpen((prev) => !prev)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-amber-100 text-amber-700 hover:bg-amber-200"
            aria-label="Показать подсказку"
          >
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor" aria-hidden="true">
              <path d="M9 21h6v-1H9v1Zm3-19a7 7 0 0 0-4.5 12.4c.56.48 1.02 1.1 1.25 1.8L9 17h6l.25-.8c.23-.7.7-1.32 1.25-1.8A7 7 0 0 0 12 2Z" />
            </svg>
          </button>
          {isHintOpen ? (
            <div className="absolute left-11 top-1/2 z-10 w-56 -translate-y-1/2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900 shadow-md">
              {quiz.hint}
            </div>
          ) : null}
        </div>
      ) : null}
      <div className="space-y-2">
        {quiz.options.map((option) => (
          <label
            key={option.id}
            className={`flex items-center gap-2 rounded-lg px-2 py-1 text-sm ${
              quiz.passed && correctIds.includes(option.id)
                ? "bg-emerald-100 text-emerald-900"
                : selectedOptionIds.includes(option.id)
                  ? "bg-slate-100"
                  : ""
            }`}
          >
            <input
              type="checkbox"
              name={`quiz-${quiz.id}-option-${option.id}`}
              checked={selectedOptionIds.includes(option.id)}
              disabled={quiz.passed}
              onChange={() =>
                setSelectedOptionIds((prev) =>
                  prev.includes(option.id) ? prev.filter((item) => item !== option.id) : [...prev, option.id]
                )
              }
            />
            <span>{option.text}</span>
          </label>
        ))}
      </div>
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={saving || selectedOptionIds.length === 0 || quiz.passed}
          onClick={() => {
            if (selectedOptionIds.length > 0) {
              onSubmit(selectedOptionIds);
            }
          }}
          className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
        >
          Проверить ответ
        </button>
        <span className="text-xs text-slate-600">Попыток: {quiz.attempts_count}</span>
      </div>
      {!quiz.passed && quiz.last_result === "incorrect" ? (
        <p className="text-sm text-rose-700">Последняя попытка: неверно.</p>
      ) : null}
    </article>
  );
}
