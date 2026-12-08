"use client";

import Link from "next/link";
import type { HandoverSummary } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { Code, Empty, ErrorState, HandoverStatusTag, Panel, SkeletonRows, TableWrap } from "@/components/ui";

export default function ReportsPage() {
  const me = useMe();
  const { data, error, reload } = useApi<HandoverSummary[]>("/handovers");

  return (
    <>
      <PageHeader crumbs={[{ label: me.org.name }, { label: "Raporlar" }]} title="Raporlar" meta={<span>Devir paketi raporları PDF olarak, sunucudaki güncel kayıtlardan üretilir.</span>} />
      <Page>
        <Panel title="Devir paketi raporları" flush>
          {error ? (
            <ErrorState error={error} onRetry={reload} />
          ) : !data ? (
            <SkeletonRows rows={3} cols={4} />
          ) : data.length === 0 ? (
            <Empty title="Rapor alınabilecek, görebildiğiniz bir devir paketi yok." />
          ) : (
            <TableWrap>
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Paket</th>
                    <th className="hide-sm">Devreden → Devralan</th>
                    <th className="hide-sm">Tarih</th>
                    <th>Durum</th>
                    <th className="w-px text-right">Rapor</th>
                  </tr>
                </thead>
                <tbody>
                  {data.map((h) => (
                    <tr key={h.id}>
                      <td>
                        <Link href={`/handovers/${h.id}`} className="link font-medium">
                          {h.title}
                        </Link>
                        <div>
                          <Code>{h.code}</Code>
                        </div>
                      </td>
                      <td className="hide-sm whitespace-nowrap">
                        {h.from_user.name} <span className="text-ink-3">→</span> {h.to_user.name}
                      </td>
                      <td className="hide-sm mono whitespace-nowrap">{h.status === "closed" ? `Kapanış ${fmtDate(h.closed_at)}` : `Son tarih ${fmtDate(h.due_date)}`}</td>
                      <td>
                        <HandoverStatusTag status={h.status} overdue={h.overdue} />
                      </td>
                      <td className="text-right">
                        <a href={`/api/handovers/${h.id}/report`} className="inline-flex h-7 items-center whitespace-nowrap rounded-[6px] border border-line-strong bg-surface px-2.5 text-[12.5px] font-medium hover:bg-muted">
                          PDF indir
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Panel>
        <Panel title="Rapor içeriği">
          <ul className="list-disc space-y-1 pl-5 text-ink-2 marker:text-ink-3">
            <li>Kurum bilgisi, paket numarası, devreden ve devralan, son tarih ve kapanış durumu</li>
            <li>Her varlık için teslim beyanı, devralan doğrulaması, BT manuel onayı ve gerekiyorsa denetçi onayı; kim ve ne zaman</li>
            <li>Eksik bildirimleri, gerekçeleri, düzeltmeler ve geçersiz kılınan onaylar</li>
            <li>Kapanışı engelleyen koşullar ve paket süreç geçmişi</li>
          </ul>
          <p className="mt-3 text-[12.5px] text-ink-2">Raporda, üçüncü taraf erişim doğrulamalarının insan beyanına dayandığı açıkça belirtilir. Her rapor indirme işlemi denetim geçmişine kaydedilir.</p>
        </Panel>
      </Page>
    </>
  );
}
