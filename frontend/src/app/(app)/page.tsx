"use client";

import Link from "next/link";
import { ErrorNotice, HandoverStatus, PageHead, RiskLevel, TableState } from "@/components/ui";
import { useApi } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { ACTION_LABELS } from "@/lib/labels";
import type { Asset, HandoverSummary } from "@/lib/types";

type Dashboard = {
  counts: { assets: number; open_handovers: number; overdue_handovers: number; high_risk_assets: number };
  open_handovers: HandoverSummary[];
  my_queue: {
    handover: { id: number; code: string; title: string };
    item_id: number;
    label: string;
    status_label: string;
    actions: string[];
    due_date: string;
    overdue: boolean;
  }[];
  risky_assets: Asset[];
};

export default function OverviewPage() {
  const { data, error, loading, reload } = useApi<Dashboard>("/dashboard");

  return (
    <>
      <PageHead title="Genel bakış" />
      <ErrorNotice error={error} onRetry={reload} />
      <div className="figures">
        <div>
          <span className="muted">Varlık</span>
          <strong>{data?.counts.assets ?? "–"}</strong>
        </div>
        <div>
          <span className="muted">Açık devir</span>
          <strong>{data?.counts.open_handovers ?? "–"}</strong>
        </div>
        <div>
          <span className="muted">Gecikmiş devir</span>
          <strong>{data?.counts.overdue_handovers ?? "–"}</strong>
        </div>
        <div>
          <span className="muted">Yüksek riskli varlık</span>
          <strong>{data?.counts.high_risk_assets ?? "–"}</strong>
        </div>
      </div>

      {data && data.my_queue.length > 0 && (
        <>
          <h2>Bekleyen işlerim</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Paket</th>
                  <th>Madde</th>
                  <th>Durum</th>
                  <th>Yapılacak</th>
                  <th>Son tarih</th>
                </tr>
              </thead>
              <tbody>
                {data.my_queue.map((q) => (
                  <tr key={q.item_id}>
                    <td>
                      <Link href={`/handovers/${q.handover.id}`} className="mono">
                        {q.handover.code}
                      </Link>
                    </td>
                    <td>{q.label}</td>
                    <td>{q.status_label}</td>
                    <td>{q.actions.map((a) => ACTION_LABELS[a]).join(", ")}</td>
                    <td className={q.overdue ? "status danger" : "num"}>{formatDate(q.due_date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <h2>Devam eden paketler</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Paket</th>
              <th>Devreden → devralan</th>
              <th>Son tarih</th>
              <th>Durum</th>
              <th>Onaylanan</th>
            </tr>
          </thead>
          <tbody>
            {!data || data.open_handovers.length === 0 ? (
              <TableState cols={5} loading={loading} empty="Açık devir paketi yok." />
            ) : (
              data.open_handovers.map((h) => (
                <tr key={h.id}>
                  <td>
                    <Link href={`/handovers/${h.id}`}>
                      <span className="mono">{h.code}</span> · {h.title}
                    </Link>
                  </td>
                  <td>
                    {h.from_user.name} → {h.to_user.name}
                  </td>
                  <td className="num">{formatDate(h.due_date)}</td>
                  <td>
                    <HandoverStatus h={h} />
                  </td>
                  <td className="num">
                    {h.progress.approved}/{h.progress.total}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <h2>Yüksek riskli varlıklar</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Varlık</th>
              <th>Birincil sorumlu</th>
              <th>Risk</th>
              <th>Gerekçe</th>
            </tr>
          </thead>
          <tbody>
            {!data || data.risky_assets.length === 0 ? (
              <TableState cols={4} loading={loading} empty="Yüksek riskli varlık yok." />
            ) : (
              data.risky_assets.map((a) => (
                <tr key={a.id}>
                  <td>
                    <Link href={`/assets/${a.id}`}>{a.name}</Link>
                  </td>
                  <td>{a.primary_owner?.name ?? "—"}</td>
                  <td>
                    <RiskLevel risk={a.risk} />
                  </td>
                  <td>
                    {a.risk.factors
                      .filter((f) => f.applies)
                      .map((f) => `${f.label} (+${f.points})`)
                      .join(", ")}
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
