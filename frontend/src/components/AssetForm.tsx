"use client";

import { useState, type FormEvent } from "react";
import { ApiError, patch, post, type AssetDetail, type AssetRow, type DirectoryEntry, type ProjectRow } from "@/lib/api";
import { todayIso } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Alert, Button, Dialog, Field, inputCls, textareaCls } from "./ui";

const KINDS: [string, string][] = [
  ["email", "E-posta hesabı"],
  ["social", "Sosyal medya"],
  ["code", "Kod deposu"],
  ["storage", "Dosya / klasör"],
  ["domain", "Alan adı"],
  ["document", "Belge"],
  ["service", "Servis paneli"],
];

type Props = {
  open: boolean;
  onClose: () => void;
  onSaved: (a: AssetRow) => void;
  asset?: AssetDetail;
  ownerOnly?: boolean; // birincil sorumlu: yalnız açıklayıcı alanlar
};

export function AssetForm({ open, onClose, onSaved, asset, ownerOnly }: Props) {
  const dir = useApi<DirectoryEntry[]>(open && !ownerOnly ? "/directory" : null);
  const projects = useApi<ProjectRow[]>(open && !ownerOnly ? "/projects" : null);
  const [f, setF] = useState(() => ({
    name: asset?.name ?? "",
    kind: asset?.kind ?? "service",
    platform: asset?.platform ?? "",
    identifier: asset?.identifier ?? "",
    project_id: asset ? String(asset.project.id) : "",
    account_email: asset?.account_email ?? "",
    primary_owner_id: asset?.primary_owner ? String(asset.primary_owner.id) : "",
    secondary_owner_ids: asset?.secondary_owners.map((s) => s.id) ?? ([] as number[]),
    privileged: asset?.privileged ?? false,
    last_verified_at: asset?.last_verified_at ?? "",
    notes: asset?.notes ?? "",
    linked_project_ids: asset?.projects.filter((p) => !p.primary).map((p) => p.id) ?? ([] as number[]),
  }));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF((s) => ({ ...s, [k]: v }));
  const lockedOwner = !!asset?.active_handover;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (f.name.trim().length < 2) return setError("Varlık adı en az 2 karakter olmalıdır.");
    if (!ownerOnly && (!f.project_id || !f.primary_owner_id)) return setError("Proje ve birincil sorumlu zorunludur.");
    const base = {
      name: f.name.trim(),
      platform: f.platform.trim(),
      identifier: f.identifier.trim(),
      account_email: f.account_email.trim() || null,
      last_verified_at: f.last_verified_at || null,
      notes: f.notes,
    };
    const full = {
      ...base,
      kind: f.kind,
      project_id: Number(f.project_id),
      primary_owner_id: Number(f.primary_owner_id),
      secondary_owner_ids: f.secondary_owner_ids,
      privileged: f.privileged,
      linked_project_ids: f.linked_project_ids.filter((id) => id !== Number(f.project_id)),
    };
    setBusy(true);
    try {
      const saved = asset
        ? await patch<AssetRow>(`/assets/${asset.id}`, ownerOnly ? base : full)
        : await post<AssetRow>("/assets", full);
      onSaved(saved);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Kaydedilemedi.");
    } finally {
      setBusy(false);
    }
  }

  const people = dir.data ?? [];
  return (
    <Dialog
      open={open}
      onClose={onClose}
      wide
      title={asset ? `${asset.code} · Varlığı düzenle` : "Yeni dijital varlık"}
      description="Parola, API anahtarı veya erişim tokenı girmeyin; Devirİzi bu bilgileri saklamaz ve reddeder."
      footer={
        <>
          <Button type="button" onClick={onClose}>
            Vazgeç
          </Button>
          <Button type="submit" form="asset-form" variant="primary" busy={busy}>
            {asset ? "Değişiklikleri kaydet" : "Varlığı ekle"}
          </Button>
        </>
      }
    >
      <form id="asset-form" onSubmit={submit} className="space-y-4" noValidate>
        {error && <Alert>{error}</Alert>}
        <Field label="Varlık adı" required>
          <input className={inputCls} value={f.name} onChange={(e) => set("name", e.target.value)} placeholder="Örn. GitHub organizasyonu" />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          {!ownerOnly && (
            <Field label="Tür" required>
              <select className={inputCls} value={f.kind} onChange={(e) => set("kind", e.target.value)}>
                {KINDS.map(([v, l]) => (
                  <option key={v} value={v}>
                    {l}
                  </option>
                ))}
              </select>
            </Field>
          )}
          <Field label="Platform">
            <input className={inputCls} value={f.platform} onChange={(e) => set("platform", e.target.value)} placeholder="Örn. GitHub" />
          </Field>
          <Field label="Tanımlayıcı" help="Hesap adı, URL veya klasör yolu">
            <input className={inputCls} value={f.identifier} onChange={(e) => set("identifier", e.target.value)} />
          </Field>
          <Field label="Hesap e-postası">
            <input className={inputCls} type="email" value={f.account_email} onChange={(e) => set("account_email", e.target.value)} placeholder="ekip@kurum.example" />
          </Field>
          <Field label="Son doğrulama tarihi">
            <input className={inputCls} type="date" max={todayIso()} value={f.last_verified_at} onChange={(e) => set("last_verified_at", e.target.value)} />
          </Field>
        </div>
        {!ownerOnly && (
          <>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Ana proje" required>
                <select className={inputCls} value={f.project_id} onChange={(e) => set("project_id", e.target.value)}>
                  <option value="">Seçin</option>
                  {(projects.data ?? []).map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.code} · {p.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Birincil sorumlu" required help={lockedOwner ? "Açık devirde; birincil sorumlu ancak devir kapanışıyla değişir." : undefined}>
                <select className={inputCls} value={f.primary_owner_id} disabled={lockedOwner} onChange={(e) => set("primary_owner_id", e.target.value)}>
                  <option value="">Seçin</option>
                  {people.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} · {p.role_label}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
            <fieldset>
              <legend className="mb-1 text-[12.5px] font-medium">İkinci sorumlular</legend>
              <div className="flex flex-wrap gap-x-4 gap-y-1.5">
                {people
                  .filter((p) => String(p.id) !== f.primary_owner_id)
                  .map((p) => (
                    <label key={p.id} className="inline-flex items-center gap-1.5 text-[13px]">
                      <input
                        type="checkbox"
                        checked={f.secondary_owner_ids.includes(p.id)}
                        onChange={(e) => set("secondary_owner_ids", e.target.checked ? [...f.secondary_owner_ids, p.id] : f.secondary_owner_ids.filter((x) => x !== p.id))}
                      />
                      {p.name}
                    </label>
                  ))}
              </div>
            </fieldset>
            <fieldset>
              <legend className="mb-1 text-[12.5px] font-medium">Bağlantılı diğer projeler</legend>
              <div className="flex flex-wrap gap-x-4 gap-y-1.5">
                {(projects.data ?? [])
                  .filter((p) => String(p.id) !== f.project_id)
                  .map((p) => (
                    <label key={p.id} className="inline-flex items-center gap-1.5 text-[13px]">
                      <input
                        type="checkbox"
                        checked={f.linked_project_ids.includes(p.id)}
                        onChange={(e) => set("linked_project_ids", e.target.checked ? [...f.linked_project_ids, p.id] : f.linked_project_ids.filter((x) => x !== p.id))}
                      />
                      {p.name}
                    </label>
                  ))}
              </div>
            </fieldset>
            <label className="flex items-start gap-2 text-[13px]">
              <input type="checkbox" className="mt-1" checked={f.privileged} onChange={(e) => set("privileged", e.target.checked)} />
              <span>
                Ayrıcalıklı (yönetici düzeyi) erişim
                <span className="block text-[12px] text-ink-2">Risk puanına +30 ekler.</span>
              </span>
            </label>
          </>
        )}
        <Field label="Notlar">
          <textarea className={textareaCls} rows={3} value={f.notes} onChange={(e) => set("notes", e.target.value)} />
        </Field>
      </form>
    </Dialog>
  );
}
