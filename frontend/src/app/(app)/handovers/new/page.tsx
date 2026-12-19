"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ErrorNotice, PageHead, RiskLevel } from "@/components/ui";
import { api, ApiError, useApi } from "@/lib/api";
import { todayIso } from "@/lib/format";
import type { Asset, Member } from "@/lib/types";

type Eligible = {
  assets: (Asset & { blocked_reason: string | null })[];
  projects: { id: number; code: string; name: string; phase_label: string; is_lead: boolean; blocked_reason: string | null }[];
};

export default function NewHandoverPage() {
  const router = useRouter();
  const people = useApi<Member[]>("/directory").data ?? [];
  const [fromId, setFromId] = useState("");
  const eligible = useApi<Eligible>(fromId ? `/handovers/eligible?from_user_id=${fromId}` : null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    try {
      const h = await api<{ id: number }>("/handovers", {
        method: "POST",
        body: {
          title: f.get("title"),
          description: f.get("description"),
          from_user_id: Number(f.get("from_user_id")),
          to_user_id: Number(f.get("to_user_id")),
          due_date: f.get("due_date"),
          asset_ids: f.getAll("asset_ids").map(Number),
          project_ids: f.getAll("project_ids").map(Number),
        },
      });
      router.push(`/handovers/${h.id}`);
    } catch (err) {
      setError(err as ApiError);
      setBusy(false);
    }
  }

  const options = eligible.data;

  return (
    <>
      <PageHead title="Yeni devir paketi" />
      <form className="form-panel stack" style={{ maxWidth: 760 }} onSubmit={submit}>
        <ErrorNotice error={error} />
        <label>
          Başlık *
          <input name="title" required minLength={3} maxLength={140} placeholder="Örnek: Proje sorumluluğu devri" />
        </label>
        <div className="grid2">
          <label>
            Devreden *
            <select name="from_user_id" required value={fromId} onChange={(e) => setFromId(e.target.value)}>
              <option value="" disabled>
                Seçin
              </option>
              {people.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Devralan *
            <select name="to_user_id" required defaultValue="">
              <option value="" disabled>
                Seçin
              </option>
              {people
                .filter((p) => String(p.id) !== fromId)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Son tarih *
            <input name="due_date" type="date" required min={todayIso()} defaultValue={todayIso(14)} />
          </label>
        </div>
        <label>
          Açıklama
          <textarea name="description" maxLength={2000} />
        </label>

        {fromId && (
          <>
            <fieldset>
              <legend>Varlıklar * (devredenin birincil sorumlu olduğu)</legend>
              {eligible.loading && <p className="muted">Yükleniyor…</p>}
              {options && options.assets.length === 0 && <p className="muted">Bu kişinin birincil sorumlu olduğu varlık yok.</p>}
              {options?.assets.map((a) => (
                <label key={a.id} className="check">
                  <input type="checkbox" name="asset_ids" value={a.id} disabled={!!a.blocked_reason} />
                  <span>
                    {a.name} <span className="muted">· {a.kind_label}</span> · <RiskLevel risk={a.risk} />
                    {a.blocked_reason && <span className="muted"> · Seçilemez: {a.blocked_reason}</span>}
                  </span>
                </label>
              ))}
            </fieldset>
            <fieldset>
              <legend>Proje bilgisi</legend>
              <p className="muted">
                Seçilen projenin aşaması, açık işleri, kararları, tarihleri ve bağlantıları teslim edilir. Proje sorumluluğu
                yalnız devreden projenin sorumlusuysa kapanışta devralana geçer.
              </p>
              {options && options.projects.length === 0 && <p className="muted">İlgili proje yok.</p>}
              {options?.projects.map((p) => (
                <label key={p.id} className="check">
                  <input type="checkbox" name="project_ids" value={p.id} disabled={!!p.blocked_reason} />
                  <span>
                    {p.name} <span className="muted">· {p.phase_label}{p.is_lead ? " · sorumlusu devreden" : ""}</span>
                    {p.blocked_reason && <span className="muted"> · Seçilemez: {p.blocked_reason}</span>}
                  </span>
                </label>
              ))}
            </fieldset>
          </>
        )}
        <div style={{ display: "flex", gap: 8 }}>
          <button className="primary" type="submit" disabled={busy}>
            Paketi oluştur
          </button>
          <button type="button" onClick={() => router.push("/handovers")}>
            Vazgeç
          </button>
        </div>
      </form>
    </>
  );
}
