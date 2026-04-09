import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import RoleLayout from "../components/RoleLayout";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";
import type { Profile } from "../types/auth";

export default function ProfilePage() {
  const { token, user } = useAuth();

  const [profile, setProfile] = useState<Profile | null>(null);
  const [fullName, setFullName] = useState("");
  const [studentGrade, setStudentGrade] = useState<string>("");
  const [teacherSubject, setTeacherSubject] = useState("");
  const [adminNote, setAdminNote] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      return;
    }

    apiFetch<Profile>("/profile/me", {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((data) => {
        setProfile(data);
        setFullName(data.full_name ?? "");
        setStudentGrade(data.student_grade ? String(data.student_grade) : "");
        setTeacherSubject(data.teacher_subject ?? "");
        setAdminNote(data.admin_note ?? "");
      })
      .finally(() => setLoading(false));
  }, [token]);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();

    if (!token || !user) {
      return;
    }

    setSaving(true);
    setMessage(null);

    try {
      const payload: Record<string, string | number | null> = {
        full_name: fullName || null,
        student_grade: null,
        teacher_subject: null,
        admin_note: null,
      };

      if (user.role === "student") {
        payload.student_grade = studentGrade ? Number(studentGrade) : null;
      } else if (user.role === "teacher") {
        payload.teacher_subject = teacherSubject || null;
      } else {
        payload.admin_note = adminNote || null;
      }

      const updated = await apiFetch<Profile>("/profile/me", {
        method: "PATCH",
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify(payload),
      });

      setProfile(updated);
      setMessage("Профиль обновлён.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Ошибка обновления профиля");
    } finally {
      setSaving(false);
    }
  };

  if (!user) {
    return null;
  }

  return (
    <RoleLayout title="Мой профиль">
      {loading ? (
        <p className="text-sm">Загрузка профиля...</p>
      ) : (
        <form className="space-y-4" onSubmit={onSubmit}>
          <p className="text-sm text-slate-600">Email: {profile?.email}</p>
          <p className="text-sm text-slate-600">Роль: {profile?.role}</p>

          <label className="block text-sm font-medium text-slate-700" htmlFor="profile-full-name">
            Полное имя
          </label>
          <input
            id="profile-full-name"
            type="text"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2"
          />

          {user.role === "student" ? (
            <>
              <label className="block text-sm font-medium text-slate-700" htmlFor="profile-student-grade">
                Класс (2-4)
              </label>
              <input
                id="profile-student-grade"
                type="number"
                min={2}
                max={4}
                value={studentGrade}
                onChange={(event) => setStudentGrade(event.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2"
              />
            </>
          ) : null}

          {user.role === "teacher" ? (
            <>
              <label className="block text-sm font-medium text-slate-700" htmlFor="profile-teacher-subject">
                Предмет
              </label>
              <input
                id="profile-teacher-subject"
                type="text"
                value={teacherSubject}
                onChange={(event) => setTeacherSubject(event.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2"
              />
            </>
          ) : null}

          {user.role === "admin" ? (
            <>
              <label className="block text-sm font-medium text-slate-700" htmlFor="profile-admin-note">
                Административная заметка
              </label>
              <textarea
                id="profile-admin-note"
                value={adminNote}
                onChange={(event) => setAdminNote(event.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2"
              />
            </>
          ) : null}

          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:bg-sky-400"
          >
            {saving ? "Сохраняем..." : "Сохранить профиль"}
          </button>

          {message ? <p className="text-sm text-slate-700">{message}</p> : null}

          {user.role === "teacher" ? (
            <div className="pt-2">
              <Link
                to="/courses"
                className="inline-flex rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-900"
              >
                Создать курс
              </Link>
            </div>
          ) : null}
        </form>
      )}
    </RoleLayout>
  );
}
