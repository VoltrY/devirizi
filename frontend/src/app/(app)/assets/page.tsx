"use client";

import Link from "next/link";
import { useState } from "react";
import { useMe } from "@/components/Shell";
import { ErrorNotice, PageHead, RiskLevel, TableState } from "@/components/ui";
import { useApi } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { KINDS } from "@/lib/labels";
import type { Asset, Member } from "@/lib/types";

type Filters = { q: string; kind: string; project_id: string; owner_id: string; risk: string };
const EMPTY: Filters = { q: "", kind: "", project_id: "", owner_id: "", risk: "" };

export default function AssetsPage() {
  const { me } = useMe();
  const [filters, setFilters] = useState<Filters>(EMPTY);
  const query = new URLSearchParams(Object.entries(filters).filter(([, v]) => v)).toString();
  const { data, error, loading, reload } = useApi<{ items: Asset[]; total: number }>(`/assets?${query}`);
  const projects = useApi<{ id: number; code: string; name: string }[]>("/projects").data ?? [];
  const people = useApi<Member[]>("/directory").data ?? [];
  const set = (key: keyof Filters) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setFilters({ ...filters, [key]: e.target.value });

  return (
    <>
      <PageHead title="Dijital varlıklar">
        {me.permissions.manage_inventory && (
          <Link className="button primary" href="/assets/new">
            Yeni varlık
          </Link>
        )}
      </PageHead>
      <div className="filters" role="search">
        <input type="search" aria-label="Varlık ara" placeholder="Ad, kod, platform veya e-posta" value={filters.q} onChange={set("q")} />
        <select aria-label="Tür" value={filters.kind} onChange={set("kind")}>
          <option value="">Tüm türler</option>
          {Object.entries(KINDS).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <select aria-label="Proje" value={filters.project_id} onChange={set("project_id")}>
          <option value="">Tüm projeler</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <select aria-label="Sorumlu" value={filters.owner_id} onChange={set("owner_id")}>
          <option value="">Tüm sorumlular</option>
          {people.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <select aria-label="Risk" value={filters.risk} onChange={set("risk")}>
          <option value="">Tüm risk düzeyleri</option>
          <option value="high">Yüksek</option>
          <option value="medium">Orta</option>
          <option value="low">Düşük</option>
        </select>
        {query && (
          <button type="button" onClick={() => setFilters(EMPTY)}>
            Filtreyi temizle
          </button>
        )}
      </div>
      <ErrorNotice error={error} onRetry={reload} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Kod</th>
              <th>Varlık</th>
              <th>Tür</th>
              <th>Proje</th>
              <th>Birincil sorumlu</th>
              <th>İkinci sorumlu</th>
              <th>Son doğrulama</th>
              <th>Risk</th>
              <th>Açık devir</th>
            </tr>
          </thead>
          <tbody>
            {!data || data.items.length === 0 ? (
              <TableState cols={9} loading={loading} empty={query ? "Filtreye uyan varlık yok." : "Henüz varlık yok."} />
            ) : (
              data.items.map((a) => (
                <tr key={a.id}>
                  <td className="mono">{a.code}</td>
                  <td>
                    <Link href={`/assets/${a.id}`}>{a.name}</Link>
                  </td>
                  <td>{a.kind_label}</td>
                  <td>{a.project.name}</td>
                  <td>{a.primary_owner?.name ?? "—"}</td>
                  <td>{a.secondary_owners.map((s) => s.name).join(", ") || "—"}</td>
                  <td className="num">{formatDate(a.last_verified_at)}</td>
                  <td>
                    <RiskLevel risk={a.risk} />
                  </td>
                  <td>
                    {a.active_handover ? (
                      <Link href={`/handovers/${a.active_handover.id}`} className="mono">
                        {a.active_handover.code}
                      </Link>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      {data && <p className="muted" style={{ marginTop: 8 }}>{data.total} varlık</p>}
    </>
  );
}
