"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { qs, type HandoverSummary } from "@/lib/api";
import { useApi, useDebounced } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { HandoverTable } from "@/components/tables";
import { ButtonLink, Empty, ErrorState, Panel, SearchInput, Segmented, SkeletonRows } from "@/components/ui";

type F = "" | "open" | "overdue" | "closed";

function Inner() {
  const me = useMe();
  const router = useRouter();
  const params = useSearchParams();
  const [status, setStatus] = useState<F>((params.get("status") as F) ?? "");
  const [q, setQ] = useState(params.get("q") ?? "");
  const dq = useDebounced(q);
  const query = qs({ status, q: dq.trim() });
  useEffect(() => router.replace(`/handovers${query}`, { scroll: false }), [query, router]);
  const { data, error, reload } = useApi<HandoverSummary[]>(`/handovers${query}`);

  return (
    <>
      <PageHeader
        crumbs={[{ label: me.org.name }, { label: "Devir Paketleri" }]}
        title="Devir Paketleri"
        meta={<span>Sorumluluk aktarımları varlık bazında, zorunlu kontrollerle izlenir.</span>}
        search={<SearchInput value={q} onChange={setQ} placeholder="Paket no, başlık veya kişi ara" />}
        actions={me.permissions.create_handover ? <ButtonLink href="/handovers/new" variant="primary">Yeni devir</ButtonLink> : undefined}
      />
      <Page>
        <div className="overflow-x-auto">
          <Segmented<F>
            value={status}
            onChange={setStatus}
            options={[
              { value: "", label: "Tümü" },
              { value: "open", label: "Açık" },
              { value: "overdue", label: "Gecikmiş" },
              { value: "closed", label: "Kapalı" },
            ]}
          />
        </div>
        <Panel flush>
          {error ? (
            <ErrorState error={error} onRetry={reload} />
          ) : !data ? (
            <SkeletonRows rows={3} cols={5} />
          ) : (
            <HandoverTable
              rows={data}
              empty={
                status || dq ? (
                  <Empty title="Bu filtreye uyan devir paketi yok." />
                ) : (
                  <Empty
                    title={me.permissions.create_handover ? "Henüz devir paketi yok." : "Görebildiğiniz bir devir paketi yok. Yalnızca taraf olduğunuz paketler listelenir."}
                    action={me.permissions.create_handover ? <ButtonLink href="/handovers/new">Yeni devir</ButtonLink> : undefined}
                  />
                )
              }
            />
          )}
        </Panel>
      </Page>
    </>
  );
}

export default function HandoversPage() {
  return (
    <Suspense>
      <Inner />
    </Suspense>
  );
}
