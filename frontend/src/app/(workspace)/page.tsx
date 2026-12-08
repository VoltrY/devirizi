"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import type { Dashboard } from "@/lib/api";
import { ACTION_SHORT, fmtDate, relDue } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { ButtonLink, Code, Empty, ErrorState, HandoverStatusTag, Panel, PersonLink, Progress, RiskTag, SkeletonBlock, SkeletonRows, TableWrap, cx } from "@/components/ui";

function Stat({ label, value, href, tone }: { label: string; value: number; href: string; tone?: "danger" }) {
  return (
    <Link href={href} className="group flex flex-col gap-1 px-4 py-3 hover:bg-muted">
      <span className="text-[12px] text-ink-2">{label}</span>
      <span className={cx("num text-[24px] font-semibold leading-7", tone === "danger" && value > 0 ? "text-danger" : "text-ink")}>{value}</span>
    </Link>
  );
}

export default function OverviewPage() {
  const me = useMe();
  const router = useRouter();
  const { data, error, loading, reload } = useApi<Dashboard>("/dashboard");

  return (
    <>
      <PageHeader
        crumbs={[{ label: me.org.name }, { label: "Genel Bakış" }]}
        title="Genel Bakış"
        meta={<span>{data ? `${fmtDate(data.today)} itibarıyla kurum durumu` : "Kurum durumu"}</span>}
        actions={me.permissions.create_handover ? <ButtonLink href="/handovers/new" variant="primary">Yeni devir</ButtonLink> : undefined}
      />
      <Page>
        {error ? (
          <Panel>
            <ErrorState error={error} onRetry={reload} />
          </Panel>
        ) : (
          <>
            <section className="grid grid-cols-2 gap-px overflow-hidden rounded-[8px] border border-line bg-line md:grid-cols-4 [&>*]:bg-surface">
              {loading && !data ? (
                Array.from({ length: 4 }).map((_, i) => (
                  <div key={i} className="space-y-2 px-4 py-4">
                    <div className="skel w-1/2" />
                    <div className="skel h-5 w-1/4" />
                  </div>
                ))
              ) : data ? (
                <>
                  <Stat label="Toplam dijital varlık" value={data.counts.assets} href="/assets" />
                  <Stat label="Açık devir paketi" value={data.counts.open_handovers} href="/handovers?status=open" />
                  <Stat label="Gecikmiş devir" value={data.counts.overdue_handovers} href="/handovers?status=overdue" tone="danger" />
                  <Stat label="Yüksek riskli varlık" value={data.counts.high_risk_assets} href="/assets?risk=high" tone="danger" />
                </>
              ) : null}
            </section>

            <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
              <div className="min-w-0 space-y-4">
                <Panel title="Devam eden devirler" actions={<Link href="/handovers" className="text-[12.5px] text-ink-2 hover:text-ink">Tümü</Link>} flush>
                  {!data ? (
                    <SkeletonRows rows={2} cols={5} />
                  ) : data.open_handovers.length === 0 ? (
                    <Empty title="Açık devir paketi yok." action={me.permissions.create_handover ? <ButtonLink href="/handovers/new">Yeni devir</ButtonLink> : undefined} />
                  ) : (
                    <TableWrap>
                      <table className="tbl">
                        <thead>
                          <tr>
                            <th>Paket</th>
                            <th className="hide-sm">Devreden → Devralan</th>
                            <th>Onaylanan madde</th>
                            <th className="hide-sm">Son tarih</th>
                            <th>Durum</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.open_handovers.map((h) => (
                            <tr key={h.id} className="row-link" onClick={() => router.push(`/handovers/${h.id}`)}>
                              <td>
                                <div className="font-medium">{h.title}</div>
                                <Code>{h.code}</Code>
                              </td>
                              <td className="hide-sm whitespace-nowrap">
                                <PersonLink user={h.from_user} /> <span className="text-ink-3">→</span> <PersonLink user={h.to_user} />
                              </td>
                              <td>
                                <Progress done={h.progress.approved} total={h.progress.total} />
                                {h.counts.missing > 0 && <div className="text-[12px] text-danger">{h.counts.missing} maddede eksik</div>}
                              </td>
                              <td className="hide-sm whitespace-nowrap">
                                <span className="mono">{fmtDate(h.due_date)}</span>
                                <div className={cx("text-[12px]", h.overdue ? "text-danger" : "text-ink-2")}>{relDue(h.due_date, data.today)}</div>
                              </td>
                              <td>
                                <HandoverStatusTag status={h.status} overdue={h.overdue} />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </TableWrap>
                  )}
                </Panel>

                <Panel title="Dikkat gerektiren varlıklar" actions={<Link href="/assets?risk=high" className="text-[12.5px] text-ink-2 hover:text-ink">Yüksek riskliler</Link>} flush>
                  {!data ? (
                    <SkeletonRows rows={4} cols={4} />
                  ) : data.attention_assets.length === 0 ? (
                    <Empty title="Yüksek riskli veya sorumlusu pasif varlık yok." />
                  ) : (
                    <TableWrap>
                      <table className="tbl">
                        <thead>
                          <tr>
                            <th>Varlık</th>
                            <th className="hide-sm">Birincil sorumlu</th>
                            <th>Risk</th>
                            <th className="hide-sm">Neden</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.attention_assets.map((a) => (
                            <tr key={a.id} className="row-link" onClick={() => router.push(`/assets/${a.id}`)}>
                              <td>
                                <div className="font-medium">{a.name}</div>
                                <Code>{a.code}</Code>
                              </td>
                              <td className="hide-sm">
                                <PersonLink user={a.primary_owner} />
                              </td>
                              <td>
                                <RiskTag risk={a.risk} />
                              </td>
                              <td className="hide-sm text-[12.5px] text-ink-2">
                                {a.risk.factors
                                  .filter((f) => f.applies)
                                  .map((f) => f.label)
                                  .join(" · ")}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </TableWrap>
                  )}
                </Panel>
              </div>

              <div className="min-w-0 space-y-4">
                <Panel title="Sıranızdaki işlemler" flush>
                  {!data ? (
                    <SkeletonBlock lines={3} />
                  ) : data.my_queue.length === 0 ? (
                    <p className="px-4 py-4 text-ink-2">Şu an sizden beklenen bir kontrol yok.</p>
                  ) : (
                    <ul className="divide-y divide-line">
                      {data.my_queue.map((q) => (
                        <li key={`${q.handover.id}-${q.item_id}`}>
                          <Link href={`/handovers/${q.handover.id}#item-${q.item_id}`} className="block px-4 py-2.5 hover:bg-muted">
                            <div className="flex items-baseline justify-between gap-2">
                              <span className="font-medium">{q.asset.name}</span>
                              <Code>{q.handover.code}</Code>
                            </div>
                            <div className="mt-0.5 text-[12.5px] text-ink-2">
                              Beklenen: {q.actions.map((a) => ACTION_SHORT[a]).join(", ")}
                              {q.overdue && <span className="text-danger"> · son tarih geçti</span>}
                            </div>
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </Panel>

                {data && data.waiting_approvals.length > 0 && (
                  <Panel title="Bekleyen onaylar" flush>
                    <ul className="divide-y divide-line">
                      {data.waiting_approvals.map((w, i) => (
                        <li key={i}>
                          <Link href={`/handovers/${w.handover.id}`} className="block px-4 py-2.5 hover:bg-muted">
                            <div className="flex items-baseline justify-between gap-2">
                              <span className="font-medium">{w.asset.name}</span>
                              <Code>{w.handover.code}</Code>
                            </div>
                            <div className="mt-0.5 text-[12.5px] text-warn">{w.waiting_for.join(", ")} bekleniyor</div>
                          </Link>
                        </li>
                      ))}
                    </ul>
                  </Panel>
                )}

                <Panel title="Yaklaşan son tarihler" flush>
                  {!data ? (
                    <SkeletonBlock lines={2} />
                  ) : data.upcoming.length === 0 ? (
                    <p className="px-4 py-4 text-ink-2">Önümüzdeki 14 gün içinde son tarihi olan paket yok.</p>
                  ) : (
                    <ul className="divide-y divide-line">
                      {data.upcoming.map((h) => (
                        <li key={h.id}>
                          <Link href={`/handovers/${h.id}`} className="flex items-center justify-between gap-3 px-4 py-2.5 hover:bg-muted">
                            <span className="min-w-0">
                              <span className="block truncate font-medium">{h.title}</span>
                              <Code>{h.code}</Code>
                            </span>
                            <span className="shrink-0 text-right">
                              <span className="mono block">{fmtDate(h.due_date)}</span>
                              <span className="text-[12px] text-warn">{relDue(h.due_date, data.today)}</span>
                            </span>
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </Panel>

                {data && (
                  <Panel title="Risk dağılımı">
                    <div className="flex h-2 overflow-hidden rounded-full bg-line" aria-hidden="true">
                      <span className="bg-ok" style={{ width: `${(data.risk_distribution.low / Math.max(1, data.counts.assets)) * 100}%` }} />
                      <span className="bg-warn" style={{ width: `${(data.risk_distribution.medium / Math.max(1, data.counts.assets)) * 100}%` }} />
                      <span className="bg-danger" style={{ width: `${(data.risk_distribution.high / Math.max(1, data.counts.assets)) * 100}%` }} />
                    </div>
                    <div className="mt-3 grid grid-cols-3 text-[12.5px]">
                      {(
                        [
                          ["low", "Düşük", "text-ok"],
                          ["medium", "Orta", "text-warn"],
                          ["high", "Yüksek", "text-danger"],
                        ] as const
                      ).map(([k, l, c]) => (
                        <Link key={k} href={`/assets?risk=${k}`} className="hover:underline">
                          <span className={c}>{l}</span> <span className="num font-medium">{data.risk_distribution[k]}</span>
                        </Link>
                      ))}
                    </div>
                  </Panel>
                )}
              </div>
            </div>
          </>
        )}
      </Page>
    </>
  );
}
