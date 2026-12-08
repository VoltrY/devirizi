"use client";

import { useMemo, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { ApiError, post, type AssetRow, type DirectoryEntry, type HandoverDetail } from "@/lib/api";
import { todayIso } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { Alert, Button, ButtonLink, Code, Empty, Field, Panel, RiskTag, SkeletonRows, TableWrap, Unauthorized, cx, inputCls, textareaCls } from "@/components/ui";

type Eligible = AssetRow & { blocked_reason: string | null };

function addDays(iso: string, n: number) {
  const d = new Date(iso + "T12:00:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export default function NewHandoverPage() {
  const me = useMe();
  const router = useRouter();
  const allowed = me.permissions.create_handover;
  const dir = useApi<DirectoryEntry[]>(allowed ? "/directory" : null);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [due, setDue] = useState(addDays(todayIso(), 14));
  const [selected, setSelected] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const eligible = useApi<Eligible[]>(allowed && from ? `/handovers/eligible-assets?from_user_id=${from}` : null);

  const people = dir.data ?? [];
  const fromUser = people.find((p) => String(p.id) === from);
  const toUser = people.find((p) => String(p.id) === to);
  const highCount = useMemo(() => (eligible.data ?? []).filter((a) => selected.includes(a.id) && a.risk.level === "high").length, [eligible.data, selected]);

  if (!allowed)
    return (
      <>
        <PageHeader crumbs={[{ label: me.org.name }, { href: "/handovers", label: "Devir Paketleri" }, { label: "Yeni devir" }]} title="Yeni devir paketi" />
        <Page>
          <Panel>
            <Unauthorized message="Devir paketini yalnızca organizasyon yöneticisi oluşturabilir." />
          </Panel>
        </Page>
      </>
    );

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!from || !to) return setError("Devreden ve devralan kişiyi seçin.");
    if (from === to) return setError("Devreden ve devralan aynı kişi olamaz.");
    if (title.trim().length < 3) return setError("Paket başlığı en az 3 karakter olmalıdır.");
    if (!due || due < todayIso()) return setError("Son tarih bugünden önce olamaz.");
    if (selected.length === 0) return setError("En az bir varlık seçilmelidir.");
    setBusy(true);
    try {
      const h = await post<HandoverDetail>("/handovers", {
        title: title.trim(),
        description: description.trim(),
        from_user_id: Number(from),
        to_user_id: Number(to),
        due_date: due,
        asset_ids: selected,
      });
      router.push(`/handovers/${h.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Paket oluşturulamadı.");
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader crumbs={[{ label: me.org.name }, { href: "/handovers", label: "Devir Paketleri" }, { label: "Yeni devir" }]} title="Yeni devir paketi" meta={<span>Paket numarası kayıtta otomatik atanır.</span>} />
      <Page>
        <form onSubmit={submit} className="space-y-4" noValidate>
          {error && <Alert>{error}</Alert>}
          <Panel title="Sorumluluk aktarımı">
            <div className="grid items-end gap-4 sm:grid-cols-[1fr_auto_1fr]">
              <Field label="Devreden (mevcut sorumlu)" required>
                <select
                  className={inputCls}
                  value={from}
                  onChange={(e) => {
                    setFrom(e.target.value);
                    setSelected([]);
                  }}
                >
                  <option value="">Seçin</option>
                  {people.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} · {p.title || p.role_label}
                    </option>
                  ))}
                </select>
              </Field>
              <span className="hidden h-8 items-center text-ink-3 sm:flex" aria-hidden="true">
                <svg width="28" height="10" viewBox="0 0 28 10" fill="none">
                  <path d="M1 5h25M22 1l4 4-4 4" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
              <Field label="Devralan (yeni sorumlu)" required>
                <select className={inputCls} value={to} onChange={(e) => setTo(e.target.value)}>
                  <option value="">Seçin</option>
                  {people
                    .filter((p) => String(p.id) !== from)
                    .map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} · {p.title || p.role_label}
                      </option>
                    ))}
                </select>
              </Field>
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-[1fr_200px]">
              <Field label="Paket başlığı" required>
                <input className={inputCls} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Örn. 2026–2027 yönetim dönemi devri" />
              </Field>
              <Field label="Son tarih" required>
                <input className={inputCls} type="date" min={todayIso()} value={due} onChange={(e) => setDue(e.target.value)} />
              </Field>
            </div>
            <div className="mt-4">
              <Field label="Açıklama">
                <textarea className={textareaCls} rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />
              </Field>
            </div>
          </Panel>

          <Panel
            title="Devredilecek varlıklar"
            actions={selected.length > 0 ? <span className="num text-[12.5px] text-ink-2">{selected.length} seçili</span> : undefined}
            flush
          >
            {!from ? (
              <Empty title="Önce devreden kişiyi seçin; yalnızca birincil sorumlu olduğu varlıklar listelenir." />
            ) : eligible.error ? (
              <Alert>{eligible.error.message}</Alert>
            ) : !eligible.data ? (
              <SkeletonRows rows={4} cols={4} />
            ) : eligible.data.length === 0 ? (
              <Empty title={`${fromUser?.name ?? "Bu kişi"} hiçbir varlığın birincil sorumlusu değil.`} />
            ) : (
              <TableWrap>
                <table className="tbl">
                  <thead>
                    <tr>
                      <th className="w-10">
                        <span className="sr-only">Seç</span>
                      </th>
                      <th>Varlık</th>
                      <th className="hide-sm">Tür</th>
                      <th>Risk</th>
                      <th className="hide-sm">Durum</th>
                    </tr>
                  </thead>
                  <tbody>
                    {eligible.data.map((a) => {
                      const blocked = !!a.blocked_reason;
                      const on = selected.includes(a.id);
                      return (
                        <tr key={a.id} className={cx(!blocked && "row-link", blocked && "text-ink-3")} onClick={() => !blocked && setSelected(on ? selected.filter((x) => x !== a.id) : [...selected, a.id])}>
                          <td>
                            <input type="checkbox" checked={on} disabled={blocked} onChange={() => {}} aria-label={`${a.name} seç`} />
                          </td>
                          <td>
                            <div className={cx("font-medium", blocked && "text-ink-3")}>{a.name}</div>
                            <Code>{a.code}</Code>
                          </td>
                          <td className="hide-sm text-ink-2">{a.kind_label}</td>
                          <td>
                            <RiskTag risk={a.risk} />
                          </td>
                          <td className="hide-sm text-[12.5px]">{blocked ? <span className="text-warn">{a.blocked_reason}</span> : <span className="text-ink-2">Seçilebilir</span>}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </TableWrap>
            )}
          </Panel>

          {highCount > 0 && <Alert tone="warn">{highCount} yüksek riskli varlık seçildi. Bu maddelerde kapanış için danışman/denetçi onayı zorunlu olacak.</Alert>}

          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-[12.5px] text-ink-2">
              {fromUser && toUser ? (
                <>
                  {fromUser.name} → {toUser.name} · {selected.length} varlık
                </>
              ) : (
                "Başka açık pakette olan varlıklar seçilemez."
              )}
            </p>
            <div className="flex gap-2">
              <ButtonLink href="/handovers">Vazgeç</ButtonLink>
              <Button type="submit" variant="primary" busy={busy}>
                Devir paketini oluştur
              </Button>
            </div>
          </div>
        </form>
      </Page>
    </>
  );
}
