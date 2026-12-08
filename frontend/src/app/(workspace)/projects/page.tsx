"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { qs, type ProjectRow } from "@/lib/api";
import { useApi, useDebounced } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { ProjectForm } from "@/components/ProjectForm";
import { Button, Code, Empty, ErrorState, Panel, PersonLink, SearchInput, SkeletonRows, Status, TableWrap } from "@/components/ui";

export default function ProjectsPage() {
  const me = useMe();
  const router = useRouter();
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const [creating, setCreating] = useState(false);
  const { data, error, reload } = useApi<ProjectRow[]>(`/projects${qs({ q: dq.trim() })}`);

  return (
    <>
      <PageHeader
        crumbs={[{ label: me.org.name }, { label: "Projeler" }]}
        title="Projeler"
        meta={data ? <span className="num">{data.length} proje</span> : null}
        search={<SearchInput value={q} onChange={setQ} placeholder="Proje adı veya kodu ara" />}
        actions={me.permissions.manage_projects ? <Button variant="primary" onClick={() => setCreating(true)}>Yeni proje</Button> : undefined}
      />
      <Page>
        <Panel flush>
          {error ? (
            <ErrorState error={error} onRetry={reload} />
          ) : !data ? (
            <SkeletonRows rows={4} cols={5} />
          ) : data.length === 0 ? (
            <Empty title={dq ? "Aramaya uyan proje yok." : "Henüz proje yok."} action={me.permissions.manage_projects && !dq ? <Button onClick={() => setCreating(true)}>Yeni proje</Button> : undefined} />
          ) : (
            <TableWrap>
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Proje</th>
                    <th className="hide-sm">Açıklama</th>
                    <th className="hide-sm">Sorumlu</th>
                    <th className="text-right">Varlık</th>
                    <th className="text-right">Açık devir</th>
                    <th className="hide-sm">Durum</th>
                  </tr>
                </thead>
                <tbody>
                  {data.map((p) => (
                    <tr key={p.id} className="row-link" onClick={() => router.push(`/projects/${p.id}`)}>
                      <td className="min-w-[180px]">
                        <div className="font-medium">{p.name}</div>
                        <Code>{p.code}</Code>
                      </td>
                      <td className="hide-sm max-w-[380px] text-[12.5px] text-ink-2">{p.description}</td>
                      <td className="hide-sm whitespace-nowrap">
                        <PersonLink user={p.lead} />
                      </td>
                      <td className="num text-right">{p.asset_count}</td>
                      <td className="num text-right">{p.open_handover_count > 0 ? <span className="font-medium text-info">{p.open_handover_count}</span> : <span className="text-ink-3">0</span>}</td>
                      <td className="hide-sm">{p.status === "active" ? <Status tone="ok">Aktif</Status> : <Status tone="neutral">Arşivlendi</Status>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Panel>
      </Page>
      {creating && (
        <ProjectForm
          onClose={() => setCreating(false)}
          onSaved={(p) => {
            setCreating(false);
            router.push(`/projects/${p.id}`);
          }}
        />
      )}
    </>
  );
}
