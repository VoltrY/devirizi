"use client";

import { useRouter } from "next/navigation";
import type { ReactNode } from "react";
import type { AssetRow, HandoverSummary } from "@/lib/api";
import { fmtDate, relDue, todayIso } from "@/lib/format";
import { Code, Empty, HandoverStatusTag, ItemStatusTag, PersonLink, Progress, RiskTag, TableWrap, cx } from "./ui";

export function AssetTable({ rows, empty, extra }: { rows: AssetRow[]; empty: string; extra?: { head: string; cell: (a: AssetRow) => ReactNode } }) {
  const router = useRouter();
  if (rows.length === 0) return <Empty title={empty} />;
  return (
    <TableWrap>
      <table className="tbl">
        <thead>
          <tr>
            <th>Varlık</th>
            <th className="hide-sm">Tür</th>
            <th className="hide-sm">Birincil sorumlu</th>
            {extra && <th className="hide-sm">{extra.head}</th>}
            <th>Risk</th>
            <th className="hide-sm">Devir</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((a) => (
            <tr key={a.id} className="row-link" onClick={() => router.push(`/assets/${a.id}`)}>
              <td className="min-w-[180px]">
                <div className="font-medium">{a.name}</div>
                <Code>{a.code}</Code>
              </td>
              <td className="hide-sm whitespace-nowrap text-ink-2">{a.kind_label}</td>
              <td className="hide-sm whitespace-nowrap">
                <PersonLink user={a.primary_owner} />
              </td>
              {extra && <td className="hide-sm">{extra.cell(a)}</td>}
              <td>
                <RiskTag risk={a.risk} />
              </td>
              <td className="hide-sm whitespace-nowrap">
                {a.active_handover ? (
                  <span className="flex flex-col">
                    <Code>{a.active_handover.code}</Code>
                    <ItemStatusTag status={a.active_handover.item_status} label={a.active_handover.item_status_label} />
                  </span>
                ) : (
                  <span className="text-ink-3">—</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableWrap>
  );
}

export function HandoverTable({ rows, empty, extra }: { rows: HandoverSummary[]; empty: ReactNode; extra?: { head: string; cell: (h: HandoverSummary) => ReactNode } }) {
  const router = useRouter();
  const today = todayIso();
  if (rows.length === 0) return typeof empty === "string" ? <Empty title={empty} /> : <>{empty}</>;
  return (
    <TableWrap>
      <table className="tbl">
        <thead>
          <tr>
            <th>Paket</th>
            <th className="hide-sm">Devreden → Devralan</th>
            {extra && <th className="hide-sm">{extra.head}</th>}
            <th>İlerleme</th>
            <th className="hide-sm">Son tarih</th>
            <th>Durum</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((h) => (
            <tr key={h.id} className="row-link" onClick={() => router.push(`/handovers/${h.id}`)}>
              <td className="min-w-[200px]">
                <div className="font-medium">{h.title}</div>
                <Code>{h.code}</Code>
                <div className="mt-0.5 text-[12px] text-ink-2 md:hidden">
                  {h.from_user.name} → {h.to_user.name}
                </div>
              </td>
              <td className="hide-sm whitespace-nowrap">
                <PersonLink user={h.from_user} /> <span className="text-ink-3">→</span> <PersonLink user={h.to_user} />
              </td>
              {extra && <td className="hide-sm">{extra.cell(h)}</td>}
              <td>
                <Progress done={h.progress.approved} total={h.progress.total} />
                {h.status === "open" && h.counts.missing > 0 && <div className="text-[12px] text-danger">{h.counts.missing} eksik</div>}
              </td>
              <td className="hide-sm whitespace-nowrap">
                <span className="mono">{fmtDate(h.due_date)}</span>
                {h.status === "open" ? (
                  <div className={cx("text-[12px]", h.overdue ? "text-danger" : "text-ink-2")}>{relDue(h.due_date, today)}</div>
                ) : (
                  <div className="text-[12px] text-ink-2">Kapanış {fmtDate(h.closed_at)}</div>
                )}
              </td>
              <td>
                <HandoverStatusTag status={h.status} overdue={h.overdue} overdueDays={h.overdue_days} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableWrap>
  );
}
