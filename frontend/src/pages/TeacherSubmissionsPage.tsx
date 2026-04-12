import { FormEvent, useEffect, useMemo, useState } from "react";

import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import { getScratchBlockLabel } from "../lib/scratchBlocks";
import type { TeacherGroup } from "../types/group";
import type {
  ScratchSubmissionHistoryResponse,
  ScratchSubmissionResult,
  ScratchSubmissionTeacherDetail,
  ScratchSubmissionTeacherListItem,
} from "../types/scratch";

const RESULT_OPTIONS: Array<{ value: ScratchSubmissionResult; label: string }> = [
  { value: "pass", label: "Пройдено" },
  { value: "fail", label: "Не пройдено" },
  { value: "needs_review", label: "Нужно доработать" },
];

const STATUS_OPTIONS: Array<{ value: string; label: string }> = [
  { value: "", label: "Все статусы" },
  { value: "submitted", label: "Отправлено" },
  { value: "checked", label: "Проверено" },
  { value: "pass", label: "Пройдено" },
  { value: "fail", label: "Не пройдено" },
  { value: "needs_review", label: "Нужно доработать" },
];

function formatResult(value: string | null): string {
  if (value === "pass") return "Пройдено";
  if (value === "fail") return "Не пройдено";
  if (value === "needs_review") return "Нужно доработать";
  return "—";
}

function formatStatus(value: string): string {
  if (value === "checked") return "Проверено";
  if (value === "submitted") return "Отправлено";
  if (value === "draft") return "Черновик";
  return value;
}

type ParsedScript = {
  targetName: string;
  lines: string[];
};

function buildReadableScripts(project: Record<string, unknown>): ParsedScript[] {
  const targets = project.targets;
  if (!Array.isArray(targets)) {
    return [];
  }

  const result: ParsedScript[] = [];
  for (const target of targets) {
    if (!target || typeof target !== "object") continue;
    const targetObj = target as Record<string, unknown>;
    const name = typeof targetObj.name === "string" ? targetObj.name : "Спрайт";
    const blocks = targetObj.blocks;
    if (!blocks || typeof blocks !== "object") continue;

    const blockMap = blocks as Record<
      string,
      {
        opcode?: unknown;
        next?: unknown;
        topLevel?: unknown;
        parent?: unknown;
        inputs?: unknown;
      }
    >;
    const topIds = Object.keys(blockMap).filter((id) => {
      const block = blockMap[id];
      return block && typeof block === "object" && block.topLevel === true;
    });
    const lines: string[] = [];

    const collectChildBlockIds = (rawInputs: unknown): string[] => {
      if (!rawInputs || typeof rawInputs !== "object") {
        return [];
      }
      const resultIds: string[] = [];
      for (const value of Object.values(rawInputs as Record<string, unknown>)) {
        if (!Array.isArray(value)) {
          continue;
        }
        for (const entry of value) {
          if (typeof entry === "string") {
            resultIds.push(entry);
          } else if (Array.isArray(entry)) {
            for (const nested of entry) {
              if (typeof nested === "string") {
                resultIds.push(nested);
              }
            }
          }
        }
      }
      return resultIds;
    };

    const formatChain = (startId: string): string => {
      const visited = new Set<string>();
      const walk = (blockId: string, depth: number): string[] => {
        if (visited.has(blockId) || depth > 150) {
          return [];
        }
        visited.add(blockId);
        const current = blockMap[blockId];
        if (!current || typeof current !== "object") {
          return [];
        }

        const currentLines: string[] = [];
        const opcode = typeof current.opcode === "string" ? current.opcode : null;
        if (opcode) {
          const prefix = depth > 0 ? `${"  ".repeat(depth)}↳ ` : "";
          currentLines.push(`${prefix}${getScratchBlockLabel(opcode)}`);
        }

        const childIds = collectChildBlockIds(current.inputs);
        for (const childId of childIds) {
          currentLines.push(...walk(childId, depth + 1));
        }

        const nextId = typeof current.next === "string" ? current.next : null;
        if (nextId) {
          currentLines.push(...walk(nextId, depth));
        }

        return currentLines;
      };

      return walk(startId, 0).join(" -> ");
    };

    for (const topId of topIds) {
      const chain = formatChain(topId);
      if (chain) {
        lines.push(chain);
      }
    }

    if (lines.length === 0) {
      const uniqueOpcodes = Array.from(
        new Set(
          Object.values(blockMap)
            .map((block) => (block && typeof block.opcode === "string" ? block.opcode : null))
            .filter((opcode): opcode is string => Boolean(opcode))
        )
      );
      if (uniqueOpcodes.length > 0) {
        lines.push(...uniqueOpcodes.map((opcode) => getScratchBlockLabel(opcode)));
      }
    }

    if (lines.length > 0) {
      result.push({ targetName: name, lines });
    }
  }
  return result;
}

export default function TeacherSubmissionsPage() {
  const { token } = useAuth();
  const authHeader = useMemo(
    () => (token ? { Authorization: `Bearer ${token}` } : undefined),
    [token]
  );

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const [groups, setGroups] = useState<TeacherGroup[]>([]);
  const [submissions, setSubmissions] = useState<ScratchSubmissionTeacherListItem[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<ScratchSubmissionTeacherDetail | null>(null);
  const [history, setHistory] = useState<ScratchSubmissionHistoryResponse | null>(null);

  const [groupFilter, setGroupFilter] = useState("");
  const [taskFilter, setTaskFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [reviewResult, setReviewResult] = useState<ScratchSubmissionResult>("needs_review");
  const [reviewScore, setReviewScore] = useState("");
  const [reviewFeedback, setReviewFeedback] = useState("");

  const taskOptions = useMemo(() => {
    const map = new Map<number, string>();
    for (const item of submissions) {
      map.set(item.task_id, item.task_title);
    }
    return Array.from(map.entries()).map(([id, title]) => ({ id, title }));
  }, [submissions]);

  const loadSubmissions = async () => {
    if (!authHeader) return;
    const params = new URLSearchParams();
    if (groupFilter) params.set("group_id", groupFilter);
    if (taskFilter) params.set("task_id", taskFilter);
    if (statusFilter) params.set("status", statusFilter);
    const query = params.toString();
    const data = await apiFetch<ScratchSubmissionTeacherListItem[]>(
      `/scratch-submissions${query ? `?${query}` : ""}`,
      { headers: authHeader }
    );
    setSubmissions(data);
    if (data.length === 0) {
      setSelectedId(null);
      setDetail(null);
      setHistory(null);
    } else if (!selectedId || !data.some((item) => item.id === selectedId)) {
      setSelectedId(data[0].id);
    }
  };

  const loadDetail = async (submissionId: number) => {
    if (!authHeader) return;
    const [detailData, historyData] = await Promise.all([
      apiFetch<ScratchSubmissionTeacherDetail>(`/scratch-submissions/${submissionId}`, {
        headers: authHeader,
      }),
      apiFetch<ScratchSubmissionHistoryResponse>(`/scratch-submissions/${submissionId}/history`, {
        headers: authHeader,
      }),
    ]);
    setDetail(detailData);
    setHistory(historyData);
    setReviewResult(detailData.result ?? "needs_review");
    setReviewScore(detailData.score?.toString() ?? "");
    setReviewFeedback(detailData.feedback ?? "");
  };

  useEffect(() => {
    if (!authHeader) return;
    Promise.all([
      apiFetch<TeacherGroup[]>("/groups/teacher", { headers: authHeader }).then(setGroups),
      loadSubmissions(),
    ])
      .catch((error) => {
        setMessage(error instanceof Error ? error.message : "Не удалось загрузить данные");
      })
      .finally(() => setLoading(false));
  }, [authHeader]);

  useEffect(() => {
    if (!authHeader) return;
    loadSubmissions().catch((error) => {
      setMessage(error instanceof Error ? error.message : "Не удалось загрузить submissions");
    });
  }, [groupFilter, taskFilter, statusFilter]);

  useEffect(() => {
    if (!selectedId) return;
    loadDetail(selectedId).catch((error) => {
      setMessage(error instanceof Error ? error.message : "Не удалось загрузить submission");
    });
  }, [selectedId]);

  const onSubmitReview = async (event: FormEvent) => {
    event.preventDefault();
    if (!authHeader || !selectedId) return;

    setSaving(true);
    setMessage(null);
    try {
      const updated = await apiFetch<ScratchSubmissionTeacherDetail>(`/scratch-submissions/${selectedId}/review`, {
        method: "POST",
        headers: authHeader,
        body: JSON.stringify({
          result: reviewResult,
          score: reviewScore === "" ? null : Number(reviewScore),
          feedback: reviewFeedback || null,
        }),
      });
      setDetail(updated);
      setMessage("Проверка сохранена.");
      await loadSubmissions();
      const updatedHistory = await apiFetch<ScratchSubmissionHistoryResponse>(`/scratch-submissions/${selectedId}/history`, {
        headers: authHeader,
      });
      setHistory(updatedHistory);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка сохранения проверки");
    } finally {
      setSaving(false);
    }
  };

  return (
    <RoleLayout title="Проверка Scratch-работ">
      {loading ? (
        <p className="text-sm">Загрузка submission...</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-[340px,1fr]">
          <section className="space-y-3 rounded-xl border border-slate-200 p-3">
            <h2 className="text-sm font-semibold">Фильтры</h2>
            <select
              value={groupFilter}
              onChange={(event) => setGroupFilter(event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Все группы</option>
              {groups.map((group) => (
                <option key={group.id} value={group.id}>
                  {group.name}
                </option>
              ))}
            </select>
            <select
              value={taskFilter}
              onChange={(event) => setTaskFilter(event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Все задания</option>
              {taskOptions.map((task) => (
                <option key={task.id} value={task.id}>
                  {task.title}
                </option>
              ))}
            </select>
            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              {STATUS_OPTIONS.map((option) => (
                <option key={option.value || "all"} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>

            <h2 className="pt-2 text-sm font-semibold">Работы учеников</h2>
            {submissions.length === 0 ? (
              <p className="text-sm text-slate-600">По фильтрам работ нет.</p>
            ) : (
              <ul className="max-h-[55vh] space-y-2 overflow-y-auto pr-1">
                {submissions.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedId(item.id)}
                      className={`w-full rounded-lg border p-2 text-left text-xs ${
                        selectedId === item.id ? "border-sky-400 bg-sky-50" : "border-slate-200"
                      }`}
                    >
                      <p className="font-semibold">{item.student_name}</p>
                      <p>{item.task_title}</p>
                      <p>Попытка #{item.attempt_number}</p>
                      <p>{formatStatus(item.status)} · {formatResult(item.result)}</p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="space-y-4 rounded-xl border border-slate-200 p-4">
            {!detail ? (
              <p className="text-sm text-slate-600">Выберите submission слева.</p>
            ) : (
              <>
                <div className="space-y-1 text-sm">
                  <p><span className="font-semibold">Ученик:</span> {detail.student_name} ({detail.student_email})</p>
                  <p><span className="font-semibold">Группа:</span> {detail.group_name ?? "—"}</p>
                  <p><span className="font-semibold">Урок:</span> {detail.lesson_title}</p>
                  <p><span className="font-semibold">Задание:</span> {detail.task_title}</p>
                  <p><span className="font-semibold">Статус:</span> {formatStatus(detail.status)}</p>
                  <p><span className="font-semibold">Результат:</span> {formatResult(detail.result)}</p>
                </div>

                <article className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <p className="text-sm font-semibold">Что нужно было сделать</p>
                  {detail.task_content ? (
                    <div
                      className="prose prose-slate mt-2 max-w-none text-sm"
                      dangerouslySetInnerHTML={{ __html: detail.task_content }}
                    />
                  ) : (
                    <p className="mt-2 text-sm text-slate-600">Описание задания не задано.</p>
                  )}
                </article>

                <details className="rounded-lg border border-slate-200 bg-slate-50 p-3" open>
                  <summary className="cursor-pointer text-sm font-semibold">Код проекта (понятный вид)</summary>
                  {(() => {
                    const scripts = buildReadableScripts(detail.project_data);
                    if (scripts.length === 0) {
                      return <p className="mt-2 text-sm text-slate-600">Не удалось выделить блоки из проекта.</p>;
                    }
                    return (
                      <div className="mt-2 space-y-3 text-sm">
                        {scripts.map((script) => (
                          <div key={script.targetName}>
                            <p className="font-semibold">{script.targetName}</p>
                            <ul className="list-disc pl-5 text-slate-700">
                              {script.lines.map((line, index) => (
                                <li key={`${script.targetName}-${index}`}>{line}</li>
                              ))}
                            </ul>
                          </div>
                        ))}
                      </div>
                    );
                  })()}
                </details>

                <details className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <summary className="cursor-pointer text-sm font-semibold">Исходный JSON</summary>
                  <pre className="mt-2 max-h-64 overflow-auto rounded bg-slate-900 p-3 text-[11px] text-slate-100">
                    {JSON.stringify(detail.project_data, null, 2)}
                  </pre>
                </details>

                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="mb-2 text-sm font-semibold">История попыток</p>
                  {history && history.attempts.length > 0 ? (
                    <ul className="space-y-1 text-xs">
                      {history.attempts.map((item) => (
                        <li key={item.id} className="rounded bg-slate-50 px-2 py-1">
                          #{item.attempt_number ?? "?"} · {formatStatus(item.status)} · {formatResult(item.result)} ·{" "}
                          {new Date(item.created_at).toLocaleString()}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-slate-600">Попыток пока нет.</p>
                  )}
                </div>

                <form className="space-y-2 rounded-lg border border-slate-200 p-3" onSubmit={onSubmitReview}>
                  <p className="text-sm font-semibold">Проверка учителем</p>
                  <select
                    value={reviewResult}
                    onChange={(event) => setReviewResult(event.target.value as ScratchSubmissionResult)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    {RESULT_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={reviewScore}
                    onChange={(event) => setReviewScore(event.target.value)}
                    placeholder="Оценка (0-100)"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <textarea
                    value={reviewFeedback}
                    onChange={(event) => setReviewFeedback(event.target.value)}
                    placeholder="Комментарий учителя"
                    className="min-h-24 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <button
                    type="submit"
                    disabled={saving}
                    className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
                  >
                    {saving ? "Сохраняем..." : "Сохранить проверку"}
                  </button>
                </form>
              </>
            )}
            {message ? <p className="text-sm text-slate-700">{message}</p> : null}
          </section>
        </div>
      )}
    </RoleLayout>
  );
}
