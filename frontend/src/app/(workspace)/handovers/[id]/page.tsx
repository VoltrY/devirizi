"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { ApiError, post, type ApprovalView, type Blocker, type HandoverDetail, type HandoverItemView, type ItemAction } from "@/lib/api";
import { ACTION_LABELS, fmtDate, fmtDateTime, relDue, todayIso } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe, useRefreshMe } from "@/components/session";
import { AuditTimeline } from "@/components/AuditTimeline";
import { Alert, Button, Code, DL, Dialog, ErrorState, Field, HandoverStatusTag, ItemStatusTag, Panel, PersonLink, Progress, RiskTag, SkeletonBlock, Status, cx, textareaCls } from "@/components/ui";

const MIN_REASON = 5;

const ACTION_HELP: Record<ItemAction, string> = {
  deliver: "Varlığın erişimini ve ilgili bilgileri devralana aktardığınızı beyan edersiniz.",
  accept: "Varlığa erişebildiğinizi ve teslimin eksiksiz olduğunu doğrularsınız.",
  missing: "Teslimde eksik olduğunu bildirirsiniz. Mevcut doğrulama ve onaylar geçersiz sayılır; devreden düzeltip yeniden teslim etmelidir.",
  it_removal:
    "Eski sorumlunun platformdaki erişiminin kaldırıldığını, platformun kendi yönetim panelinden manuel olarak kontrol ettiğinizi beyan edersiniz. Devirİzi erişimi kendisi kaldırmaz.",
  auditor: "Yüksek riskli bu madde için devir kontrollerini incelediğinizi ve onayladığınızı beyan edersiniz.",
};

type Pending = { item: HandoverItemView; action: ItemAction };

function ActionDialog({ hid, pending, onClose, onDone }: { hid: number; pending: Pending; onClose: () => void; onDone: (h: HandoverDetail) => void }) {
  const { item, action } = pending;
  const isRedeliver = action === "deliver" && item.status === "missing";
  const reasonRequired = action === "missing" || isRedeliver;
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const title = isRedeliver ? "Düzeltip yeniden teslim et" : ACTION_LABELS[action];

  async function submit() {
    setError(null);
    if (reasonRequired && note.trim().length < MIN_REASON) {
      setError(`${action === "missing" ? "Eksik bildirimi" : "Düzeltme açıklaması"} için en az ${MIN_REASON} karakter yazın.`);
      return;
    }
    setBusy(true);
    try {
      onDone(await post<HandoverDetail>(`/handovers/${hid}/items/${item.id}/actions`, { action, note: note.trim() }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "İşlem kaydedilemedi.");
      setBusy(false);
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title={title}
      description={
        <>
          {item.asset.name} · <span className="mono">{item.asset.code}</span>
        </>
      }
      footer={
        <>
          <Button onClick={onClose}>Vazgeç</Button>
          <Button variant={action === "missing" ? "danger" : "primary"} onClick={submit} busy={busy}>
            {title}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {error && <Alert>{error}</Alert>}
        <p className="text-ink-2">{isRedeliver ? "Eksik bildirimini nasıl giderdiğinizi açıklayın. Yeni revizyon açılır; önceki doğrulama ve onaylar geçersiz kalır ve yeniden alınması gerekir." : ACTION_HELP[action]}</p>
        {isRedeliver && item.open_objection && (
          <div className="rounded-[6px] border border-line bg-muted px-3 py-2 text-[12.5px]">
            <span className="text-ink-2">Eksik bildirimi: </span>“{item.open_objection.note}”
          </div>
        )}
        <Field
          label={action === "missing" ? "Eksik bildirimi gerekçesi" : isRedeliver ? "Düzeltme açıklaması" : "Not"}
          required={reasonRequired}
          help={reasonRequired ? `En az ${MIN_REASON} karakter. Denetim kaydına ve PDF rapora işlenir.` : "İsteğe bağlı. Denetim kaydına işlenir."}
        >
          <textarea className={textareaCls} rows={3} value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} />
        </Field>
      </div>
    </Dialog>
  );
}

function CheckRow({ c, required }: { c: HandoverItemView["checks"][number]; required?: string }) {
  return (
    <li className="grid grid-cols-[18px_minmax(0,1fr)] gap-x-2.5 py-2 sm:grid-cols-[18px_minmax(0,1fr)_auto]">
      <span className={cx("mt-[3px] flex h-[14px] w-[14px] items-center justify-center rounded-full border", c.done ? "border-ok bg-ok text-white" : "border-line-strong bg-surface")} aria-hidden="true">
        {c.done && (
          <svg width="8" height="8" viewBox="0 0 8 8" fill="none">
            <path d="M1.5 4.2L3.2 5.8L6.5 2.2" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        )}
      </span>
      <div className="min-w-0">
        <div className="font-medium">{c.label}</div>
        {c.done ? (
          <div className="text-[12.5px] text-ink-2">
            <PersonLink user={c.actor} muted />
            {c.note && <span> — “{c.note}”</span>}
          </div>
        ) : (
          <div className="text-[12.5px] text-ink-2">{required ?? "Bekleniyor"}</div>
        )}
      </div>
      <div className="col-start-2 sm:col-start-3 sm:text-right">
        {c.done ? <span className="mono text-ink-2">{fmtDateTime(c.at)}</span> : <Status tone="warn">Bekleniyor</Status>}
      </div>
    </li>
  );
}

function HistoryList({ history }: { history: ApprovalView[] }) {
  if (history.length === 0) return <p className="text-[12.5px] text-ink-2">Henüz işlem yok.</p>;
  return (
    <ol className="space-y-1.5">
      {[...history]
        .sort((a, b) => a.created_at.localeCompare(b.created_at))
        .map((a) => (
          <li key={a.id} className={cx("text-[12.5px]", a.invalidated_at && "text-ink-3")}>
            <span className="mono mr-2">{fmtDateTime(a.created_at)}</span>
            <span className="mr-1 font-medium">{a.actor?.name}</span>
            <span>
              · {a.label} <span className="mono">r{a.revision}</span>
            </span>
            {a.note && <span className={a.kind === "objection" ? "text-danger" : ""}> — “{a.note}”</span>}
            {a.invalidated_at && <span className="block pl-[1px] text-[12px]">Geçersiz: {a.invalidated_reason}</span>}
          </li>
        ))}
    </ol>
  );
}

function ItemSection({ item, blockers, onAction, closed }: { item: HandoverItemView; blockers: Blocker[]; onAction: (a: ItemAction) => void; closed: boolean }) {
  const [showHistory, setShowHistory] = useState(item.revision > 1 || item.status === "missing");
  const mine = blockers.filter((b) => b.item_id === item.id);
  const roleHint: Record<string, string> = {
    delivery: "Devredenin teslim beyanı bekleniyor",
    acceptance: "Devralanın doğrulaması bekleniyor",
    it_removal: "BT sorumlusunun manuel kontrolü bekleniyor",
    auditor: `Zorunlu · ${item.requires_auditor_reason}`,
  };
  return (
    <section id={`item-${item.id}`} className="scroll-mt-16 rounded-[8px] border border-line bg-surface">
      <header className="flex flex-col gap-2 border-b border-line px-4 py-3 sm:flex-row sm:items-center">
        <div className="min-w-0 flex-1">
          <Link href={`/assets/${item.asset.id}`} className="link font-semibold">
            {item.asset.name}
          </Link>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[12.5px] text-ink-2">
            <Code>{item.asset.code}</Code>
            <span>{item.asset.kind_label}</span>
            {item.asset.account_email && <span className="mono">{item.asset.account_email}</span>}
            {item.revision > 1 && <span>Revizyon {item.revision}</span>}
          </div>
        </div>
        <div className="flex items-center gap-4">
          <RiskTag risk={item.asset.risk} />
          <ItemStatusTag status={item.status} label={item.status_label} />
        </div>
      </header>
      <div className="px-4">
        {item.open_objection && (
          <div className="mt-3 rounded-[6px] border border-danger/25 bg-danger-tint px-3 py-2 text-[13px]">
            <div className="font-medium text-danger">Eksik bildirildi</div>
            <div className="mt-0.5">“{item.open_objection.note}”</div>
            <div className="mt-0.5 text-[12px] text-ink-2">
              {item.open_objection.actor?.name} · <span className="mono">{fmtDateTime(item.open_objection.created_at)}</span> · devredenin düzeltip yeniden teslim etmesi bekleniyor
            </div>
          </div>
        )}
        {item.requires_auditor && !item.open_objection && (
          <p className="mt-3 text-[12.5px] text-ink-2">
            Denetçi onayı zorunlu: {item.requires_auditor_reason}. Risk puanı sonradan düşse de bu zorunluluk kapanışa kadar korunur.
          </p>
        )}
        <ol className="divide-y divide-line">
          {item.checks.map((c) => (
            <CheckRow key={c.kind} c={c} required={roleHint[c.kind]} />
          ))}
        </ol>
      </div>
      {(item.allowed_actions.length > 0 || item.history.length > 0) && (
        <footer className="flex flex-col gap-3 border-t border-line px-4 py-3">
          {item.allowed_actions.length > 0 && !closed && (
            <div className="flex flex-wrap gap-2">
              {item.allowed_actions.map((a) => (
                <Button key={a} size="sm" variant={a === "missing" ? "danger" : "primary"} onClick={() => onAction(a)}>
                  {a === "deliver" && item.status === "missing" ? "Düzeltip yeniden teslim et" : ACTION_LABELS[a]}
                </Button>
              ))}
            </div>
          )}
          {mine.length > 0 && !closed && item.allowed_actions.length === 0 && (
            <p className="text-[12.5px] text-ink-2">Bu maddede sizden beklenen bir işlem yok.</p>
          )}
          {item.history.length > 0 && (
            <div>
              <button type="button" className="text-[12.5px] font-medium text-ink-2 hover:text-ink" onClick={() => setShowHistory((s) => !s)} aria-expanded={showHistory}>
                {showHistory ? "İşlem geçmişini gizle" : `İşlem geçmişi · ${item.history.length}`}
              </button>
              {showHistory && (
                <div className="mt-2">
                  <HistoryList history={item.history} />
                </div>
              )}
            </div>
          )}
        </footer>
      )}
    </section>
  );
}

function BlockerPanel({ blockers }: { blockers: Blocker[] }) {
  const general = blockers.filter((b) => !b.item_id);
  const byAsset = new Map<string, Blocker[]>();
  for (const b of blockers.filter((b) => b.item_id)) {
    const k = b.asset ?? "";
    byAsset.set(k, [...(byAsset.get(k) ?? []), b]);
  }
  return (
    <div className="rounded-[8px] border border-warn/30 bg-warn-tint px-4 py-3">
      <div className="font-medium text-warn">Paket henüz kapatılamaz · {blockers.length} eksik koşul</div>
      <ul className="mt-2 space-y-1.5 text-[13px]">
        {general.map((b, i) => (
          <li key={`g${i}`}>{b.message}</li>
        ))}
        {[...byAsset.entries()].map(([asset, list]) => (
          <li key={asset}>
            <a href={`#item-${list[0].item_id}`} className="font-medium hover:underline">
              {asset}
            </a>
            <ul className="ml-4 list-disc text-ink-2 marker:text-warn">
              {list.map((b, i) => (
                <li key={i}>{b.message}</li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function HandoverDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const me = useMe();
  const refreshMe = useRefreshMe();
  const { data: h, error, reload, setData } = useApi<HandoverDetail>(`/handovers/${id}`);
  const [pending, setPending] = useState<Pending | null>(null);
  const [confirmClose, setConfirmClose] = useState(false);
  const [closing, setClosing] = useState(false);
  const [flash, setFlash] = useState<{ tone: "ok" | "danger"; text: string; blockers?: Blocker[] } | null>(null);
  const crumbs = [{ label: me.org.name }, { href: "/handovers", label: "Devir Paketleri" }];

  useEffect(() => {
    if (h && window.location.hash) document.querySelector(window.location.hash)?.scrollIntoView();
  }, [h]);

  if (error || !h)
    return (
      <>
        <PageHeader crumbs={crumbs} title={error ? "Devir paketi" : <span className="skel inline-block h-5 w-72" />} />
        <Page>
          <Panel>{error ? <ErrorState error={error} onRetry={reload} /> : <SkeletonBlock lines={8} />}</Panel>
        </Page>
      </>
    );

  async function close() {
    setClosing(true);
    setFlash(null);
    try {
      const res = await post<HandoverDetail>(`/handovers/${id}/close`);
      setData(res);
      setFlash({ tone: "ok", text: `${res.code} kapatıldı. ${res.item_count} varlığın birincil sorumlusu artık ${res.to_user.name}.` });
      refreshMe();
    } catch (err) {
      if (err instanceof ApiError) {
        setFlash({ tone: "danger", text: err.message, blockers: (err.extra.blockers as Blocker[]) ?? undefined });
        reload();
      } else setFlash({ tone: "danger", text: "Kapanış isteği gönderilemedi." });
    } finally {
      setClosing(false);
      setConfirmClose(false);
    }
  }

  const closed = h.status === "closed";
  const today = todayIso();
  const myRoleLabel: Record<string, string> = {
    from: "Bu pakette devreden sorumlusunuz",
    to: "Bu pakette devralan sorumlusunuz",
    admin: "Organizasyon yöneticisi olarak görüntülüyorsunuz",
    it: "BT sorumlusu olarak görüntülüyorsunuz",
    auditor: "Danışman / denetçi olarak görüntülüyorsunuz",
  };

  return (
    <>
      <PageHeader
        crumbs={[...crumbs, { label: h.code }]}
        title={
          <>
            <span className="mono mr-2 align-middle text-[14px] text-ink-2">{h.code}</span>
            <span className="align-middle">{h.title}</span>
          </>
        }
        meta={
          <>
            <HandoverStatusTag status={h.status} overdue={h.overdue} overdueDays={h.overdue_days} />
            <span>{myRoleLabel[h.my_role] ?? ""}</span>
          </>
        }
        actions={
          <>
            <a href={`/api/handovers/${h.id}/report`} className="inline-flex h-8 items-center rounded-[6px] border border-line-strong bg-surface px-3 text-[13px] font-medium hover:bg-muted">
              PDF rapor
            </a>
            {h.can_close && (
              <Button variant="primary" onClick={() => setConfirmClose(true)} title={h.blockers.length ? "Eksik koşullar var; sunucu kapanışı reddedecek" : undefined}>
                Paketi kapat
              </Button>
            )}
          </>
        }
      />
      <Page>
        {flash && (
          <Alert tone={flash.tone}>
            {flash.text}
            {flash.blockers && flash.blockers.length > 0 && <span> Eksik koşullar aşağıda listelendi; sahiplikler değişmedi.</span>}
          </Alert>
        )}

        {/* Sorumluluk zinciri: devreden → devralan */}
        <section className="rounded-[8px] border border-line bg-surface">
          <div className="grid grid-cols-1 sm:grid-cols-[1fr_120px_1fr]">
            <div className="px-4 py-3">
              <div className="text-[12px] text-ink-2">Devreden</div>
              <div className="mt-0.5 text-[15px] font-semibold">
                <PersonLink user={h.from_user} />
              </div>
              <div className="mono text-ink-2">{h.from_user.email}</div>
            </div>
            <div className="relative hidden items-center sm:flex" aria-hidden="true">
              <span className="absolute left-0 right-3 top-1/2 h-px bg-line-strong" />
              <svg className="absolute right-0 top-1/2 -translate-y-1/2 text-line-strong" width="10" height="10" viewBox="0 0 10 10">
                <path d="M1 1l6 4-6 4" stroke="currentColor" strokeWidth="1.4" fill="none" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span className="relative mx-auto bg-surface px-2 text-[11.5px] text-ink-2">{h.item_count} varlık</span>
            </div>
            <div className="border-t border-line px-4 py-3 sm:border-t-0">
              <div className="text-[12px] text-ink-2">Devralan</div>
              <div className="mt-0.5 text-[15px] font-semibold">
                <PersonLink user={h.to_user} />
              </div>
              <div className="mono text-ink-2">{h.to_user.email}</div>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-px border-t border-line bg-line sm:grid-cols-4 [&>*]:bg-surface">
            <div className="px-4 py-2.5">
              <div className="text-[12px] text-ink-2">Son tarih</div>
              <div className="mono text-[13px] text-ink">{fmtDate(h.due_date)}</div>
              {!closed && <div className={cx("text-[12px]", h.overdue ? "text-danger" : "text-ink-2")}>{relDue(h.due_date, today)}</div>}
            </div>
            <div className="px-4 py-2.5">
              <div className="text-[12px] text-ink-2">Onaylanan madde</div>
              <div className="mt-1">
                <Progress done={h.progress.approved} total={h.progress.total} />
              </div>
            </div>
            <div className="px-4 py-2.5">
              <div className="text-[12px] text-ink-2">Açık eksik bildirimi</div>
              <div className={cx("num text-[13px]", h.counts.missing > 0 ? "font-semibold text-danger" : "text-ink")}>{h.counts.missing}</div>
            </div>
            <div className="px-4 py-2.5">
              <div className="text-[12px] text-ink-2">{closed ? "Kapanış" : "Oluşturma"}</div>
              <div className="mono text-[13px] text-ink">{fmtDate(closed ? h.closed_at : h.created_at)}</div>
              <div className="text-[12px] text-ink-2">{closed ? h.closed_by?.name : h.created_by?.name}</div>
            </div>
          </div>
        </section>

        {closed ? (
          <Alert tone="ok">
            Paket <span className="mono">{fmtDateTime(h.closed_at)}</span> tarihinde {h.closed_by?.name} tarafından kapatıldı. Tüm maddelerin yeni birincil sorumlusu {h.to_user.name}. Kapalı paket değiştirilemez.
          </Alert>
        ) : (
          h.blockers.length > 0 && <BlockerPanel blockers={h.blockers} />
        )}
        {!closed && h.blockers.length === 0 && <Alert tone="ok">Tüm zorunlu kontroller tamamlandı. Paket organizasyon yöneticisi tarafından kapatılabilir.</Alert>}

        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0 space-y-3">
            <h2 className="text-[14px] font-semibold">Varlık bazında kontroller</h2>
            {h.items.map((it) => (
              <ItemSection key={it.id} item={it} blockers={h.blockers} closed={closed} onAction={(a) => setPending({ item: it, action: a })} />
            ))}
          </div>
          <div className="min-w-0 space-y-4">
            <Panel title="Paket bilgisi">
              <DL
                rows={[
                  ["Paket no", <span key="c" className="mono">{h.code}</span>],
                  ["Oluşturan", <PersonLink key="u" user={h.created_by} />],
                  ["Oluşturma", <span key="d" className="mono">{fmtDateTime(h.created_at)}</span>],
                  ["Açıklama", h.description || <span className="text-ink-3">—</span>],
                ]}
              />
              <p className="mt-3 border-t border-line pt-3 text-[12px] text-ink-2">Teslim, doğrulama ve BT kontrolleri insan beyanıdır. Devirİzi üçüncü taraf platformlarda erişim vermez veya kaldırmaz.</p>
            </Panel>
            <Panel title="Süreç geçmişi" flush>
              {h.timeline.length === 0 ? <p className="px-4 py-3 text-ink-2">Kayıt yok.</p> : <AuditTimeline events={[...h.timeline].reverse()} showTarget={false} />}
            </Panel>
          </div>
        </div>
      </Page>

      {pending && (
        <ActionDialog
          hid={h.id}
          pending={pending}
          onClose={() => setPending(null)}
          onDone={(res) => {
            setPending(null);
            setData(res);
            setFlash({ tone: "ok", text: `${pending.item.asset.name}: ${pending.action === "deliver" && pending.item.status === "missing" ? "düzeltme ile yeniden teslim edildi" : ACTION_LABELS[pending.action].toLocaleLowerCase("tr-TR") + " kaydedildi"}.` });
            refreshMe();
          }}
        />
      )}
      {confirmClose && (
        <Dialog
          open
          onClose={() => setConfirmClose(false)}
          title={`${h.code} paketini kapat`}
          description="Kapanışta tüm koşullar sunucuda yeniden doğrulanır."
          footer={
            <>
              <Button onClick={() => setConfirmClose(false)}>Vazgeç</Button>
              <Button variant="primary" onClick={close} busy={closing}>
                Paketi kapat
              </Button>
            </>
          }
        >
          {h.blockers.length > 0 ? (
            <div className="space-y-3">
              <Alert tone="warn">{h.blockers.length} zorunlu koşul eksik görünüyor. Kapanış denemesi sunucu tarafından reddedilecek ve denetim kaydına “engellendi” olarak işlenecek; sahiplikler değişmez.</Alert>
            </div>
          ) : (
            <p className="text-ink-2">
              Başarılı kapanışta {h.item_count} varlığın birincil sorumluluğu <strong className="text-ink">{h.from_user.name}</strong> kişisinden <strong className="text-ink">{h.to_user.name}</strong> kişisine tek işlemde aktarılır ve paket kilitlenir.
            </p>
          )}
        </Dialog>
      )}
    </>
  );
}
