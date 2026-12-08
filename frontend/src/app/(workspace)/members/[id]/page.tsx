"use client";

import Link from "next/link";
import { use, useState } from "react";
import type { MemberDetail } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { AssetTable, HandoverTable } from "@/components/tables";
import { Alert, Button, Code, DL, ErrorState, Panel, SkeletonBlock, Status } from "@/components/ui";
import { EditMembership } from "@/components/MemberDialogs";

export default function MemberDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const me = useMe();
  const { data, error, reload } = useApi<MemberDetail>(`/members/${id}`);
  const [editing, setEditing] = useState(false);
  const crumbs = [{ label: me.org.name }, { href: "/members", label: "Kurum ve Üyeler" }];

  if (error || !data)
    return (
      <>
        <PageHeader crumbs={crumbs} title={error ? "Üye" : <span className="skel inline-block h-5 w-48" />} />
        <Page>
          <Panel>{error ? <ErrorState error={error} onRetry={reload} /> : <SkeletonBlock lines={6} />}</Panel>
        </Page>
      </>
    );
  const m = data.membership;
  const primary = data.assets.filter((a) => a.ownership_kind === "primary");
  const secondary = data.assets.filter((a) => a.ownership_kind === "secondary");

  return (
    <>
      <PageHeader
        crumbs={[...crumbs, { label: m.user.name }]}
        title={m.user.name}
        meta={
          <>
            <span className="mono">{m.user.email}</span>
            <span>{m.role_label}</span>
            {m.title && <span>{m.title}</span>}
            {m.active ? <Status tone="ok">Aktif üye</Status> : <Status tone="danger" strong>Pasif üye</Status>}
          </>
        }
        actions={
          <>
            <Link href={`/assets?owner_id=${m.user.id}`} className="inline-flex h-8 items-center rounded-[6px] border border-line-strong bg-surface px-3 text-[13px] font-medium hover:bg-muted">
              Envanterde göster
            </Link>
            {me.permissions.manage_members && (
              <Button variant="primary" onClick={() => setEditing(true)}>
                Üyeliği düzenle
              </Button>
            )}
          </>
        }
      />
      <Page>
        {!m.active && <Alert tone="warn">Bu üyelik {fmtDate(m.deactivated_at)} tarihinde pasifleştirildi. Kişi kurum adına işlem yapamaz; sorumlu olduğu varlıklar devredilmeli.</Alert>}
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 space-y-4">
            <Panel title={`Birincil sorumlu olduğu varlıklar (${primary.length})`} flush>
              <AssetTable rows={primary} empty="Birincil sorumlu olduğu varlık yok." extra={{ head: "Başlangıç", cell: (a) => <Code>{fmtDate((a as (typeof primary)[number]).since)}</Code> }} />
            </Panel>
            {secondary.length > 0 && (
              <Panel title={`İkinci sorumlu olduğu varlıklar (${secondary.length})`} flush>
                <AssetTable rows={secondary} empty="" />
              </Panel>
            )}
            <Panel title="Devir paketleri" flush>
              <HandoverTable
                rows={data.handovers}
                empty="Taraf olduğu, görebildiğiniz bir devir paketi yok."
                extra={{ head: "Rolü", cell: (h) => <span className="text-[12.5px]">{(h as (typeof data.handovers)[number]).direction === "from" ? "Devreden" : "Devralan"}</span> }}
              />
            </Panel>
          </div>
          <div className="min-w-0 space-y-4">
            <Panel title="Üyelik">
              <DL
                rows={[
                  ["Rol", m.role_label],
                  ["Unvan", m.title || "—"],
                  ["Katılım", <span key="j" className="mono">{fmtDate(m.joined_at)}</span>],
                  ["Durum", m.active ? "Aktif" : `Pasif (${fmtDate(m.deactivated_at)} tarihinden beri)`],
                ]}
              />
            </Panel>
            <Panel title="Projeler" flush>
              {data.projects.length === 0 ? (
                <p className="px-4 py-3 text-ink-2">İlişkili proje yok.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {data.projects.map((p) => (
                    <li key={p.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                      <span className="min-w-0">
                        <Link href={`/projects/${p.id}`} className="link">
                          {p.name}
                        </Link>
                        <span className="block text-[12px] text-ink-2">{p.is_lead ? "Proje sorumlusu" : "Varlık sorumlusu"}</span>
                      </span>
                      <span className="num text-[12px] text-ink-2">{p.asset_count} varlık</span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
            <Panel title="Geçmiş sorumluluklar" flush>
              {data.past_ownerships.length === 0 ? (
                <p className="px-4 py-3 text-ink-2">Kayıtlı geçmiş sorumluluk yok.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {data.past_ownerships.map((o, i) => (
                    <li key={i} className="px-4 py-2.5">
                      <Link href={`/assets/${o.asset.id}`} className="link">
                        {o.asset.name}
                      </Link>
                      <div className="text-[12.5px] text-ink-2">
                        <span className="mono">
                          {fmtDate(o.from)} – {fmtDate(o.until)}
                        </span>
                        , {o.kind === "primary" ? "birincil sorumlu" : "ikinci sorumlu"}
                      </div>
                      {o.reason && <div className="text-[12px] text-ink-2">{o.reason}</div>}
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </div>
      </Page>
      {editing && (
        <EditMembership
          m={m}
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
