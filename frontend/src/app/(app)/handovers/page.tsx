"use client";

import Link from "next/link";
import { useState } from "react";
import { useMe } from "@/components/Shell";
import { ErrorNotice, HandoverStatus, PageHead, TableState } from "@/components/ui";
import { useApi } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { HandoverSummary } from "@/lib/types";

export default function HandoversPage() {
  const { me } = useMe();
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const { data, error, loading, reload } = useApi<HandoverSummary[]>(
    `/handovers?${new URLSearchParams({ status, q }).toString()}`,
  );
  return (
    <>
      <PageHead title="Devir paketleri">
        {me.permissions.manage_inventory && (
          <Link className="button primary" href="/handovers/new">
            Yeni devir paketi
          </Link>
        )}
      </PageHead>
      <div className="filters" role="search">
        <input type="search" aria-label="Paket ara" placeholder="Kod, başlık veya kişi" value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Durum" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">Tüm paketler</option>
          <option value="open">Açık</option>
          <option value="overdue">Gecikmiş</option>
          <option value="closed">Kapalı</option>
        </select>
      </div>
      <ErrorNotice error={error} onRetry={reload} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Kod</th>
              <th>Başlık</th>
              <th>Devreden</th>
              <th>Devralan</th>
              <th>Son tarih</th>
              <th>Durum</th>
              <th>Onaylanan</th>
            </tr>
          </thead>
          <tbody>
            {!data || data.length === 0 ? (
              <TableState cols={7} loading={loading} empty={status || q ? "Filtreye uyan paket yok." : "Henüz devir paketi yok."} />
            ) : (
              data.map((h) => (
                <tr key={h.id}>
                  <td className="mono">
                    <Link href={`/handovers/${h.id}`}>{h.code}</Link>
                  </td>
                  <td>{h.title}</td>
                  <td>{h.from_user.name}</td>
                  <td>{h.to_user.name}</td>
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
    </>
  );
}
