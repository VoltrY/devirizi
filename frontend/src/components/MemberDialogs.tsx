"use client";

import { useState, type FormEvent } from "react";
import { ApiError, patch, post, type MembershipView } from "@/lib/api";
import { useMe } from "./session";
import { Alert, Button, Dialog, Field, inputCls } from "./ui";

const ROLES: [string, string][] = [
  ["admin", "Organizasyon yöneticisi"],
  ["member", "Ekip üyesi"],
  ["it", "BT sorumlusu"],
  ["auditor", "Danışman / denetçi"],
];

export function AddMember({ onClose, onSaved }: { onClose: () => void; onSaved: (m: MembershipView) => void }) {
  const [f, setF] = useState({ email: "", display_name: "", role: "member", title: "", initial_password: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (f.initial_password.length < 10) return setError("Geçici parola en az 10 karakter olmalıdır.");
    setBusy(true);
    try {
      onSaved(await post<MembershipView>("/members", f));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Üye eklenemedi.");
      setBusy(false);
    }
  }
  return (
    <Dialog
      open
      onClose={onClose}
      title="Üye ekle"
      description="Kişi bu kuruma seçilen rolle eklenir. Geçici parolayı kendisine güvenli bir kanaldan iletin."
      footer={
        <>
          <Button onClick={onClose}>Vazgeç</Button>
          <Button type="submit" form="member-form" variant="primary" busy={busy}>
            Üyeyi ekle
          </Button>
        </>
      }
    >
      <form id="member-form" onSubmit={submit} className="space-y-4" noValidate>
        {error && <Alert>{error}</Alert>}
        <Field label="Ad soyad" required>
          <input className={inputCls} value={f.display_name} onChange={(e) => setF({ ...f, display_name: e.target.value })} />
        </Field>
        <Field label="E-posta" required>
          <input className={inputCls} type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Rol" required>
            <select className={inputCls} value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>
              {ROLES.map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Unvan">
            <input className={inputCls} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="Örn. Etkinlik ekibi" />
          </Field>
        </div>
        <Field label="Geçici parola" required help="En az 10 karakter. Sunucuda Argon2 ile hashlenir.">
          <input className={inputCls} type="password" autoComplete="new-password" value={f.initial_password} onChange={(e) => setF({ ...f, initial_password: e.target.value })} />
        </Field>
      </form>
    </Dialog>
  );
}

export function EditMembership({ m, onClose, onSaved }: { m: MembershipView; onClose: () => void; onSaved: () => void }) {
  const me = useMe();
  const self = m.user.id === me.user.id;
  const [role, setRole] = useState(m.role);
  const [title, setTitle] = useState(m.title);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function save(body: Record<string, unknown>) {
    setError(null);
    setBusy(true);
    try {
      await patch(`/members/${m.user.id}`, body);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Kaydedilemedi.");
      setBusy(false);
    }
  }
  return (
    <Dialog
      open
      onClose={onClose}
      title={`${m.user.name} · Üyeliği düzenle`}
      footer={
        <>
          {!self &&
            (m.active ? (
              <Button variant="danger" className="mr-auto" busy={busy} onClick={() => save({ active: false })}>
                Üyeliği pasifleştir
              </Button>
            ) : (
              <Button className="mr-auto" busy={busy} onClick={() => save({ active: true })}>
                Yeniden etkinleştir
              </Button>
            ))}
          <Button onClick={onClose}>Vazgeç</Button>
          <Button variant="primary" busy={busy} onClick={() => save({ role, title })}>
            Kaydet
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <Field label="Rol" help={self ? "Kendi rolünüzü değiştiremezsiniz." : undefined}>
          <select className={inputCls} value={role} disabled={self} onChange={(e) => setRole(e.target.value as MembershipView["role"])}>
            {ROLES.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Unvan">
          <input className={inputCls} value={title} onChange={(e) => setTitle(e.target.value)} />
        </Field>
        {!self && m.active && <p className="text-[12.5px] text-ink-2">Pasifleştirilen üye kurum adına işlem yapamaz; bu kurumdaki açık oturumları hemen iptal edilir.</p>}
      </div>
    </Dialog>
  );
}

