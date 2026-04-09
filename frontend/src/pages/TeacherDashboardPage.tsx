import { FormEvent, useEffect, useState } from "react";

import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import type { GroupWithMembers, TeacherGroup } from "../types/group";

export default function TeacherDashboardPage() {
  const { token } = useAuth();

  const [groups, setGroups] = useState<TeacherGroup[]>([]);
  const [groupName, setGroupName] = useState("");
  const [selectedGroup, setSelectedGroup] = useState<GroupWithMembers | null>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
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

  useEffect(() => {
    if (!token) {
      return;
    }

    loadGroups().finally(() => setLoading(false));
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

    const details = await apiFetch<GroupWithMembers>(`/groups/teacher/${group.id}/members`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    setSelectedGroup(details);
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
                      </div>
                      <button
                        type="button"
                        onClick={() => onSelectGroup(group)}
                        className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                      >
                        Состав
                      </button>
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
        </div>
      )}
    </RoleLayout>
  );
}
