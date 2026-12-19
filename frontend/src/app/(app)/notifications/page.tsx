"use client";

import Link from "next/link";
import { useState } from "react";
import { useMe } from "@/components/Shell";
import { ErrorNotice, PageHead, TableState } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { formatDateTime } from "@/lib/format";

type Notification = {
  id: number;
  kind_label: string;
  title: string;
  body: string;
  link: string;
  created_at: string;
  read_at: string | null;
  email_status: string;
};

const EMAIL: Record<string, string> = { pending: "Bekliyor", sent: "Gönderildi", failed: "Gönderilemedi, yeniden denenecek" };

export default function NotificationsPage() {
  const { refreshMe } = useMe();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { data, error, loading, reload } = useApi<{ unread: number; items: Notification[] }>(
    `/notifications${unreadOnly ? "?unread=true" : ""}`,
  );

  async function mark(id: number, read: boolean) {
    await api(`/notifications/${id}`, { method: "PATCH", body: { read } });
    await reload();
    refreshMe();
  }

  async function markAll() {
    await api("/notifications/read-all", { method: "POST" });
    await reload();
    refreshMe();
  }

  return (
    <>
      <PageHead title="Bildirimler" subline={data ? `${data.unread} okunmamış` : undefined}>
        {data && data.unread > 0 && (
          <button type="button" onClick={markAll}>
            Tümünü okundu işaretle
          </button>
        )}
      </PageHead>
      <div className="filters">
        <label className="check">
          <input type="checkbox" checked={unreadOnly} onChange={(e) => setUnreadOnly(e.target.checked)} />
          Yalnız okunmamışlar
        </label>
      </div>
      <ErrorNotice error={error} onRetry={reload} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Zaman</th>
              <th>Tür</th>
              <th>Bildirim</th>
              <th>E-posta</th>
              <th>Durum</th>
            </tr>
          </thead>
          <tbody>
            {!data || data.items.length === 0 ? (
              <TableState cols={5} loading={loading} empty="Bildirim yok." />
            ) : (
              data.items.map((n) => (
                <tr key={n.id} style={n.read_at ? undefined : { fontWeight: 500 }}>
                  <td className="mono">{formatDateTime(n.created_at)}</td>
                  <td>{n.kind_label}</td>
                  <td>
                    <Link href={n.link}>{n.title}</Link>
                    <div className="muted" style={{ fontWeight: 400 }}>
                      {n.body}
                    </div>
                  </td>
                  <td>{EMAIL[n.email_status] ?? n.email_status}</td>
                  <td className="actions">
                    <button type="button" className="link" onClick={() => mark(n.id, !n.read_at)}>
                      {n.read_at ? "Okunmadı yap" : "Okundu"}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
