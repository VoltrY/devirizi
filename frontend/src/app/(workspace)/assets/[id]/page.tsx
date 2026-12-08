"use client";

import Link from "next/link";
import { use, useState } from "react";
import { ApiError, post, type AssetDetail } from "@/lib/api";
import { fmtDate, fmtDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { AssetForm } from "@/components/AssetForm";
import { AuditTimeline } from "@/components/AuditTimeline";
import { Alert, Button, Code, DL, Empty, ErrorState, HandoverStatusTag, ItemStatusTag, Panel, PersonLink, RiskBreakdown, SkeletonBlock, TableWrap } from "@/components/ui";

export default function AssetDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const me = useMe();
  const { data: a, error, reload } = useApi<AssetDetail>(`/assets/${id}`);
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: "ok" | "danger"; text: string } | null>(null);

  async function verify() {
    setBusy(true);
    setMsg(null);
    try {
      await post(`/assets/${id}/verify`);
      setMsg({ tone: "ok", text: "Sahiplik ve erişim bilgisi bugünün tarihiyle doğrulandı (insan beyanı)." });
      reload();
    } catch (e) {
      setMsg({ tone: "danger", text: e instanceof ApiError ? e.message : "Doğrulama kaydedilemedi." });
    } finally {
      setBusy(false);
    }
  }

  if (error)
    return (
      <>
        <PageHeader crumbs={[{ label: me.org.name }, { href: "/assets", label: "Dijital Varlıklar" }]} title="Varlık" />
        <Page>
          <Panel>
            <ErrorState error={error} onRetry={reload} />
          </Panel>
        </Page>
      </>
    );
  if (!a)
    return (
      <>
        <PageHeader crumbs={[{ label: me.org.name }, { href: "/assets", label: "Dijital Varlıklar" }]} title={<span className="skel inline-block h-5 w-64" />} />
        <Page>
          <Panel>
            <SkeletonBlock lines={6} />
          </Panel>
        </Page>
      </>
    );

  const current = a.ownership_history.filter((o) => !o.until);
  const past = a.ownership_history.filter((o) => o.until);

  return (
    <>
      <PageHeader
        crumbs={[{ label: me.org.name }, { href: "/assets", label: "Dijital Varlıklar" }, { label: a.code }]}
        title={a.name}
        meta={
          <>
            <Code>{a.code}</Code>
            <span>{a.kind_label}</span>
            {a.platform && <span>{a.platform}</span>}
            {a.privileged && <span>Ayrıcalıklı erişim</span>}
          </>
        }
        actions={
          <>
            {a.permissions.verify && (
              <Button onClick={verify} busy={busy}>
                Sahipliği doğrula
              </Button>
            )}
            {a.permissions.edit && (
              <Button variant="primary" onClick={() => setEditing(true)}>
                Düzenle
              </Button>
            )}
          </>
        }
      />
      <Page>
        {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}
        {a.active_handover && (
          <Alert tone={a.active_handover.overdue ? "danger" : "info"}>
            Bu varlık{" "}
            <Link href={`/handovers/${a.active_handover.id}`} className="font-medium underline">
              {a.active_handover.code}
            </Link>{" "}
            paketinde açık devirde. Madde durumu: {a.active_handover.item_status_label}.
            {a.active_handover.overdue && " Son tarih geçti."}
          </Alert>
        )}
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 space-y-4">
            <Panel title="Hesap bilgileri">
              <DL
                rows={[
                  ["Tanımlayıcı", a.identifier ? <span className="mono">{a.identifier}</span> : <span className="text-ink-3">—</span>],
                  ["Hesap e-postası", a.account_email ? <span className="mono">{a.account_email}</span> : <span className="text-ink-3">Tanımlı değil</span>],
                  ["Platform", a.platform || "—"],
                  ["Erişim düzeyi", a.privileged ? "Ayrıcalıklı (yönetici düzeyi)" : "Standart"],
                  ["Son doğrulama", <span key="v" className="mono">{fmtDate(a.last_verified_at)}</span>],
                  ["Notlar", a.notes ? <span className="whitespace-pre-line">{a.notes}</span> : <span className="text-ink-3">—</span>],
                  ["Kayıt", <span key="c" className="text-ink-2">Oluşturma <span className="mono">{fmtDateTime(a.created_at)}</span>, son güncelleme <span className="mono">{fmtDateTime(a.updated_at)}</span></span>],
                ]}
              />
              <p className="mt-3 border-t border-line pt-3 text-[12px] text-ink-2">Parola, API anahtarı ve erişim tokenı Devirİzi’de saklanmaz. Erişim, platformun kendi yönetim panelinden verilir ve kaldırılır.</p>
            </Panel>

            <Panel title="Bağlantılı projeler" flush>
              <ul className="divide-y divide-line">
                {a.projects.map((p) => (
                  <li key={p.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                    <Link href={`/projects/${p.id}`} className="link">
                      {p.name}
                    </Link>
                    <span className="flex items-center gap-3">
                      <span className="text-[12px] text-ink-2">{p.primary ? "Ana proje" : "Bağlantılı"}</span>
                      <Code>{p.code}</Code>
                    </span>
                  </li>
                ))}
              </ul>
            </Panel>

            <Panel title="Devir geçmişi" flush>
              {a.handovers.length === 0 ? (
                <Empty title="Bu varlık henüz bir devir paketine eklenmedi." />
              ) : (
                <TableWrap>
                  <table className="tbl">
                    <thead>
                      <tr>
                        <th>Paket</th>
                        <th className="hide-sm">Devreden → Devralan</th>
                        <th>Madde</th>
                        <th className="hide-sm">Tarih</th>
                        <th>Paket durumu</th>
                      </tr>
                    </thead>
                    <tbody>
                      {a.handovers.map((h) => (
                        <tr key={h.id}>
                          <td>
                            {h.visible ? (
                              <Link href={`/handovers/${h.id}`} className="link">
                                {h.title}
                              </Link>
                            ) : (
                              <span>{h.title}</span>
                            )}
                            <div>
                              <Code>{h.code}</Code>
                            </div>
                          </td>
                          <td className="hide-sm whitespace-nowrap">
                            <PersonLink user={h.from_user} /> <span className="text-ink-3">→</span> <PersonLink user={h.to_user} />
                          </td>
                          <td>
                            <ItemStatusTag status={h.item_status} label={h.item_status_label} />
                            {h.revision > 1 && <div className="text-[12px] text-ink-2">Revizyon {h.revision}</div>}
                          </td>
                          <td className="hide-sm mono whitespace-nowrap">{h.closed_at ? fmtDate(h.closed_at) : fmtDate(h.due_date)}</td>
                          <td>
                            <HandoverStatusTag status={h.status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </TableWrap>
              )}
            </Panel>

            <Panel title="Denetim kayıtları" flush>
              {a.audit_visible ? (
                a.audit.length === 0 ? (
                  <Empty title="Bu varlık için kayıtlı işlem yok." />
                ) : (
                  <AuditTimeline events={a.audit} />
                )
              ) : (
                <p className="px-4 py-4 text-ink-2">Denetim kayıtlarını yalnızca organizasyon yöneticisi ve denetçi görüntüleyebilir.</p>
              )}
            </Panel>
          </div>

          <div className="min-w-0 space-y-4">
            <Panel title="Risk puanı">
              <RiskBreakdown risk={a.risk} />
            </Panel>
            <Panel title="Mevcut sorumlular" flush>
              <ul className="divide-y divide-line">
                {current.length === 0 && <li className="px-4 py-3 text-ink-2">Tanımlı sorumlu yok.</li>}
                {current.map((o) => (
                  <li key={o.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                    <span>
                      <PersonLink user={o.user} />
                      <span className="block text-[12px] text-ink-2">{o.kind === "primary" ? "Birincil sorumlu" : "İkinci sorumlu"}</span>
                    </span>
                    <span className="mono text-ink-2">{fmtDate(o.from)}</span>
                  </li>
                ))}
              </ul>
            </Panel>
            <Panel title="Önceki sorumlular" flush>
              {past.length === 0 ? (
                <p className="px-4 py-3 text-ink-2">Kayıtlı önceki sorumlu yok.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {past.map((o) => (
                    <li key={o.id} className="px-4 py-2.5">
                      <div className="flex items-center justify-between gap-3">
                        <PersonLink user={o.user} muted />
                        <span className="text-[12px] text-ink-2">{o.kind === "primary" ? "Birincil" : "İkinci"}</span>
                      </div>
                      <div className="mono mt-0.5 text-ink-2">
                        {fmtDate(o.from)} – {fmtDate(o.until)}
                      </div>
                      {o.reason && (
                        <div className="text-[12px] text-ink-2">
                          {o.handover_id ? (
                            <Link href={`/handovers/${o.handover_id}`} className="link">
                              {o.reason}
                            </Link>
                          ) : (
                            o.reason
                          )}
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </div>
      </Page>
      {editing && (
        <AssetForm
          open
          asset={a}
          ownerOnly={!a.permissions.edit_all}
          onClose={() => setEditing(false)}
          onSaved={() => {
            setEditing(false);
            setMsg({ tone: "ok", text: "Varlık güncellendi." });
            reload();
          }}
        />
      )}
    </>
  );
}
