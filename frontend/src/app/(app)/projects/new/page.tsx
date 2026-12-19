"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNotice, PageHead } from "@/components/ui";
import { api, ApiError, fieldError, useApi } from "@/lib/api";
import { PHASES } from "@/lib/labels";
import type { Member } from "@/lib/types";

export default function NewProjectPage() {
  const router = useRouter();
  const people = useApi<Member[]>("/directory").data ?? [];
  const [error, setError] = useState<ApiError | null>(null);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    try {
      const p = await api<{ id: number }>("/projects", {
        method: "POST",
        body: {
          code: String(f.get("code")).trim().toUpperCase(),
          name: String(f.get("name")).trim(),
          description: String(f.get("description")).trim(),
          phase: f.get("phase"),
          lead_user_id: f.get("lead_user_id") ? Number(f.get("lead_user_id")) : null,
        },
      });
      router.push(`/projects/${p.id}`);
    } catch (err) {
      setError(err as ApiError);
    }
  }

  return (
    <>
      <PageHead title="Yeni proje" />
      <form className="form-panel stack" onSubmit={submit}>
        <ErrorNotice error={error} />
        <div className="grid2">
          <label>
            Kod *
            <span className="hint">Büyük harf, rakam ve tire. Örnek: PRJ-MOB</span>
            <input name="code" required pattern="[A-Za-z0-9-]{2,20}" aria-invalid={fieldError(error, "code") ? true : undefined} />
          </label>
          <label>
            Proje adı *
            <input name="name" required minLength={3} maxLength={120} />
          </label>
          <label>
            Aşama
            <select name="phase" defaultValue="planning">
              {Object.entries(PHASES).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            Sorumlu
            <select name="lead_user_id" defaultValue="">
              <option value="">Seçilmedi</option>
              {people.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Açıklama
          <textarea name="description" maxLength={2000} />
        </label>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="primary" type="submit">
            Kaydet
          </button>
          <button type="button" onClick={() => router.push("/projects")}>
            Vazgeç
          </button>
        </div>
      </form>
    </>
  );
}
