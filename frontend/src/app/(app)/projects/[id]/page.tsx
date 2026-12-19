"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { useMe } from "@/components/Shell";
import { ErrorNotice, HandoverStatus, PageHead, RiskLevel } from "@/components/ui";
import { api, ApiError, useApi } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { PHASES } from "@/lib/labels";
import type { Asset, HandoverSummary, Member, UserRef } from "@/lib/types";

type Entry = { id: number; kind: string; kind_label: string; title: string; body: string; url: string; due_date: string | null; done: boolean };
type Detail = {
  id: number;
  code: string;
  name: string;
  description: string;
  phase: string;
  phase_label: string;
  lead: UserRef | null;
  can_edit: boolean;
  entries: Entry[];
  assets: Asset[];
  handovers: HandoverSummary[];
};

const SECTIONS = [
  { kind: "task", title: "Açık işler", add: "İş ekle", empty: "Kayıtlı iş yok." },
  { kind: "decision", title: "Karar notları", add: "Karar ekle", empty: "Kayıtlı karar yok." },
  { kind: "deadline", title: "Kritik tarihler", add: "Tarih ekle", empty: "Kayıtlı tarih yok." },
  { kind: "link", title: "Doküman bağlantıları", add: "Bağlantı ekle", empty: "Kayıtlı bağlantı yok." },
];

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { me } = useMe();
  const { data: p, error, reload } = useApi<Detail>(`/projects/${id}`);
  const people = useApi<Member[]>("/directory").data ?? [];
  const [editing, setEditing] = useState(false);
  const [adding, setAdding] = useState<string | null>(null);
  const [actionError, setActionError] = useState<ApiError | null>(null);

  async function run(fn: () => Promise<unknown>) {
    try {
      await fn();
      setActionError(null);
      await reload();
      return true;
    } catch (e) {
      setActionError(e as ApiError);
      return false;
    }
  }

  async function saveProject(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const body: Record<string, unknown> = { name: f.get("name"), description: f.get("description"), phase: f.get("phase") };
    if (me.permissions.manage_inventory) body.lead_user_id = f.get("lead_user_id") ? Number(f.get("lead_user_id")) : null;
    if (await run(() => api(`/projects/${id}`, { method: "PATCH", body }))) setEditing(false);
  }

  async function addEntry(e: React.FormEvent<HTMLFormElement>, kind: string) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const body = {
      kind,
      title: f.get("title"),
      body: f.get("body") ?? "",
      url: f.get("url") ?? "",
      due_date: f.get("due_date") || null,
    };
    if (await run(() => api(`/projects/${id}/entries`, { method: "POST", body }))) setAdding(null);
  }

  if (error) return <ErrorNotice error={error} />;
  if (!p) return <p className="muted">Yükleniyor…</p>;

  return (
    <>
      <PageHead title={p.name} subline={<><span className="mono">{p.code}</span> · {p.phase_label}</>}>
        {p.can_edit && !editing && (
          <button type="button" onClick={() => setEditing(true)}>
            Düzenle
          </button>
        )}
      </PageHead>
      <ErrorNotice error={actionError} />

      {editing ? (
        <form className="form-panel stack" onSubmit={saveProject}>
          <label>
            Proje adı *
            <input name="name" required minLength={3} defaultValue={p.name} />
          </label>
          <div className="grid2">
            <label>
              Aşama
              <select name="phase" defaultValue={p.phase}>
                {Object.entries(PHASES).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            {me.permissions.manage_inventory && (
              <label>
                Sorumlu
                <select name="lead_user_id" defaultValue={p.lead?.id ?? ""}>
                  <option value="">Seçilmedi</option>
                  {people.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          <label>
            Açıklama
            <textarea name="description" defaultValue={p.description} />
          </label>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="primary" type="submit">
              Kaydet
            </button>
            <button type="button" onClick={() => setEditing(false)}>
              Vazgeç
            </button>
          </div>
        </form>
      ) : (
        <dl className="facts">
          <dt>Sorumlu</dt>
          <dd>{p.lead ? <Link href={`/members/${p.lead.id}`}>{p.lead.name}</Link> : "—"}</dd>
          <dt>Aşama</dt>
          <dd>{p.phase_label}</dd>
          <dt>Açıklama</dt>
          <dd>{p.description || "—"}</dd>
        </dl>
      )}

      {SECTIONS.map((s) => {
        const rows = p.entries.filter((e) => e.kind === s.kind);
        return (
          <section key={s.kind}>
            <h2>{s.title}</h2>
            <div className="table-wrap">
              <table>
                <tbody>
                  {rows.length === 0 && (
                    <tr>
                      <td className="empty">{s.empty}</td>
                    </tr>
                  )}
                  {rows.map((e) => (
                    <tr key={e.id}>
                      {s.kind === "task" && (
                        <td style={{ width: 32 }}>
                          <input
                            type="checkbox"
                            aria-label={`${e.title} tamamlandı`}
                            checked={e.done}
                            disabled={!p.can_edit}
                            onChange={() => run(() => api(`/projects/${id}/entries/${e.id}`, { method: "PATCH", body: { done: !e.done } }))}
                          />
                        </td>
                      )}
                      <td>
                        <span style={e.done ? { textDecoration: "line-through" } : undefined}>
                          {s.kind === "link" ? (
                            <a href={e.url} target="_blank" rel="noopener noreferrer">
                              {e.title}
                            </a>
                          ) : (
                            e.title
                          )}
                        </span>
                        {e.body && <div className="muted">{e.body}</div>}
                      </td>
                      {s.kind === "deadline" && <td className="num">{formatDate(e.due_date)}</td>}
                      {p.can_edit && (
                        <td className="actions" style={{ width: 1 }}>
                          <button
                            type="button"
                            className="danger"
                            onClick={() => confirm(`“${e.title}” silinsin mi?`) && run(() => api(`/projects/${id}/entries/${e.id}`, { method: "DELETE" }))}
                          >
                            Sil
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
              {p.can_edit &&
                (adding === s.kind ? (
                  <form className="inline-form" onSubmit={(e) => addEntry(e, s.kind)}>
                    <label>
                      Başlık *
                      <input name="title" required maxLength={200} autoFocus />
                    </label>
                    {s.kind === "link" && (
                      <label>
                        Adres *
                        <input name="url" type="url" required placeholder="https://" />
                      </label>
                    )}
                    {s.kind === "deadline" && (
                      <label>
                        Tarih *
                        <input name="due_date" type="date" required />
                      </label>
                    )}
                    {(s.kind === "task" || s.kind === "decision") && (
                      <label>
                        Açıklama
                        <textarea name="body" maxLength={2000} />
                      </label>
                    )}
                    <div className="row">
                      <button className="primary" type="submit">
                        Ekle
                      </button>
                      <button type="button" onClick={() => setAdding(null)}>
                        Vazgeç
                      </button>
                    </div>
                  </form>
                ) : (
                  <div className="inline-form">
                    <div className="row">
                      <button type="button" onClick={() => setAdding(s.kind)}>
                        {s.add}
                      </button>
                    </div>
                  </div>
                ))}
            </div>
          </section>
        );
      })}

      <h2>Varlıklar</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Varlık</th>
              <th>Tür</th>
              <th>Birincil sorumlu</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody>
            {p.assets.length === 0 ? (
              <tr>
                <td colSpan={4} className="empty">
                  Bu projeye bağlı varlık yok.
                </td>
              </tr>
            ) : (
              p.assets.map((a) => (
                <tr key={a.id}>
                  <td>
                    <Link href={`/assets/${a.id}`}>{a.name}</Link>
                  </td>
                  <td>{a.kind_label}</td>
                  <td>{a.primary_owner?.name ?? "—"}</td>
                  <td>
                    <RiskLevel risk={a.risk} />
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <h2>Devir paketleri</h2>
      <div className="table-wrap">
        <table>
          <tbody>
            {p.handovers.length === 0 ? (
              <tr>
                <td className="empty">Bu projeyle ilgili devir paketi yok.</td>
              </tr>
            ) : (
              p.handovers.map((h) => (
                <tr key={h.id}>
                  <td>
                    <Link href={`/handovers/${h.id}`}>
                      <span className="mono">{h.code}</span> · {h.title}
                    </Link>
                  </td>
                  <td>
                    {h.from_user.name} → {h.to_user.name}
                  </td>
                  <td>
                    <HandoverStatus h={h} />
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
