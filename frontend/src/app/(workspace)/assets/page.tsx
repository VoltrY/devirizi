"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { qs, type AssetRow, type DirectoryEntry, type ProjectRow } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { useApi, useDebounced } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { AssetForm } from "@/components/AssetForm";
import { Button, Code, Empty, ErrorState, ItemStatusTag, Panel, PersonLink, RiskTag, SearchInput, SkeletonRows, Status, TableWrap, cx, inputCls } from "@/components/ui";

type List = { items: AssetRow[]; total: number; kinds: Record<string, string> };
type SortKey = "code" | "name" | "kind" | "project" | "owner" | "risk" | "last_verified_at";

function Th({ k, sort, order, onSort, children, className }: { k: SortKey; sort: SortKey; order: "asc" | "desc"; onSort: (k: SortKey) => void; children: string; className?: string }) {
  const active = sort === k;
  return (
    <th className={className} aria-sort={active ? (order === "asc" ? "ascending" : "descending") : undefined}>
      <button type="button" onClick={() => onSort(k)} className={cx("inline-flex items-center gap-1", active && "text-ink")}>
        {children}
        <span className="text-[10px] text-ink-3">{active ? (order === "asc" ? "▲" : "▼") : "↕"}</span>
      </button>
    </th>
  );
}

function AssetsInner() {
  const me = useMe();
  const router = useRouter();
  const params = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const [kind, setKind] = useState(params.get("kind") ?? "");
  const [project, setProject] = useState(params.get("project_id") ?? "");
  const [owner, setOwner] = useState(params.get("owner_id") ?? "");
  const [risk, setRisk] = useState(params.get("risk") ?? "");
  const [handover, setHandover] = useState(params.get("handover") ?? "");
  const [sort, setSort] = useState<SortKey>((params.get("sort") as SortKey) ?? "code");
  const [order, setOrder] = useState<"asc" | "desc">((params.get("order") as "asc" | "desc") ?? "asc");
  const [creating, setCreating] = useState(false);
  const dq = useDebounced(q);

  const query = qs({ q: dq.trim(), kind, project_id: project, owner_id: owner, risk, handover, sort, order });
  useEffect(() => {
    router.replace(`/assets${query}`, { scroll: false });
  }, [query, router]);

  const list = useApi<List>(`/assets${query}`);
  const projects = useApi<ProjectRow[]>("/projects");
  const dir = useApi<DirectoryEntry[]>("/directory");

  function onSort(k: SortKey) {
    if (sort === k) setOrder(order === "asc" ? "desc" : "asc");
    else {
      setSort(k);
      setOrder(k === "risk" ? "desc" : "asc");
    }
  }
  const filtered = !!(dq || kind || project || owner || risk || handover);
  const search = <SearchInput value={q} onChange={setQ} placeholder="Ad, kimlik, platform veya e-posta ara" />;

  return (
    <>
      <PageHeader
        crumbs={[{ label: me.org.name }, { label: "Dijital Varlıklar" }]}
        title="Dijital Varlıklar"
        meta={list.data ? <span className="num">{list.data.total} varlık{filtered ? " (filtrelenmiş)" : ""}</span> : null}
        search={search}
        actions={
          me.permissions.manage_assets ? (
            <Button variant="primary" onClick={() => setCreating(true)}>
              Yeni varlık
            </Button>
          ) : undefined
        }
      />
      <Page>
        <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center">
          <select aria-label="Tür" className={cx(inputCls, "sm:w-auto")} value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="">Tüm türler</option>
            {Object.entries(list.data?.kinds ?? {}).map(([k, l]) => (
              <option key={k} value={k}>
                {l}
              </option>
            ))}
          </select>
          <select aria-label="Proje" className={cx(inputCls, "sm:w-auto sm:max-w-[220px]")} value={project} onChange={(e) => setProject(e.target.value)}>
            <option value="">Tüm projeler</option>
            {(projects.data ?? []).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select aria-label="Sorumlu" className={cx(inputCls, "sm:w-auto")} value={owner} onChange={(e) => setOwner(e.target.value)}>
            <option value="">Tüm sorumlular</option>
            {(dir.data ?? []).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select aria-label="Risk" className={cx(inputCls, "sm:w-auto")} value={risk} onChange={(e) => setRisk(e.target.value)}>
            <option value="">Tüm risk düzeyleri</option>
            <option value="high">Yüksek</option>
            <option value="medium">Orta</option>
            <option value="low">Düşük</option>
          </select>
          <select aria-label="Devir durumu" className={cx(inputCls, "sm:w-auto")} value={handover} onChange={(e) => setHandover(e.target.value)}>
            <option value="">Devir durumu: tümü</option>
            <option value="active">Aktif devirde</option>
            <option value="none">Devirde değil</option>
          </select>
          {filtered && (
            <Button
              variant="ghost"
              onClick={() => {
                setQ("");
                setKind("");
                setProject("");
                setOwner("");
                setRisk("");
                setHandover("");
              }}
            >
              Filtreleri temizle
            </Button>
          )}
        </div>

        <Panel flush>
          {list.error ? (
            <ErrorState error={list.error} onRetry={list.reload} />
          ) : !list.data ? (
            <SkeletonRows rows={10} cols={7} />
          ) : list.data.items.length === 0 ? (
            filtered ? (
              <Empty title="Bu filtrelere uyan varlık yok." />
            ) : (
              <Empty title="Henüz dijital varlık kaydı yok." action={me.permissions.manage_assets ? <Button onClick={() => setCreating(true)}>Yeni varlık</Button> : undefined} />
            )
          ) : (
            <TableWrap>
              <table className={cx("tbl", list.loading && "opacity-60")}>
                <thead>
                  <tr>
                    <Th k="name" sort={sort} order={order} onSort={onSort}>
                      Varlık
                    </Th>
                    <Th k="kind" sort={sort} order={order} onSort={onSort} className="hide-sm">
                      Tür
                    </Th>
                    <th className="hide-sm">Hesap e-postası</th>
                    <Th k="project" sort={sort} order={order} onSort={onSort} className="hide-sm">
                      Proje
                    </Th>
                    <Th k="owner" sort={sort} order={order} onSort={onSort} className="hide-sm">
                      Sorumlular
                    </Th>
                    <Th k="risk" sort={sort} order={order} onSort={onSort}>
                      Risk
                    </Th>
                    <Th k="last_verified_at" sort={sort} order={order} onSort={onSort} className="hide-sm">
                      Son doğrulama
                    </Th>
                    <th className="hide-sm">Devir</th>
                  </tr>
                </thead>
                <tbody>
                  {list.data.items.map((a) => (
                    <tr key={a.id} className="row-link" onClick={() => router.push(`/assets/${a.id}`)}>
                      <td className="min-w-[200px]">
                        <div className="font-medium">{a.name}</div>
                        <div className="flex items-center gap-2">
                          <Code>{a.code}</Code>
                          {a.privileged && <span className="text-[11.5px] text-ink-2">Ayrıcalıklı</span>}
                        </div>
                        {/* Mobilde ikincil bilgiler satır altına */}
                        <div className="mt-0.5 text-[12px] text-ink-2 md:hidden">
                          {a.kind_label}, {a.primary_owner?.name ?? "sorumlu yok"}
                          {a.active_handover && `, devirde: ${a.active_handover.code}`}
                        </div>
                      </td>
                      <td className="hide-sm whitespace-nowrap text-ink-2">{a.kind_label}</td>
                      <td className="hide-sm">{a.account_email ? <span className="mono">{a.account_email}</span> : <span className="text-ink-3">—</span>}</td>
                      <td className="hide-sm">
                        <span className="text-[12.5px]">{a.project.name}</span>
                      </td>
                      <td className="hide-sm whitespace-nowrap">
                        <PersonLink user={a.primary_owner} />
                        {a.secondary_owners.length > 0 ? (
                          <div className="text-[12px] text-ink-2">+ {a.secondary_owners.map((s) => s.name.split(" ")[0]).join(", ")}</div>
                        ) : (
                          <div className="text-[12px] text-ink-3">İkinci sorumlu yok</div>
                        )}
                      </td>
                      <td>
                        <RiskTag risk={a.risk} />
                      </td>
                      <td className="hide-sm whitespace-nowrap">
                        <span className={cx("mono", a.risk.factors.find((f) => f.code === "stale_verification")?.applies && "text-warn")}>{fmtDate(a.last_verified_at)}</span>
                      </td>
                      <td className="hide-sm whitespace-nowrap">
                        {a.active_handover ? (
                          <div>
                            <Code>{a.active_handover.code}</Code>
                            <div>
                              <ItemStatusTag status={a.active_handover.item_status} label={a.active_handover.item_status_label} />
                            </div>
                          </div>
                        ) : (
                          <Status tone="neutral">Yok</Status>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Panel>
      </Page>
      {creating && (
        <AssetForm
          open
          onClose={() => setCreating(false)}
          onSaved={(a) => {
            setCreating(false);
            router.push(`/assets/${a.id}`);
          }}
        />
      )}
    </>
  );
}

export default function AssetsPage() {
  return (
    <Suspense>
      <AssetsInner />
    </Suspense>
  );
}
