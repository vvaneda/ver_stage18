import { type ComponentType, useCallback, useEffect, useRef, useState } from "react";

import { apiFetch } from "../lib/api";
import { getScratchBlockLabel } from "../lib/scratchBlocks";
import type { ScratchTaskType, ScratchValidationRules } from "../types/course";
import type { ScratchProjectResponse, ScratchSubmissionResponse } from "../types/scratch";

type ScratchVm = {
  loadProject: (project: string | ArrayBuffer | Uint8Array) => Promise<void>;
  toJSON: () => string;
};

type ScratchEditorComponent = ComponentType<{
  canEditTitle?: boolean;
  canSave?: boolean;
  onClickLogo?: () => void;
  backpackVisible?: boolean;
  showComingSoon?: boolean;
  basePath?: string;
  assetHost?: string;
  projectHost?: string;
  onVmInit?: (vm: ScratchVm) => void;
}>;

const SCRATCH_BASE_PATH = "https://unpkg.com/@scratch/scratch-gui@13.6.4/dist/";
const SCRATCH_ASSET_HOST = "https://assets.scratch.mit.edu";
const SCRATCH_PROJECT_HOST = "https://projects.scratch.mit.edu";

const STATUS_TEXT: Record<string, string> = {
  draft: "в процессе",
  submitted: "проверяется",
  checked: "проверено",
};

const RESULT_TEXT: Record<string, string> = {
  pass: "выполнено",
  fail: "попробуй еще",
  needs_review: "попробуй еще",
};

function translateValidationError(error: string): string {
  let translated = error;
  const prefixes = [
    "Отсутствует обязательный блок: ",
    "Отсутствует обязательное событие: ",
  ];
  for (const prefix of prefixes) {
    if (translated.startsWith(prefix)) {
      const opcode = translated.slice(prefix.length).trim();
      translated = `${prefix}${getScratchBlockLabel(opcode)}`;
    }
  }
  return translated;
}

export default function ScratchStepEditor({
  lessonId,
  stepId,
  token,
  taskType,
  scratchRules,
}: {
  lessonId: number;
  stepId: number;
  token: string | null;
  taskType: ScratchTaskType | null;
  scratchRules: ScratchValidationRules | null;
}) {
  const [editorVm, setEditorVm] = useState<ScratchVm | null>(null);
  const [WrappedGui, setWrappedGui] = useState<ScratchEditorComponent | null>(null);
  const [serverProject, setServerProject] = useState<ScratchProjectResponse | null>(null);
  const [projectApplied, setProjectApplied] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [loadingFromServer, setLoadingFromServer] = useState(false);
  const [latestSubmission, setLatestSubmission] = useState<ScratchSubmissionResponse | null>(null);
  const [failedChecksCount, setFailedChecksCount] = useState(0);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const vmSetRef = useRef(false);
  const effectiveTaskType: ScratchTaskType = taskType ?? "scratch_creative";

  useEffect(() => {
    vmSetRef.current = false;
    setEditorVm(null);
    setProjectApplied(false);
    setServerProject(null);
    setLatestSubmission(null);
    setFailedChecksCount(0);
    setMessage(null);
  }, [stepId]);

  useEffect(() => {
    if (import.meta.env.MODE === "test") {
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const [scratchGuiModule, reduxModule] = await Promise.all([
          import("@scratch/scratch-gui"),
          import("redux"),
        ]);

        const GUI = scratchGuiModule.default as unknown as ScratchEditorComponent & {
          setAppElement?: (element: HTMLElement) => void;
        };
        const AppStateHOC = scratchGuiModule.AppStateHOC as (component: ScratchEditorComponent) => ScratchEditorComponent;
        const Wrapped = reduxModule.compose(AppStateHOC)(GUI) as ScratchEditorComponent;

        if (!cancelled) {
          if (typeof GUI.setAppElement === "function") {
            const appRoot = document.getElementById("root");
            if (appRoot) {
              GUI.setAppElement(appRoot);
            }
          }
          setWrappedGui(() => Wrapped);
        }
      } catch {
        if (!cancelled) {
          setError("Не удалось инициализировать Scratch-редактор.");
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  const fetchProject = useCallback(async () => {
    if (!token || !lessonId || !stepId) {
      return null;
    }
    const data = await apiFetch<ScratchProjectResponse>(`/lessons/${lessonId}/scratch-steps/${stepId}/project`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    setServerProject(data);
    return data;
  }, [token, lessonId, stepId]);

  const fetchLatestSubmission = useCallback(async () => {
    if (!token || !lessonId || !stepId) {
      return null;
    }
    const data = await apiFetch<ScratchSubmissionResponse | null>(
      `/lessons/${lessonId}/scratch-steps/${stepId}/submission/latest`,
      {
        headers: { Authorization: `Bearer ${token}` },
      }
    );
    setLatestSubmission(data);
    return data;
  }, [token, lessonId, stepId]);

  const fetchSubmissionHistory = useCallback(async () => {
    if (!token || !lessonId || !stepId) {
      return [];
    }
    const data = await apiFetch<ScratchSubmissionResponse[]>(
      `/lessons/${lessonId}/scratch-steps/${stepId}/submissions/history`,
      {
        headers: { Authorization: `Bearer ${token}` },
      }
    );
    const failedChecks = data.filter(
      (item) => item.status === "checked" && item.result === "fail"
    ).length;
    setFailedChecksCount(failedChecks);
    return data;
  }, [token, lessonId, stepId]);

  const loadIntoVm = useCallback(async (vm: ScratchVm, project: Record<string, unknown>) => {
    await vm.loadProject(JSON.stringify(project));
  }, []);

  useEffect(() => {
    if (!token || !lessonId || !stepId) {
      setLoading(false);
      return;
    }

    setLoading(true);
    fetchProject()
      .catch((fetchError) => {
        setMessage(fetchError instanceof Error ? fetchError.message : "Не удалось загрузить Scratch-проект");
      })
      .finally(() => setLoading(false));

    fetchLatestSubmission().catch(() => null);
    fetchSubmissionHistory().catch(() => null);
  }, [fetchProject, fetchSubmissionHistory, token, lessonId, stepId]);

  useEffect(() => {
    if (!editorVm || !serverProject || projectApplied) {
      return;
    }
    loadIntoVm(editorVm, serverProject.project_json)
      .then(() => {
        setProjectApplied(true);
        setMessage(serverProject.source === "template" ? "Загружен стартовый шаблон." : "Загружен сохранённый проект.");
      })
      .catch(() => {
        setMessage("Не удалось открыть проект в редакторе.");
      });
  }, [editorVm, serverProject, projectApplied, loadIntoVm]);

  const handleSave = async () => {
    if (!token || !lessonId || !stepId || !editorVm) {
      return;
    }

    setSaving(true);
    setMessage(null);
    try {
      const jsonString = editorVm.toJSON();
      const parsed = JSON.parse(jsonString) as Record<string, unknown>;
      const saved = await apiFetch<ScratchProjectResponse>(`/lessons/${lessonId}/scratch-steps/${stepId}/project`, {
        method: "PUT",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({ project_json: parsed }),
      });
      try {
        const submission = await apiFetch<ScratchSubmissionResponse>(
          `/lessons/${lessonId}/scratch-steps/${stepId}/submission/draft`,
          {
            method: "POST",
            headers: { Authorization: `Bearer ${token}` },
            body: JSON.stringify({ project_json: parsed }),
          }
        );
        setLatestSubmission(submission);
      } catch {
        // Draft submission is auxiliary and should not block the base save flow.
      }
      setServerProject(saved);
      setProjectApplied(true);
      setMessage("Проект сохранён.");
    } catch (saveError) {
      setMessage(saveError instanceof Error ? saveError.message : "Не удалось сохранить проект");
    } finally {
      setSaving(false);
    }
  };

  const handleLoad = async () => {
    if (!editorVm) {
      return;
    }

    setLoadingFromServer(true);
    setMessage(null);
    try {
      const loaded = await fetchProject();
      if (!loaded) {
        return;
      }
      await loadIntoVm(editorVm, loaded.project_json);
      setProjectApplied(true);
      setMessage(loaded.source === "template" ? "Загружен стартовый шаблон." : "Загружен сохранённый проект.");
    } catch (loadError) {
      setMessage(loadError instanceof Error ? loadError.message : "Не удалось загрузить проект");
    } finally {
      setLoadingFromServer(false);
    }
  };

  const readVmProject = (): Record<string, unknown> | null => {
    if (!editorVm) {
      return null;
    }
    try {
      return JSON.parse(editorVm.toJSON()) as Record<string, unknown>;
    } catch {
      setMessage("Не удалось прочитать текущий проект из редактора.");
      return null;
    }
  };

  const handleStructuralCheck = async () => {
    if (!token || !lessonId || !stepId) {
      return;
    }
    const project = readVmProject();
    if (!project) {
      return;
    }
    setSubmitting(true);
    setMessage(null);
    try {
      const submission = await apiFetch<ScratchSubmissionResponse>(`/lessons/${lessonId}/scratch-steps/${stepId}/check`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({ project_json: project }),
      });
      setLatestSubmission(submission);
      await fetchSubmissionHistory();
      setMessage(
        submission.result === "pass"
          ? "Отлично! Всё получилось."
          : submission.result === "needs_review"
            ? "Есть что доработать. Посмотри комментарий учителя."
            : "Пока не получилось. Попробуй ещё раз."
      );
    } catch (submitError) {
      setMessage(submitError instanceof Error ? submitError.message : "Ошибка автопроверки");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreativeSubmit = async () => {
    if (!token || !lessonId || !stepId) {
      return;
    }
    const project = readVmProject();
    if (!project) {
      return;
    }
    setSubmitting(true);
    setMessage(null);
    try {
      const submission = await apiFetch<ScratchSubmissionResponse>(`/lessons/${lessonId}/scratch-steps/${stepId}/submit`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({ project_json: project }),
      });
      setLatestSubmission(submission);
      await fetchSubmissionHistory();
      setMessage("Отправлено! Учитель скоро проверит работу.");
    } catch (submitError) {
      setMessage(submitError instanceof Error ? submitError.message : "Ошибка отправки работы");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={handleSave}
          disabled={saving || loadingFromServer || !editorVm}
          className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
        >
          {saving ? "Сохранение..." : "Сохранить"}
        </button>
        <button
          type="button"
          onClick={handleLoad}
          disabled={loadingFromServer || saving || submitting || !editorVm}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:opacity-60"
        >
          {loadingFromServer ? "Загрузка..." : "Загрузить"}
        </button>
        {effectiveTaskType === "scratch_structural" ? (
          <button
            type="button"
            onClick={handleStructuralCheck}
            disabled={submitting || saving || loadingFromServer || !editorVm}
            className="rounded-lg bg-emerald-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-emerald-400"
          >
            {submitting ? "Проверяем..." : "Проверить"}
          </button>
        ) : (
          <button
            type="button"
            onClick={handleCreativeSubmit}
            disabled={submitting || saving || loadingFromServer || !editorVm}
            className="rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white disabled:bg-indigo-400"
          >
            {submitting ? "Отправка..." : "Отправить учителю"}
          </button>
        )}
      </div>

      {loading ? <p className="text-sm text-slate-600">Загружаем Scratch-проект...</p> : null}
      {submitting && effectiveTaskType === "scratch_structural" ? (
        <div className="flex items-center gap-2 rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-sm text-sky-700">
          <span className="inline-block h-2 w-2 animate-ping rounded-full bg-sky-500" />
          <span className="animate-pulse">Идёт проверка...</span>
        </div>
      ) : null}

      <section className="h-[78vh] min-h-[640px] overflow-hidden rounded-xl border border-slate-200 bg-white">
        {error ? <p className="p-4 text-sm text-rose-700">{error}</p> : null}
        {import.meta.env.MODE === "test" ? (
          <div data-testid="scratch-editor-smoke" className="p-4 text-sm text-slate-600">
            Scratch editor test stub
          </div>
        ) : WrappedGui ? (
          <WrappedGui
            canEditTitle
            canSave={false}
            backpackVisible
            showComingSoon
            basePath={SCRATCH_BASE_PATH}
            assetHost={SCRATCH_ASSET_HOST}
            projectHost={SCRATCH_PROJECT_HOST}
            onClickLogo={() => {}}
            onVmInit={(vm: ScratchVm) => {
              if (!vmSetRef.current) {
                setEditorVm(vm);
                vmSetRef.current = true;
              }
            }}
          />
        ) : (
          <p className="p-4 text-sm text-slate-600">Инициализация Scratch-редактора...</p>
        )}
      </section>

      {effectiveTaskType === "scratch_structural" && failedChecksCount >= 3 ? (
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">
          <p className="font-medium">Что проверяется</p>
          <p>Блоки: {(scratchRules?.required_blocks ?? []).map((opcode) => getScratchBlockLabel(opcode)).join(", ") || "не заданы"}</p>
          <p>События: {(scratchRules?.required_events ?? ["event_whenflagclicked"]).map((opcode) => getScratchBlockLabel(opcode)).join(", ")}</p>
          <p>Цикл обязателен: {scratchRules?.require_loop ? "да" : "нет"}</p>
        </div>
      ) : null}

      {latestSubmission ? (
        <div
          className={`rounded-lg border p-3 text-sm ${
            latestSubmission.status === "submitted"
              ? "border-sky-300 bg-sky-50"
              : latestSubmission.result === "pass"
              ? "border-emerald-300 bg-emerald-100"
              : latestSubmission.result === "needs_review"
                ? "border-amber-300 bg-amber-100"
              : latestSubmission.result === "fail"
                ? "border-rose-200 bg-rose-50"
                : "border-slate-200 bg-white"
          }`}
        >
          <p className="font-medium">
            {latestSubmission.status === "submitted"
              ? "⏳ "
              : latestSubmission.result === "pass"
              ? "✅ "
              : latestSubmission.result === "needs_review"
                ? "⚠️ "
                : latestSubmission.result === "fail"
                  ? "❌ "
                  : ""}
            {latestSubmission.status === "submitted" ? "Последняя отправка" : "Последняя проверка"}
          </p>
          <p>Статус: {STATUS_TEXT[latestSubmission.status] ?? "Без статуса"}</p>
          {latestSubmission.status !== "submitted" && latestSubmission.result ? (
            <p>Результат: {RESULT_TEXT[latestSubmission.result] ?? latestSubmission.result}</p>
          ) : null}
          {typeof latestSubmission.score === "number" ? <p>Баллы: {latestSubmission.score}</p> : null}
          {latestSubmission.feedback ? <p>Комментарий: {latestSubmission.feedback}</p> : null}
          {latestSubmission.validation?.errors?.length ? (
            <ul className="list-disc pl-5 text-rose-700">
              {latestSubmission.validation.errors.slice(0, 3).map((item) => (
                <li key={item}>{translateValidationError(item)}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}

      {message ? <p className="text-sm text-slate-700">{message}</p> : null}
    </div>
  );
}
