"use client";

import Link from "next/link";
import { useState } from "react";
import { qs, type AuditRow } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useApi, useDebounced } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { auditHref } from "@/components/AuditTimeline";
import { Button, Empty, ErrorState, Panel, SearchInput, SkeletonRows, Status, TableWrap, Unauthorized, cx, inputCls } from "@/components/ui";

type Resp = { total: number; items: AuditRow[]; actions: Record<string, string>; actors: { id: number; name: string }[] };

const PAGE = 50;
const GROUPS: [string, string][] = [
  ["", "Tüm işlemler"],
  ["handover.*", "Devir paketi işlemleri"],
  ["item.*", "Madde kontrolleri"],
  ["asset.*", "Varlık işlemleri"],
  ["member.*", "Üyelik işlemleri"],
  ["project.*", "Proje işlemleri"],
  ["auth.*", "Oturum işlemleri"],
];
const TARGET: Record<string, string> = { handover: "Devir paketi", handover_item: "Devir maddesi", asset: "Varlık", project: "Proje", user: "Kullanıcı", organization: "Kurum" };

export default function AuditPage() {
  const me = useMe();
  const allowed = me.permissions.view_audit;
  const [q, setQ] = useState("");
  const dq = useDebounced(q);
  const [action, setAction] = useState("");
  const [actor, setActor] = useState("");
  const [outcome, setOutcome] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [offset, setOffset] = useState(0);
  const filters = { q: dq.trim(), action, actor_id: actor, outcome, date_from: from, date_to: to };
  const { data, error, reload, loading } = useApi<Resp>(allowed ? `/audit${qs({ ...filters, limit: PAGE, offset })}` : null);
  const reset = (fn: () => void) => {
    fn();
    setOffset(0);
  };

  return (
    <>
      <PageHeader
        crumbs={[{ label: me.org.name }, { label: "Denetim Geçmişi" }]}
        title="Denetim Geçmişi"
        meta={<span>Kayıtlar yalnızca eklenebilir; düzenlenemez ve silinemez.</span>}
        search={allowed ? <SearchInput value={q} onChange={(v) => reset(() => setQ(v))} placeholder="Kişi, nesne veya ayrıntı ara" /> : undefined}
      />
      <Page>
        {!allowed ? (
          <Panel>
            <Unauthorized message="Denetim geçmişini yalnızca organizasyon yöneticisi ve danışman/denetçi görüntüleyebilir." />
          </Panel>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center">
              <select aria-label="İşlem" className={cx(inputCls, "sm:w-auto")} value={action} onChange={(e) => reset(() => setAction(e.target.value))}>
                {GROUPS.map(([v, l]) => (
                  <option key={v} value={v}>
                    {l}
                  </option>
                ))}
              </select>
              <select aria-label="İşlemi yapan" className={cx(inputCls, "sm:w-auto")} value={actor} onChange={(e) => reset(() => setActor(e.target.value))}>
                <option value="">Tüm kişiler</option>
                {(data?.actors ?? []).map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
              <select aria-label="Sonuç" className={cx(inputCls, "sm:w-auto")} value={outcome} onChange={(e) => reset(() => setOutcome(e.target.value))}>
                <option value="">Tüm sonuçlar</option>
                <option value="success">Başarılı</option>
                <option value="blocked">Engellendi</option>
                <option value="denied">Reddedildi</option>
              </select>
              <label className="flex flex-col gap-1 text-[12px] text-ink-2 sm:flex-row sm:items-center sm:gap-1.5">
                Başlangıç
                <input type="date" className={cx(inputCls, "sm:w-auto")} value={from} onChange={(e) => reset(() => setFrom(e.target.value))} />
              </label>
              <label className="flex flex-col gap-1 text-[12px] text-ink-2 sm:flex-row sm:items-center sm:gap-1.5">
                Bitiş
                <input type="date" className={cx(inputCls, "sm:w-auto")} value={to} onChange={(e) => reset(() => setTo(e.target.value))} />
              </label>
            </div>
            <Panel flush>
              {error ? (
                <ErrorState error={error} onRetry={reload} />
              ) : !data ? (
                <SkeletonRows rows={10} cols={5} />
              ) : data.items.length === 0 ? (
                <Empty title="Bu filtrelere uyan kayıt yok." />
              ) : (
                <TableWrap>
                  <table className={cx("tbl", loading && "opacity-60")}>
                    <thead>
                      <tr>
                        <th>Zaman</th>
                        <th>Kişi</th>
                        <th>İşlem</th>
                        <th className="hide-sm">Nesne</th>
                        <th>Sonuç</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.items.map((e) => {
                        const href = auditHref(e);
                        return (
                          <tr key={e.id}>
                            <td className="mono whitespace-nowrap align-top text-ink-2">{fmtDateTime(e.at)}</td>
                            <td className="whitespace-nowrap align-top">{e.actor.id ? <Link href={`/members/${e.actor.id}`} className="link">{e.actor.name}</Link> : e.actor.name}</td>
                            <td className="min-w-[220px] align-top">
                              <div>{e.action_label}</div>
                              {e.detail && <div className="max-w-[520px] text-[12px] text-ink-2">{e.detail}</div>}
                              <div className="mt-0.5 text-[12px] md:hidden">{href ? <Link href={href} className="link">{e.target_label}</Link> : e.target_label}</div>
                            </td>
                            <td className="hide-sm min-w-[200px] align-top">
                              <div className="text-[12px] text-ink-2">{TARGET[e.target_type] ?? e.target_type}</div>
                              {href ? (
                                <Link href={href} className="link">
                                  {e.target_label}
                                </Link>
                              ) : (
                                e.target_label
                              )}
                            </td>
                            <td className="align-top">
                              <Status tone={e.outcome === "success" ? "ok" : "danger"} strong={e.outcome !== "success"}>
                                {e.outcome_label}
                              </Status>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </TableWrap>
              )}
              {data && data.total > PAGE && (
                <div className="flex items-center justify-between border-t border-line px-4 py-2.5 text-[12.5px] text-ink-2">
                  <span className="num">
                    {offset + 1}–{Math.min(offset + PAGE, data.total)} / {data.total} kayıt
                  </span>
                  <span className="flex gap-2">
                    <Button size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
                      Önceki
                    </Button>
                    <Button size="sm" disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>
                      Sonraki
                    </Button>
                  </span>
                </div>
              )}
            </Panel>
          </>
        )}
      </Page>
    </>
  );
}
