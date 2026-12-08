"use client";

import Link from "next/link";
import { use, useState } from "react";
import type { ProjectDetail } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { ProjectForm } from "@/components/ProjectForm";
import { AssetTable, HandoverTable } from "@/components/tables";
import { Button, Code, ErrorState, Panel, PersonLink, SkeletonBlock, Status } from "@/components/ui";

export default function ProjectDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const me = useMe();
  const { data: p, error, reload } = useApi<ProjectDetail>(`/projects/${id}`);
  const [editing, setEditing] = useState(false);
  const crumbs = [{ label: me.org.name }, { href: "/projects", label: "Projeler" }];

  if (error || !p)
    return (
      <>
        <PageHeader crumbs={crumbs} title={error ? "Proje" : <span className="skel inline-block h-5 w-56" />} />
        <Page>
          <Panel>{error ? <ErrorState error={error} onRetry={reload} /> : <SkeletonBlock lines={6} />}</Panel>
        </Page>
      </>
    );

  return (
    <>
      <PageHeader
        crumbs={[...crumbs, { label: p.code }]}
        title={p.name}
        meta={
          <>
            <Code>{p.code}</Code>
            {p.status === "active" ? <Status tone="ok">Aktif</Status> : <Status tone="neutral">Arşivlendi</Status>}
            <span>
              Sorumlu: <PersonLink user={p.lead} />
            </span>
          </>
        }
        actions={
          <>
            <Link href={`/assets?project_id=${p.id}`} className="inline-flex h-8 items-center rounded-[6px] border border-line-strong bg-surface px-3 text-[13px] font-medium hover:bg-muted">
              Envanterde göster
            </Link>
            {me.permissions.manage_projects && (
              <Button variant="primary" onClick={() => setEditing(true)}>
                Düzenle
              </Button>
            )}
          </>
        }
      />
      <Page>
        {p.description && <p className="max-w-3xl text-ink-2">{p.description}</p>}
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 space-y-4">
            <Panel title={`Projenin varlıkları (${p.assets.length})`} flush>
              <AssetTable rows={p.assets} empty="Bu projeye ana proje olarak bağlı varlık yok." />
            </Panel>
            {p.linked_assets.length > 0 && (
              <Panel title={`Başka projeden kullanılan varlıklar (${p.linked_assets.length})`} flush>
                <AssetTable rows={p.linked_assets} empty="" extra={{ head: "Ana proje", cell: (a) => <Link className="link text-[12.5px]" href={`/projects/${a.project.id}`}>{a.project.name}</Link> }} />
              </Panel>
            )}
            <Panel title="İlgili devir paketleri" flush>
              <HandoverTable rows={p.handovers} empty="Bu projenin varlıklarını içeren devir paketi yok." />
            </Panel>
          </div>
          <div className="min-w-0">
            <Panel title="Sorumlu kişiler" flush>
              {p.people.length === 0 ? (
                <p className="px-4 py-3 text-ink-2">Sorumlu tanımlı değil.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {p.people.map((u) => (
                    <li key={u.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                      <PersonLink user={u} />
                      <span className="num text-right text-[12px] text-ink-2">
                        {u.primary > 0 && <span className="block">{u.primary} birincil</span>}
                        {u.secondary > 0 && <span className="block">{u.secondary} ikinci</span>}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </div>
      </Page>
      {editing && (
        <ProjectForm
          project={p}
          onClose={() => setEditing(false)}
          onSaved={() => {
            setEditing(false);
            reload();
          }}
        />
      )}
    </>
  );
}
