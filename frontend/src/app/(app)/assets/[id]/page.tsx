"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ErrorNotice, ItemStatus, PageHead, RiskLevel } from "@/components/ui";
import { api, ApiError, useApi } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format";
import type { Asset, AuditEvent, UserRef } from "@/lib/types";

type Detail = Asset & {
  notes: string;
  ownership_history: { id: number; user: UserRef; kind: string; from: string; until: string | null; reason: string }[];
  handovers: {
    id: number;
    code: string;
    title: string;
    status: string;
    item_status: string;
    item_status_label: string;
    revision: number;
    from_user: UserRef;
    to_user: UserRef;
    visible: boolean;
  }[];
  audit: AuditEvent[];
  audit_visible: boolean;
  permissions: { edit: boolean; verify: boolean };
};

export default function AssetDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: a, error, reload } = useApi<Detail>(`/assets/${id}`);
  const [actionError, setActionError] = useState<ApiError | null>(null);

  async function verify() {
    try {
      await api(`/assets/${id}/verify`, { method: "POST" });
      setActionError(null);
      reload();
    } catch (e) {
      setActionError(e as ApiError);
    }
  }

  if (error) return <ErrorNotice error={error} />;
  if (!a) return <p className="muted">Yükleniyor…</p>;

  return (
    <>
      <PageHead title={a.name} subline={<span className="mono">{a.code}</span>}>
        {a.permissions.verify && (
          <button type="button" onClick={verify}>
            Bilgiler güncel, doğrula
          </button>
        )}
        {a.permissions.edit && (
          <Link className="button" href={`/assets/${a.id}/edit`}>
            Düzenle
          </Link>
        )}
      </PageHead>
      <ErrorNotice error={actionError} />
      <dl className="facts">
        <dt>Tür</dt>
        <dd>{a.kind_label}</dd>
        <dt>Platform</dt>
        <dd>{a.platform || "—"}</dd>
        <dt>Hesap adı veya adres</dt>
        <dd>{a.identifier || "—"}</dd>
        <dt>Proje</dt>
        <dd>
          <Link href={`/projects/${a.project.id}`}>{a.project.name}</Link>
        </dd>
        <dt>Giriş e-postası</dt>
        <dd className="mono">{a.account_email ?? "—"}</dd>
        <dt>Birincil sorumlu</dt>
        <dd>{a.primary_owner ? <Link href={`/members/${a.primary_owner.id}`}>{a.primary_owner.name}</Link> : "—"}</dd>
        <dt>İkinci sorumlu</dt>
        <dd>{a.secondary_owners.map((s) => s.name).join(", ") || "Yok"}</dd>
        <dt>Erişim düzeyi</dt>
        <dd>{a.privileged ? "Ayrıcalıklı (yönetici)" : "Standart"}</dd>
        <dt>Son doğrulama</dt>
        <dd className="num">{formatDate(a.last_verified_at)}</dd>
        <dt>Yenileme tarihi</dt>
        <dd className="num">{formatDate(a.renewal_date)}</dd>
        <dt>Notlar</dt>
        <dd>{a.notes || "—"}</dd>
      </dl>

      <h2>
        Risk: <RiskLevel risk={a.risk} />
      </h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Ölçüt</th>
              <th>Puan</th>
              <th>Bu varlıkta</th>
            </tr>
          </thead>
          <tbody>
            {a.risk.factors.map((f) => (
              <tr key={f.code}>
                <td>{f.label}</td>
                <td className="num">+{f.points}</td>
                <td>{f.applies ? "Var" : "Yok"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Sahiplik geçmişi</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Kişi</th>
              <th>Sorumluluk</th>
              <th>Başlangıç</th>
              <th>Bitiş</th>
              <th>Neden</th>
            </tr>
          </thead>
          <tbody>
            {a.ownership_history.map((o) => (
              <tr key={o.id}>
                <td>{o.user.name}</td>
                <td>{o.kind === "primary" ? "Birincil" : "İkinci"}</td>
                <td className="num">{formatDate(o.from)}</td>
                <td className="num">{o.until ? formatDate(o.until) : "Devam ediyor"}</td>
                <td>{o.reason || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>Devir geçmişi</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Paket</th>
              <th>Devreden → devralan</th>
              <th>Madde durumu</th>
              <th>Paket</th>
            </tr>
          </thead>
          <tbody>
            {a.handovers.length === 0 ? (
              <tr>
                <td colSpan={4} className="empty">
                  Bu varlık henüz devredilmedi.
                </td>
              </tr>
            ) : (
              a.handovers.map((h) => (
                <tr key={h.id}>
                  <td>
                    {h.visible ? <Link href={`/handovers/${h.id}`}>{h.code}</Link> : h.code} · {h.title}
                  </td>
                  <td>
                    {h.from_user.name} → {h.to_user.name}
                  </td>
                  <td>
                    <ItemStatus status={h.item_status} label={h.item_status_label} /> (rev. {h.revision})
                  </td>
                  <td>{h.status === "closed" ? "Kapalı" : "Açık"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {a.audit_visible && (
        <>
          <h2>Denetim kayıtları</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Zaman</th>
                  <th>Kişi</th>
                  <th>İşlem</th>
                  <th>Ayrıntı</th>
                </tr>
              </thead>
              <tbody>
                {a.audit.map((e) => (
                  <tr key={e.id}>
                    <td className="mono">{formatDateTime(e.at)}</td>
                    <td>{e.actor.name}</td>
                    <td>{e.action_label}</td>
                    <td>{e.detail || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
