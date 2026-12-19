"use client";

import Link from "next/link";
import { useState } from "react";
import { ErrorNotice, PageHead, TableState } from "@/components/ui";
import { useApi } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { AuditEvent } from "@/lib/types";

type AuditPage = { total: number; items: AuditEvent[]; actions: Record<string, string>; actors: { id: number; name: string }[] };

export default function AuditPage() {
  const [filters, setFilters] = useState({ q: "", action: "", actor_id: "", outcome: "", date_from: "", date_to: "" });
  const [limit, setLimit] = useState(100);
  const query = new URLSearchParams({ ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v)), limit: String(limit) });
  const { data, error, loading, reload } = useApi<AuditPage>(`/audit?${query.toString()}`);
  const set = (key: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setFilters({ ...filters, [key]: e.target.value });

  return (
    <>
      <PageHead title="Denetim geçmişi" subline="Kayıtlar değiştirilemez ve silinemez." />
      <div className="filters" role="search">
        <input type="search" aria-label="Denetim kaydı ara" placeholder="Nesne, kişi veya ayrıntı" value={filters.q} onChange={set("q")} />
        <select aria-label="İşlem" value={filters.action} onChange={set("action")}>
          <option value="">Tüm işlemler</option>
          {data &&
            Object.entries(data.actions).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
        </select>
        <select aria-label="Kişi" value={filters.actor_id} onChange={set("actor_id")}>
          <option value="">Tüm kişiler</option>
          {data?.actors.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </select>
        <select aria-label="Sonuç" value={filters.outcome} onChange={set("outcome")}>
          <option value="">Tüm sonuçlar</option>
          <option value="success">Başarılı</option>
          <option value="blocked">Engellendi</option>
          <option value="denied">Reddedildi</option>
        </select>
        <label>
          <span className="hint">Başlangıç</span>
          <input type="date" value={filters.date_from} onChange={set("date_from")} />
        </label>
        <label>
          <span className="hint">Bitiş</span>
          <input type="date" value={filters.date_to} onChange={set("date_to")} />
        </label>
      </div>
      <ErrorNotice error={error} onRetry={reload} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Zaman</th>
              <th>Kişi</th>
              <th>İşlem</th>
              <th>Nesne</th>
              <th>Sonuç</th>
              <th>Ayrıntı</th>
            </tr>
          </thead>
          <tbody>
            {!data || data.items.length === 0 ? (
              <TableState cols={6} loading={loading} empty="Filtreye uyan kayıt yok." />
            ) : (
              data.items.map((e) => (
                <tr key={e.id}>
                  <td className="mono">{formatDateTime(e.at)}</td>
                  <td>{e.actor.name}</td>
                  <td>{e.action_label}</td>
                  <td>
                    {e.handover_id ? (
                      <Link href={`/handovers/${e.handover_id}`}>{e.target_label}</Link>
                    ) : e.asset_id ? (
                      <Link href={`/assets/${e.asset_id}`}>{e.target_label}</Link>
                    ) : (
                      e.target_label
                    )}
                  </td>
                  <td>
                    <span className={`status ${e.outcome === "success" ? "ok" : "danger"}`}>{e.outcome_label}</span>
                  </td>
                  <td>{e.detail || "—"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      {data && (
        <p className="muted" style={{ marginTop: 8 }}>
          {data.items.length} / {data.total} kayıt{" "}
          {data.items.length < data.total && (
            <button type="button" className="link" onClick={() => setLimit(limit + 100)}>
              Daha fazla göster
            </button>
          )}
        </p>
      )}
    </>
  );
}
