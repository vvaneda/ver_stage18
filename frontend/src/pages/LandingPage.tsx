import { useState } from "react";

import { getApiUrl } from "../lib/api";

type HealthResponse = {
  status: string;
  database: string;
};

export default function LandingPage() {
  const apiUrl = getApiUrl();
  const [message, setMessage] = useState("Нажмите кнопку для проверки backend.");
  const [loading, setLoading] = useState(false);

  const checkBackend = async () => {
    setLoading(true);
    setMessage("Проверяем доступность backend...");

    try {
      const response = await fetch(`${apiUrl}/health`);
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = (await response.json()) as HealthResponse;
      setMessage(`Backend доступен: status=${data.status}, database=${data.database}`);
    } catch {
      setMessage("Backend недоступен. Проверьте, что backend и БД запущены.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="min-h-screen bg-slate-100 text-slate-900">
      <section className="mx-auto max-w-3xl px-6 py-16">
        <h1 className="text-3xl font-bold">Scratch Learning Platform</h1>
        <p className="mt-3 text-base text-slate-700">
          Базовый каркас frontend. На этом этапе доступна проверка backend и базовая авторизация.
        </p>

        <div className="mt-8 rounded-xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
          <p className="text-sm text-slate-600">API URL: {apiUrl}</p>
          <button
            type="button"
            onClick={checkBackend}
            disabled={loading}
            className="mt-4 rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-sky-400"
          >
            {loading ? "Проверка..." : "Проверить backend"}
          </button>
          <p className="mt-4 text-sm">{message}</p>
        </div>
      </section>
    </main>
  );
}
