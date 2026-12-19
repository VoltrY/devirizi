"use client";

import Link from "next/link";
import { useState } from "react";
import { useMe } from "@/components/Shell";
import { ErrorNotice, PageHead, TableState } from "@/components/ui";
import { api, ApiError, useApi } from "@/lib/api";
import type { UserRef } from "@/lib/types";

type MemberRow = {
  id: number;
  user: UserRef;
  role: string;
  role_label: string;
  title: string;
  active: boolean;
  primary_asset_count: number;
  open_handover_count: number;
};

const ROLES: Record<string, string> = {
  admin: "Kurum yöneticisi",
  manager: "Proje yöneticisi",
  it: "BT sorumlusu",
  auditor: "Danışman / denetçi",
  member: "Ekip üyesi",
};

export default function MembersPage() {
  const { me } = useMe();
  const isAdmin = me.permissions.manage_members;
  const { data, error, loading, reload } = useApi<MemberRow[]>("/members");
  const [actionError, setActionError] = useState<ApiError | null>(null);
  const [adding, setAdding] = useState(false);

  async function update(userId: number, body: object) {
    try {
      await api(`/members/${userId}`, { method: "PATCH", body });
      setActionError(null);
      reload();
    } catch (e) {
      setActionError(e as ApiError);
    }
  }

  async function addMember(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    try {
      await api("/members", { method: "POST", body: Object.fromEntries(f.entries()) });
      setAdding(false);
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err as ApiError);
    }
  }

  return (
    <>
      <PageHead title="Kurum ve üyeler" subline={me.org.name}>
        {isAdmin && !adding && (
          <button type="button" className="primary" onClick={() => setAdding(true)}>
            Üye ekle
          </button>
        )}
      </PageHead>
      <ErrorNotice error={error ?? actionError} onRetry={error ? reload : undefined} />
      {adding && (
        <form className="form-panel stack" onSubmit={addMember} style={{ marginBottom: 16 }}>
          <div className="grid2">
            <label>
              Ad soyad *
              <input name="display_name" required minLength={3} />
            </label>
            <label>
              E-posta *
              <input name="email" type="email" required />
            </label>
            <label>
              Rol *
              <select name="role" defaultValue="member">
                {Object.entries(ROLES).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Unvan
              <input name="title" maxLength={80} />
            </label>
            <label>
              İlk parola *
              <span className="hint">En az 10 karakter. Kişiye ayrı kanaldan iletin.</span>
              <input name="initial_password" type="password" required minLength={10} autoComplete="new-password" />
            </label>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="primary" type="submit">
              Ekle
            </button>
            <button type="button" onClick={() => setAdding(false)}>
              Vazgeç
            </button>
          </div>
        </form>
      )}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Ad soyad</th>
              <th>E-posta</th>
              <th>Rol</th>
              <th>Unvan</th>
              <th>Durum</th>
              <th>Birincil varlık</th>
              <th>Açık devir</th>
              {isAdmin && <th>İşlem</th>}
            </tr>
          </thead>
          <tbody>
            {!data || data.length === 0 ? (
              <TableState cols={isAdmin ? 8 : 7} loading={loading} empty="Üye yok." />
            ) : (
              data.map((m) => (
                <tr key={m.id}>
                  <td>
                    {me.role !== "member" || m.user.id === me.user.id ? (
                      <Link href={`/members/${m.user.id}`}>{m.user.name}</Link>
                    ) : (
                      m.user.name
                    )}
                  </td>
                  <td className="mono">{m.user.email}</td>
                  <td>
                    {isAdmin && m.user.id !== me.user.id ? (
                      <select aria-label={`${m.user.name} rolü`} value={m.role} onChange={(e) => update(m.user.id, { role: e.target.value })}>
                        {Object.entries(ROLES).map(([k, v]) => (
                          <option key={k} value={k}>
                            {v}
                          </option>
                        ))}
                      </select>
                    ) : (
                      m.role_label
                    )}
                  </td>
                  <td>{m.title || "—"}</td>
                  <td>{m.active ? <span className="status ok">Aktif</span> : <span className="status neutral">Pasif</span>}</td>
                  <td className="num">{m.primary_asset_count}</td>
                  <td className="num">{m.open_handover_count}</td>
                  {isAdmin && (
                    <td className="actions">
                      {m.user.id !== me.user.id &&
                        (m.active ? (
                          <button
                            type="button"
                            className="danger"
                            onClick={() => confirm(`${m.user.name} pasifleştirilsin mi? Açık oturumları kapanır.`) && update(m.user.id, { active: false })}
                          >
                            Pasifleştir
                          </button>
                        ) : (
                          <button type="button" onClick={() => update(m.user.id, { active: true })}>
                            Etkinleştir
                          </button>
                        ))}
                    </td>
                  )}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
