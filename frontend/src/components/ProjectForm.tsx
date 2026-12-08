"use client";

import { useState, type FormEvent } from "react";
import { ApiError, patch, post, type DirectoryEntry, type ProjectRow } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { Alert, Button, Dialog, Field, inputCls, textareaCls } from "./ui";

export function ProjectForm({ project, onClose, onSaved }: { project?: ProjectRow; onClose: () => void; onSaved: (p: ProjectRow) => void }) {
  const dir = useApi<DirectoryEntry[]>("/directory");
  const [code, setCode] = useState(project?.code ?? "PRJ-");
  const [name, setName] = useState(project?.name ?? "");
  const [description, setDescription] = useState(project?.description ?? "");
  const [lead, setLead] = useState(project?.lead ? String(project.lead.id) : "");
  const [status, setStatus] = useState(project?.status ?? "active");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!project && !/^[A-Z0-9-]{2,20}$/.test(code)) return setError("Kod yalnızca büyük harf, rakam ve tire içerebilir (2–20 karakter).");
    if (name.trim().length < 3) return setError("Proje adı en az 3 karakter olmalıdır.");
    setBusy(true);
    try {
      const body = { name: name.trim(), description: description.trim(), lead_user_id: lead ? Number(lead) : null };
      const saved = project
        ? await patch<ProjectRow>(`/projects/${project.id}`, { ...body, status })
        : await post<ProjectRow>("/projects", { ...body, code });
      onSaved(saved);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Kaydedilemedi.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title={project ? `${project.code} · Projeyi düzenle` : "Yeni proje"}
      footer={
        <>
          <Button type="button" onClick={onClose}>
            Vazgeç
          </Button>
          <Button type="submit" form="project-form" variant="primary" busy={busy}>
            {project ? "Kaydet" : "Projeyi oluştur"}
          </Button>
        </>
      }
    >
      <form id="project-form" onSubmit={submit} className="space-y-4" noValidate>
        {error && <Alert>{error}</Alert>}
        {!project && (
          <Field label="Proje kodu" required help="Örn. PRJ-MOB. Sonradan değiştirilemez.">
            <input className={`${inputCls} mono`} value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} />
          </Field>
        )}
        <Field label="Proje adı" required>
          <input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Açıklama">
          <textarea className={textareaCls} rows={3} value={description} onChange={(e) => setDescription(e.target.value)} />
        </Field>
        <Field label="Proje sorumlusu">
          <select className={inputCls} value={lead} onChange={(e) => setLead(e.target.value)}>
            <option value="">Atanmamış</option>
            {(dir.data ?? []).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} · {p.role_label}
              </option>
            ))}
          </select>
        </Field>
        {project && (
          <Field label="Durum">
            <select className={inputCls} value={status} onChange={(e) => setStatus(e.target.value as "active" | "archived")}>
              <option value="active">Aktif</option>
              <option value="archived">Arşivlendi</option>
            </select>
          </Field>
        )}
      </form>
    </Dialog>
  );
}
