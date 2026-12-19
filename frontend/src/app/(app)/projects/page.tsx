"use client";

import Link from "next/link";
import { useMe } from "@/components/Shell";
import { ErrorNotice, PageHead, TableState } from "@/components/ui";
import { useApi } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { UserRef } from "@/lib/types";

type ProjectRow = {
  id: number;
  code: string;
  name: string;
  phase_label: string;
  lead: UserRef | null;
  asset_count: number;
  open_handover_count: number;
  open_task_count: number;
  next_deadline: string | null;
};

export default function ProjectsPage() {
  const { me } = useMe();
  const { data, error, loading, reload } = useApi<ProjectRow[]>("/projects");
  return (
    <>
      <PageHead title="Projeler">
        {me.permissions.manage_inventory && (
          <Link className="button primary" href="/projects/new">
            Yeni proje
          </Link>
        )}
      </PageHead>
      <ErrorNotice error={error} onRetry={reload} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Kod</th>
              <th>Proje</th>
              <th>Aşama</th>
              <th>Sorumlu</th>
              <th>Açık iş</th>
              <th>Yaklaşan tarih</th>
              <th>Varlık</th>
              <th>Açık devir</th>
            </tr>
          </thead>
          <tbody>
            {!data || data.length === 0 ? (
              <TableState cols={8} loading={loading} empty="Henüz proje yok." />
            ) : (
              data.map((p) => (
                <tr key={p.id}>
                  <td className="mono">{p.code}</td>
                  <td>
                    <Link href={`/projects/${p.id}`}>{p.name}</Link>
                  </td>
                  <td>{p.phase_label}</td>
                  <td>{p.lead?.name ?? "—"}</td>
                  <td className="num">{p.open_task_count}</td>
                  <td className="num">{formatDate(p.next_deadline)}</td>
                  <td className="num">{p.asset_count}</td>
                  <td className="num">{p.open_handover_count}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
