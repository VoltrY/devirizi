"use client";

import { useState } from "react";
import { api, ApiError, fieldError, useApi } from "@/lib/api";
import { KINDS } from "@/lib/labels";
import type { Asset, Member } from "@/lib/types";
import { ErrorNotice } from "./ui";

type Props = { asset?: Asset & { notes: string }; editAll: boolean; onSaved: (id: number) => void; onCancel: () => void };

export default function AssetForm({ asset, editAll, onSaved, onCancel }: Props) {
  const projects = useApi<{ id: number; name: string }[]>("/projects").data ?? [];
  const people = useApi<Member[]>("/directory").data ?? [];
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const text = (k: string) => String(f.get(k) ?? "").trim();
    const date = (k: string) => text(k) || null;
    const body: Record<string, unknown> = {
      name: text("name"),
      platform: text("platform"),
      identifier: text("identifier"),
      account_email: text("account_email") || null,
      last_verified_at: date("last_verified_at"),
      renewal_date: date("renewal_date"),
      notes: text("notes"),
    };
    if (editAll) {
      body.kind = text("kind");
      body.project_id = Number(text("project_id"));
      body.primary_owner_id = Number(text("primary_owner_id"));
      body.secondary_owner_ids = text("secondary_owner_id") ? [Number(text("secondary_owner_id"))] : [];
      body.privileged = text("privileged") === "yes";
    }
    setBusy(true);
    try {
      const saved = asset
        ? await api<Asset>(`/assets/${asset.id}`, { method: "PATCH", body })
        : await api<Asset>("/assets", { method: "POST", body });
      onSaved(saved.id);
    } catch (err) {
      setError(err as ApiError);
      setBusy(false);
    }
  }

  const err = (k: string) => fieldError(error, k);
  const invalid = (k: string) => (err(k) ? true : undefined);

  return (
    <form className="form-panel stack" onSubmit={submit} noValidate={false}>
      <ErrorNotice error={error} />
      <label>
        Varlık adı *
        <input name="name" required minLength={2} maxLength={140} defaultValue={asset?.name} aria-invalid={invalid("name")} />
        {err("name") && <span className="field-error">{err("name")}</span>}
      </label>
      <div className="grid2">
        <label>
          Tür *
          <select name="kind" required defaultValue={asset?.kind ?? ""} disabled={!editAll}>
            <option value="" disabled>
              Seçin
            </option>
            {Object.entries(KINDS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          Proje *
          <select name="project_id" required defaultValue={asset?.project.id ?? ""} disabled={!editAll}>
            <option value="" disabled>
              Seçin
            </option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Platform
          <input name="platform" maxLength={80} defaultValue={asset?.platform} />
        </label>
        <label>
          Hesap adı veya adres
          <input name="identifier" maxLength={200} defaultValue={asset?.identifier} />
        </label>
        <label>
          Giriş e-postası
          <input name="account_email" type="email" defaultValue={asset?.account_email ?? ""} aria-invalid={invalid("account_email")} />
          {err("account_email") && <span className="field-error">{err("account_email")}</span>}
        </label>
        <label>
          Erişim düzeyi *
          <select name="privileged" defaultValue={asset?.privileged ? "yes" : "no"} disabled={!editAll}>
            <option value="no">Standart</option>
            <option value="yes">Ayrıcalıklı (yönetici)</option>
          </select>
        </label>
        <label>
          Birincil sorumlu *
          <select name="primary_owner_id" required defaultValue={asset?.primary_owner?.id ?? ""} disabled={!editAll}>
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
          İkinci sorumlu
          <select name="secondary_owner_id" defaultValue={asset?.secondary_owners[0]?.id ?? ""} disabled={!editAll}>
            <option value="">Yok</option>
            {people.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Son doğrulama tarihi
          <input name="last_verified_at" type="date" defaultValue={asset?.last_verified_at ?? ""} />
        </label>
        <label>
          Yenileme tarihi
          <input name="renewal_date" type="date" defaultValue={asset?.renewal_date ?? ""} />
        </label>
      </div>
      <label>
        Notlar
        <span className="hint">Parola, erişim anahtarı veya token yazmayın.</span>
        <textarea name="notes" maxLength={2000} defaultValue={asset?.notes} aria-invalid={invalid("notes")} />
        {err("notes") && <span className="field-error">{err("notes")}</span>}
      </label>
      <div className="row" style={{ display: "flex", gap: 8 }}>
        <button className="primary" type="submit" disabled={busy}>
          Kaydet
        </button>
        <button type="button" onClick={onCancel}>
          Vazgeç
        </button>
      </div>
    </form>
  );
}
