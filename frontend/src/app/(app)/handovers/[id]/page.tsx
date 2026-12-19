"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Fragment, useState } from "react";
import { ErrorNotice, HandoverStatus, ItemStatus, PageHead, RiskLevel } from "@/components/ui";
import { api, ApiError, type Blocker, useApi } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format";
import { ACTION_LABELS } from "@/lib/labels";
import type { Asset, AuditEvent, HandoverSummary, UserRef } from "@/lib/types";

type Check = { kind: string; label: string; done: boolean; actor: UserRef | null; at: string | null; note: string };
type SnapshotEntry = { kind: string; kind_label: string; title: string; body: string; url: string; due_date: string | null; done: boolean };
type Item = {
  id: number;
  type: "asset" | "project";
  label: string;
  status: string;
  status_label: string;
  revision: number;
  requires_auditor: boolean;
  requires_auditor_reason: string;
  asset: Asset | null;
  project: { id: number; code: string; name: string; lead: UserRef | null } | null;
  snapshot: { phase_label: string; lead: string | null; entries: SnapshotEntry[] } | null;
  checks: Check[];
  open_objection: { note: string; actor: UserRef; created_at: string } | null;
  allowed_actions: string[];
};
type Detail = HandoverSummary & {
  description: string;
  created_by: UserRef;
  closed_by: UserRef | null;
  items: Item[];
  blockers: Blocker[];
  timeline: AuditEvent[];
  can_close: boolean;
  can_report: boolean;
};

const CHECK_COLUMNS = [
  { kind: "delivery", title: "Teslim" },
  { kind: "acceptance", title: "Devralan doğrulaması" },
  { kind: "it_removal", title: "BT (manuel beyan)" },
  { kind: "auditor", title: "Denetçi" },
];

function CheckCell({ item, kind }: { item: Item; kind: string }) {
  const c = item.checks.find((x) => x.kind === kind);
  if (!c) return <span className="muted">Gerekmiyor</span>;
  if (!c.done) return <span className="status warn">Bekleniyor</span>;
  return (
    <>
      {c.actor?.name}
      <div className="mono muted">{formatDateTime(c.at)}</div>
    </>
  );
}

export default function HandoverDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: h, error, setData } = useApi<Detail>(`/handovers/${id}`);
  const [active, setActive] = useState<{ itemId: number; action: string } | null>(null);
  const [actionError, setActionError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  async function submitAction(e: React.FormEvent<HTMLFormElement>, item: Item, action: string) {
    e.preventDefault();
    const note = String(new FormData(e.currentTarget).get("note") ?? "");
    setBusy(true);
    try {
      setData(await api<Detail>(`/handovers/${id}/items/${item.id}/actions`, { method: "POST", body: { action, note } }));
      setActive(null);
      setActionError(null);
    } catch (err) {
      setActionError(err as ApiError);
    } finally {
      setBusy(false);
    }
  }

  async function closeHandover() {
    if (!h || !confirm(`${h.code} kapatılsın mı? Varlıkların birincil sorumluluğu ${h.to_user.name} kişisine aktarılacak.`)) return;
    setBusy(true);
    try {
      setData(await api<Detail>(`/handovers/${id}/close`, { method: "POST" }));
      setActionError(null);
    } catch (err) {
      setActionError(err as ApiError);
    } finally {
      setBusy(false);
    }
  }

  if (error) return <ErrorNotice error={error} />;
  if (!h) return <p className="muted">Yükleniyor…</p>;

  const noteLabel = (item: Item, action: string) => {
    if (action === "missing") return "Eksik gerekçesi *";
    if (action === "deliver" && item.status === "missing") return "Düzeltme açıklaması *";
    return "Not";
  };
  const noteRequired = (item: Item, action: string) => action === "missing" || (action === "deliver" && item.status === "missing");

  return (
    <>
      <PageHead
        title={
          <>
            <span className="mono">{h.code}</span> · {h.title}
          </>
        }
        subline={
          <>
            {h.from_user.name} → {h.to_user.name} · Son tarih {formatDate(h.due_date)} · <HandoverStatus h={h} />
          </>
        }
      >
        {h.can_report && (
          <a className="button" href={`/api/handovers/${h.id}/report`}>
            PDF raporu
          </a>
        )}
        {h.can_close && (
          <button type="button" className="primary" onClick={closeHandover} disabled={busy || h.blockers.length > 0}>
            Paketi kapat
          </button>
        )}
      </PageHead>
      {h.description && <p>{h.description}</p>}

      {h.status === "open" && h.blockers.length > 0 && (
        <div className="notice warn">
          <strong>Kapatılamaz.</strong> Eksik kontroller:
          <ul className="blockers">
            {h.blockers.map((b, i) => (
              <li key={i}>
                {b.asset ? `${b.asset}: ` : ""}
                {b.message}
              </li>
            ))}
          </ul>
        </div>
      )}
      {h.status === "closed" && (
        <div className="notice">
          {formatDateTime(h.closed_at)} tarihinde {h.closed_by?.name} kapattı. Sorumluluklar {h.to_user.name} kişisine aktarıldı.
        </div>
      )}
      <ErrorNotice error={actionError} />

      <h2>Maddeler</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Madde</th>
              <th>Durum</th>
              <th>Rev.</th>
              {CHECK_COLUMNS.map((c) => (
                <th key={c.kind}>{c.title}</th>
              ))}
              <th>İşlem</th>
            </tr>
          </thead>
          <tbody>
            {h.items.map((item) => (
              <Fragment key={item.id}>
                <tr>
                  <td>
                    {item.asset ? (
                      <>
                        <Link href={`/assets/${item.asset.id}`}>{item.asset.name}</Link>
                        <div className="muted">
                          {item.asset.kind_label} · <RiskLevel risk={item.asset.risk} />
                        </div>
                      </>
                    ) : (
                      <>
                        <Link href={`/projects/${item.project!.id}`}>{item.project!.name}</Link>
                        <div className="muted">Proje bilgisi</div>
                      </>
                    )}
                    {item.open_objection && (
                      <div className="item-note status danger" style={{ whiteSpace: "normal" }}>
                        Eksik: {item.open_objection.note}
                      </div>
                    )}
                    {item.requires_auditor && (
                      <div className="item-note muted">Denetçi onayı zorunlu: {item.requires_auditor_reason}</div>
                    )}
                    {item.snapshot && (
                      <details className="item-note">
                        <summary>Teslim edilen proje bilgisi</summary>
                        <p className="muted">
                          Aşama: {item.snapshot.phase_label} · Sorumlu: {item.snapshot.lead ?? "—"}
                        </p>
                        <ul>
                          {item.snapshot.entries.map((e, i) => (
                            <li key={i}>
                              {e.kind_label}: {e.title}
                              {e.due_date ? ` (${formatDate(e.due_date)})` : ""}
                              {e.kind === "task" && e.done ? " (tamamlandı)" : ""}
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}
                  </td>
                  <td>
                    <ItemStatus status={item.status} label={item.status_label} />
                  </td>
                  <td className="num">{item.revision}</td>
                  {CHECK_COLUMNS.map((c) => (
                    <td key={c.kind}>
                      <CheckCell item={item} kind={c.kind} />
                    </td>
                  ))}
                  <td>
                    <div className="stack" style={{ gap: 6 }}>
                      {item.allowed_actions.map((a) => (
                        <button
                          key={a}
                          type="button"
                          className={a === "missing" ? "danger" : undefined}
                          aria-expanded={active?.itemId === item.id && active.action === a}
                          onClick={() => setActive({ itemId: item.id, action: a })}
                        >
                          {a === "deliver" && item.status === "missing" ? "Düzeltip yeniden teslim et" : ACTION_LABELS[a]}
                        </button>
                      ))}
                      {item.allowed_actions.length === 0 && <span className="muted">—</span>}
                    </div>
                  </td>
                </tr>
                {active?.itemId === item.id && (
                  <tr>
                    <td colSpan={8} style={{ padding: 0 }}>
                      <form className="inline-form" onSubmit={(e) => submitAction(e, item, active.action)}>
                        <strong>
                          {item.label}: {ACTION_LABELS[active.action]}
                        </strong>
                        {active.action === "it_removal" && (
                          <p className="muted">
                            Bu onay, eski sorumlunun erişimini platformun kendi panelinden kaldırdığınızın beyanıdır. Devirİzi dış
                            platformda işlem yapmaz ve bunu doğrulamaz.
                          </p>
                        )}
                        <label>
                          {noteLabel(item, active.action)}
                          <textarea name="note" required={noteRequired(item, active.action)} minLength={noteRequired(item, active.action) ? 5 : undefined} maxLength={1000} autoFocus />
                        </label>
                        <div className="row">
                          <button type="submit" className="primary" disabled={busy}>
                            Onayla
                          </button>
                          <button type="button" onClick={() => setActive(null)}>
                            Vazgeç
                          </button>
                        </div>
                      </form>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted" style={{ marginTop: 8 }}>
        BT onayı insan beyanıdır. Devirİzi üçüncü taraf hesaplarda erişim kaldırmaz.
      </p>

      <h2>Geçmiş</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Zaman</th>
              <th>Kişi</th>
              <th>İşlem</th>
              <th>Madde</th>
              <th>Ayrıntı</th>
            </tr>
          </thead>
          <tbody>
            {h.timeline.map((e) => (
              <tr key={e.id}>
                <td className="mono">{formatDateTime(e.at)}</td>
                <td>{e.actor.name}</td>
                <td>
                  {e.action_label}
                  {e.outcome !== "success" && <span className="status danger"> {e.outcome_label}</span>}
                </td>
                <td>{e.target_label.split(" · ").slice(1).join(" · ")}</td>
                <td>{e.detail || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
