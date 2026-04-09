import { FormEvent, useEffect, useState } from "react";

import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import type { StudentGroupInfo, TeacherGroup } from "../types/group";

export default function StudentDashboardPage() {
  const { token } = useAuth();

  const [group, setGroup] = useState<TeacherGroup | null>(null);
  const [joinCode, setJoinCode] = useState("");
  const [loading, setLoading] = useState(true);
  const [joining, setJoining] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      return;
    }

    apiFetch<StudentGroupInfo>("/groups/student", {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((data) => setGroup(data.group))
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
      setJoinCode("");
      setMessage("Вы успешно вступили в группу.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Ошибка вступления в группу");
    } finally {
      setJoining(false);
    }
  };

  return (
    <RoleLayout title="Кабинет ученика">
      {loading ? (
        <p className="text-sm">Загрузка данных группы...</p>
      ) : group ? (
        <div className="space-y-2">
          <p className="text-sm text-slate-700">Вы состоите в группе.</p>
          <p className="text-sm">Название: <span className="font-semibold">{group.name}</span></p>
          <p className="text-sm">Код группы: <span className="font-mono">{group.join_code}</span></p>
        </div>
      ) : (
        <form className="space-y-4" onSubmit={onJoin}>
          <p className="text-sm text-slate-700">
            Вы пока не состоите в группе. Введите код приглашения от учителя.
          </p>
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
    </RoleLayout>
  );
}
