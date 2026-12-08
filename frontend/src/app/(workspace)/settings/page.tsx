"use client";

import { useState, type FormEvent } from "react";
import { ApiError, del, post, type SessionRow } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { Alert, Button, DL, ErrorState, Field, Panel, SkeletonRows, Status, TableWrap, inputCls } from "@/components/ui";

function browser(ua: string) {
  if (!ua) return "Bilinmeyen istemci";
  const b = /Edg\//.test(ua) ? "Edge" : /Chrome\//.test(ua) ? "Chrome" : /Firefox\//.test(ua) ? "Firefox" : /Safari\//.test(ua) ? "Safari" : "Tarayıcı";
  const os = /Mac OS X/.test(ua) ? "macOS" : /Windows/.test(ua) ? "Windows" : /Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "iOS" : /Linux/.test(ua) ? "Linux" : "";
  return os ? `${b} · ${os}` : b;
}

export default function SettingsPage() {
  const me = useMe();
  const sessions = useApi<SessionRow[]>("/auth/sessions");
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [msg, setMsg] = useState<{ tone: "ok" | "danger"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function changePassword(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    if (next.length < 10) return setMsg({ tone: "danger", text: "Yeni parola en az 10 karakter olmalıdır." });
    if (next !== again) return setMsg({ tone: "danger", text: "Yeni parolalar eşleşmiyor." });
    setBusy(true);
    try {
      await post("/auth/change-password", { current_password: cur, new_password: next });
      setMsg({ tone: "ok", text: "Parolanız değiştirildi. Diğer cihazlardaki oturumlar kapatıldı." });
      setCur("");
      setNext("");
      setAgain("");
      sessions.reload();
    } catch (err) {
      setMsg({ tone: "danger", text: err instanceof ApiError ? err.message : "Parola değiştirilemedi." });
    } finally {
      setBusy(false);
    }
  }

  async function revoke(id: number) {
    await del(`/auth/sessions/${id}`);
    sessions.reload();
  }

  return (
    <>
      <PageHeader crumbs={[{ label: me.org.name }, { label: "Ayarlar" }]} title="Ayarlar" />
      <Page>
        <div className="grid gap-4 lg:grid-cols-2">
          <Panel title="Hesap">
            <DL
              rows={[
                ["Ad soyad", me.user.name],
                ["E-posta", <span key="e" className="mono">{me.user.email}</span>],
                ["Aktif kurum", me.org.name],
                ["Rol", me.role_label],
                ["Unvan", me.title || "—"],
                ["Oturum bitişi", <span key="s" className="mono">{fmtDateTime(me.session_expires_at)}</span>],
              ]}
            />
          </Panel>
          <Panel title="Parola değiştir">
            <form onSubmit={changePassword} className="space-y-3" noValidate>
              {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}
              <Field label="Mevcut parola" required>
                <input className={inputCls} type="password" autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} />
              </Field>
              <Field label="Yeni parola" required help="En az 10 karakter.">
                <input className={inputCls} type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />
              </Field>
              <Field label="Yeni parola (tekrar)" required>
                <input className={inputCls} type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} />
              </Field>
              <Button type="submit" variant="primary" busy={busy}>
                Parolayı değiştir
              </Button>
            </form>
          </Panel>
        </div>
        <Panel title="Açık oturumlar" flush>
          {sessions.error ? (
            <ErrorState error={sessions.error} onRetry={sessions.reload} />
          ) : !sessions.data ? (
            <SkeletonRows rows={2} cols={4} />
          ) : (
            <TableWrap>
              <table className="tbl">
                <thead>
                  <tr>
                    <th>İstemci</th>
                    <th className="hide-sm">Kurum</th>
                    <th className="hide-sm">Başlangıç</th>
                    <th className="hide-sm">Bitiş</th>
                    <th className="w-px" />
                  </tr>
                </thead>
                <tbody>
                  {sessions.data.map((s) => (
                    <tr key={s.id}>
                      <td>{browser(s.user_agent)}</td>
                      <td className="hide-sm">{s.org}</td>
                      <td className="hide-sm mono">{fmtDateTime(s.created_at)}</td>
                      <td className="hide-sm mono">{fmtDateTime(s.expires_at)}</td>
                      <td className="text-right">
                        {s.current ? (
                          <Status tone="ok">Bu oturum</Status>
                        ) : (
                          <Button size="sm" variant="danger" onClick={() => revoke(s.id)}>
                            Sonlandır
                          </Button>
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
    </>
  );
}
