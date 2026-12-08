"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { patch, post, qs, type NotificationRow } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe, useRefreshMe } from "@/components/session";
import { Button, Empty, ErrorState, Panel, Segmented, SkeletonBlock, cx, inputCls } from "@/components/ui";

type Resp = { unread: number; items: NotificationRow[] };

const KINDS: [string, string][] = [
  ["", "Tüm türler"],
  ["assigned", "Devir ataması"],
  ["pending_approval", "Bekleyen onay"],
  ["missing", "Eksik bildirimi"],
  ["overdue", "Gecikme"],
  ["approved", "Madde onaylandı"],
  ["closed", "Paket kapandı"],
];

const KIND_TONE: Record<string, string> = { missing: "text-danger", overdue: "text-danger", pending_approval: "text-warn", approved: "text-ok", closed: "text-ok" };

export default function NotificationsPage() {
  const me = useMe();
  const refreshMe = useRefreshMe();
  const router = useRouter();
  const [unread, setUnread] = useState<"all" | "unread">("all");
  const [kind, setKind] = useState("");
  const { data, error, reload, setData } = useApi<Resp>(`/notifications${qs({ unread: unread === "unread", kind })}`);

  async function mark(n: NotificationRow, read: boolean) {
    const r = await patch<{ id: number; read_at: string | null }>(`/notifications/${n.id}`, { read });
    if (data)
      setData({
        unread: data.unread + (read && !n.read_at ? -1 : !read && n.read_at ? 1 : 0),
        items: data.items.map((x) => (x.id === n.id ? { ...x, read_at: r.read_at } : x)),
      });
    refreshMe();
  }
  async function open(n: NotificationRow) {
    if (!n.read_at) await patch(`/notifications/${n.id}`, { read: true });
    router.push(n.link);
  }
  async function readAll() {
    await post("/notifications/read-all");
    reload();
    refreshMe();
  }

  return (
    <>
      <PageHeader
        crumbs={[{ label: me.org.name }, { label: "Bildirimler" }]}
        title="Bildirimler"
        meta={data ? <span className="num">{data.unread} okunmamış</span> : null}
        actions={data && data.unread > 0 ? <Button onClick={readAll}>Tümünü okundu işaretle</Button> : undefined}
      />
      <Page>
        <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:items-center">
          <Segmented
            value={unread}
            onChange={setUnread}
            options={[
              { value: "all", label: "Tümü" },
              { value: "unread", label: "Okunmamış" },
            ]}
          />
          <select aria-label="Bildirim türü" className={cx(inputCls, "sm:w-auto")} value={kind} onChange={(e) => setKind(e.target.value)}>
            {KINDS.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </div>
        <Panel flush>
          {error ? (
            <ErrorState error={error} onRetry={reload} />
          ) : !data ? (
            <SkeletonBlock lines={5} />
          ) : data.items.length === 0 ? (
            <Empty title={unread === "unread" || kind ? "Bu filtreye uyan bildirim yok." : "Henüz bildiriminiz yok. Devir ataması, eksik bildirimi ve onay talepleri burada görünür."} />
          ) : (
            <ul className="divide-y divide-line">
              {data.items.map((n) => (
                <li key={n.id} className={cx("flex gap-3 px-4 py-3", !n.read_at && "bg-brand-tint/40")}>
                  <span className={cx("mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full", n.read_at ? "bg-transparent" : "bg-brand")} aria-label={n.read_at ? undefined : "Okunmamış"} />
                  <button type="button" className="min-w-0 flex-1 text-left" onClick={() => open(n)}>
                    <div className="flex flex-wrap items-baseline gap-x-2">
                      <span className={cx("text-[12px] font-medium", KIND_TONE[n.kind] ?? "text-ink-2")}>{n.kind_label}</span>
                      <span className={cx(!n.read_at && "font-semibold")}>{n.title}</span>
                    </div>
                    <div className="mt-0.5 text-[12.5px] text-ink-2">{n.body}</div>
                    <div className="mono mt-0.5 text-ink-3">{fmtDateTime(n.created_at)}</div>
                  </button>
                  <Button size="sm" variant="ghost" onClick={() => mark(n, !n.read_at)}>
                    {n.read_at ? "Okunmadı yap" : "Okundu"}
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </Page>
    </>
  );
}
