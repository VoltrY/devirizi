"use client";

import Link from "next/link";
import { useEffect, useRef, type ButtonHTMLAttributes, type ReactNode } from "react";
import type { ApiError, ItemStatus, Risk, UserRef } from "@/lib/api";

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

// --- Buton (DESIGN.md §6: 32px; birincil / ikincil / tehlikeli) ----------------------------

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger" | "ghost";
  size?: "md" | "sm";
  busy?: boolean;
};

export function Button({ variant = "secondary", size = "md", busy, className, children, disabled, ...rest }: BtnProps) {
  return (
    <button
      {...rest}
      disabled={disabled || busy}
      className={cx(
        "inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-[6px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50",
        size === "md" ? "h-8 px-3 text-[13px]" : "h-7 px-2.5 text-[12.5px]",
        variant === "primary" && "bg-brand text-white hover:bg-brand-hover",
        variant === "secondary" && "border border-line-strong bg-surface text-ink hover:bg-muted",
        variant === "danger" && "border border-line-strong bg-surface text-danger hover:bg-danger-tint",
        variant === "ghost" && "text-ink-2 hover:bg-muted hover:text-ink",
        className,
      )}
    >
      {busy ? "İşleniyor…" : children}
    </button>
  );
}

export function ButtonLink({ href, children, variant = "secondary" }: { href: string; children: ReactNode; variant?: "primary" | "secondary" }) {
  return (
    <Link
      href={href}
      className={cx(
        "inline-flex h-8 items-center justify-center gap-1.5 whitespace-nowrap rounded-[6px] px-3 text-[13px] font-medium transition-colors",
        variant === "primary" ? "bg-brand text-white hover:bg-brand-hover" : "border border-line-strong bg-surface hover:bg-muted",
      )}
    >
      {children}
    </Link>
  );
}

// --- Durum etiketleri (nokta + metin; renkli zemin yalnız kritik durumda) ----------------

type Tone = "ok" | "warn" | "danger" | "info" | "neutral";

const DOT: Record<Tone, string> = {
  ok: "bg-ok",
  warn: "bg-warn",
  danger: "bg-danger",
  info: "bg-info",
  neutral: "bg-ink-3",
};
const TXT: Record<Tone, string> = {
  ok: "text-ok",
  warn: "text-warn",
  danger: "text-danger",
  info: "text-info",
  neutral: "text-ink-2",
};

export function Status({ tone, children, strong }: { tone: Tone; children: ReactNode; strong?: boolean }) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 whitespace-nowrap text-[12.5px] font-medium",
        TXT[tone],
        strong && tone === "danger" && "rounded-[4px] bg-danger-tint px-1.5 py-px",
        strong && tone === "warn" && "rounded-[4px] bg-warn-tint px-1.5 py-px",
      )}
    >
      <span className={cx("h-1.5 w-1.5 shrink-0 rounded-full", DOT[tone])} />
      {children}
    </span>
  );
}

export const ITEM_TONE: Record<ItemStatus, Tone> = { pending: "warn", delivered: "info", missing: "danger", approved: "ok" };

export function ItemStatusTag({ status, label }: { status: ItemStatus; label: string }) {
  return (
    <Status tone={ITEM_TONE[status]} strong={status === "missing"}>
      {label}
    </Status>
  );
}

export function HandoverStatusTag({ status, overdue, overdueDays }: { status: "open" | "closed"; overdue?: boolean; overdueDays?: number }) {
  if (status === "closed") return <Status tone="ok">Kapalı</Status>;
  if (overdue)
    return (
      <Status tone="danger" strong>
        Gecikmiş{overdueDays ? ` · ${overdueDays} gün` : ""}
      </Status>
    );
  return <Status tone="info">Açık</Status>;
}

const RISK_TONE: Record<Risk["level"], Tone> = { low: "ok", medium: "warn", high: "danger" };

export function RiskTag({ risk, compact }: { risk: Risk; compact?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="num w-6 text-right text-[13px] font-medium text-ink">{risk.score}</span>
      <Status tone={RISK_TONE[risk.level]} strong={risk.level === "high"}>
        {compact ? risk.level_label : risk.level_label}
      </Status>
    </span>
  );
}

export function RiskBreakdown({ risk }: { risk: Risk }) {
  return (
    <div>
      <div className="flex items-baseline gap-3 border-b border-line pb-3">
        <span className="num text-[28px] font-semibold leading-none">{risk.score}</span>
        <span className="text-ink-2">/ 100</span>
        <span className="ml-auto">
          <Status tone={RISK_TONE[risk.level]} strong={risk.level === "high"}>
            {risk.level_label} risk
          </Status>
        </span>
      </div>
      <ul className="divide-y divide-line">
        {risk.factors.map((f) => (
          <li key={f.code} className={cx("flex items-start gap-3 py-2 text-[13px]", !f.applies && "text-ink-3")}>
            <span className={cx("num w-8 shrink-0 text-right font-medium", f.applies ? "text-ink" : "text-ink-3")}>
              {f.applies ? `+${f.points}` : "0"}
            </span>
            <span className="min-w-0">{f.label}</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-[12px] text-ink-2">
        Kural tabanlı puandır; bir güvenlik kararı değil, kontrol önceliği önerisidir. 0–39 düşük, 40–69 orta, 70–100 yüksek.
      </p>
    </div>
  );
}

// --- Bağlantılar --------------------------------------------------------------------------

export function PersonLink({ user, muted }: { user: UserRef | null | undefined; muted?: boolean }) {
  if (!user) return <span className="text-ink-3">—</span>;
  return (
    <Link href={`/members/${user.id}`} className={cx("link", muted && "text-ink-2")} onClick={(e) => e.stopPropagation()}>
      {user.name}
      {user.active === false && <span className="ml-1 text-[11.5px] text-danger no-underline">(pasif)</span>}
    </Link>
  );
}

export function Code({ children }: { children: ReactNode }) {
  return <span className="mono text-ink-2">{children}</span>;
}

// --- Yerleşim parçaları ---------------------------------------------------------------------

export function Panel({ title, actions, children, className, flush }: { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; flush?: boolean }) {
  return (
    <section className={cx("rounded-[8px] border border-line bg-surface", className)}>
      {(title || actions) && (
        <header className="flex min-h-11 items-center gap-3 border-b border-line px-4 py-2">
          <h2 className="text-[14px] font-semibold">{title}</h2>
          <div className="ml-auto flex items-center gap-2">{actions}</div>
        </header>
      )}
      <div className={flush ? "" : "p-4"}>{children}</div>
    </section>
  );
}

export function TableWrap({ children }: { children: ReactNode }) {
  return <div className="overflow-x-auto">{children}</div>;
}

export function DL({ rows }: { rows: [ReactNode, ReactNode][] }) {
  return (
    <dl className="divide-y divide-line">
      {rows.map(([k, v], i) => (
        <div key={i} className="flex flex-col gap-0.5 py-2 sm:flex-row sm:gap-3">
          <dt className="shrink-0 text-[12.5px] text-ink-2 sm:w-[140px]">{k}</dt>
          <dd className="min-w-0 break-words">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

// --- Durum ekranları (DESIGN.md §7) --------------------------------------------------------

export function SkeletonRows({ rows = 6, cols = 5 }: { rows?: number; cols?: number }) {
  return (
    <table className="tbl" aria-busy="true" aria-label="Yükleniyor">
      <tbody>
        {Array.from({ length: rows }).map((_, r) => (
          <tr key={r}>
            {Array.from({ length: cols }).map((_, c) => (
              <td key={c}>
                <div className="skel" style={{ width: `${[70, 45, 55, 35, 60][(r + c) % 5]}%` }} />
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function SkeletonBlock({ lines = 4 }: { lines?: number }) {
  return (
    <div className="space-y-3 p-4" aria-busy="true" aria-label="Yükleniyor">
      {Array.from({ length: lines }).map((_, i) => (
        <div key={i} className="skel" style={{ width: `${[80, 55, 65, 40][i % 4]}%` }} />
      ))}
    </div>
  );
}

export function Empty({ title, action }: { title: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 px-4 py-10 text-center">
      <p className="text-ink-2">{title}</p>
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  if (error.status === 403) return <Unauthorized message={error.message} />;
  if (error.status === 404) return <NotFound message={error.message} />;
  return (
    <div className="flex flex-col items-center gap-3 px-4 py-10 text-center" role="alert">
      <p className="font-medium text-danger">İçerik yüklenemedi</p>
      <p className="max-w-md text-ink-2">{error.message}</p>
      {onRetry && <Button onClick={onRetry}>Tekrar dene</Button>}
    </div>
  );
}

export function Unauthorized({ message, need }: { message?: string; need?: string }) {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center gap-2 px-4 py-12 text-center">
      <p className="font-medium">Bu sayfayı görüntüleme yetkiniz yok</p>
      <p className="text-ink-2">{message ?? "Bu işlem rolünüz için açık değil."}</p>
      <p className="text-[12.5px] text-ink-2">
        {need ?? "Erişim gerekiyorsa kurumunuzun organizasyon yöneticisinden rol değişikliği isteyebilirsiniz."}
      </p>
    </div>
  );
}

export function NotFound({ message }: { message?: string }) {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center gap-2 px-4 py-12 text-center">
      <p className="font-medium">Kayıt bulunamadı</p>
      <p className="text-ink-2">{message ?? "Aradığınız kayıt bu kurumda yok veya görme yetkiniz bulunmuyor."}</p>
      <Link href="/" className="link mt-1">
        Genel Bakış’a dön
      </Link>
    </div>
  );
}

export function Alert({ tone = "danger", children }: { tone?: "danger" | "ok" | "warn" | "info"; children: ReactNode }) {
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={cx(
        "rounded-[6px] border px-3 py-2 text-[13px]",
        tone === "danger" && "border-danger/30 bg-danger-tint text-danger",
        tone === "ok" && "border-ok/30 bg-ok-tint text-ok",
        tone === "warn" && "border-warn/30 bg-warn-tint text-warn",
        tone === "info" && "border-info/30 bg-info-tint text-info",
      )}
    >
      {children}
    </div>
  );
}

// --- Form ---------------------------------------------------------------------------------

export function Field({ label, required, help, error, children }: { label: string; required?: boolean; help?: string; error?: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-[12.5px] font-medium">
        {label}
        {required && <span className="ml-0.5 text-danger">*</span>}
      </span>
      {children}
      {error ? <span className="text-[12px] text-danger">{error}</span> : help ? <span className="text-[12px] text-ink-2">{help}</span> : null}
    </label>
  );
}

export const inputCls =
  "h-8 w-full rounded-[6px] border border-line-strong bg-surface px-2.5 text-[13px] outline-none placeholder:text-ink-3 focus:border-brand";
export const textareaCls =
  "w-full rounded-[6px] border border-line-strong bg-surface px-2.5 py-1.5 text-[13px] outline-none placeholder:text-ink-3 focus:border-brand";

// --- Diyalog (en fazla 520px) ------------------------------------------------------------

export function Dialog({ open, onClose, title, description, children, footer, wide }: { open: boolean; onClose: () => void; title: string; description?: ReactNode; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    const first = ref.current?.querySelector<HTMLElement>("input, select, textarea, button");
    first?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-ink/25 sm:items-center sm:p-4" onMouseDown={onClose}>
      <div
        ref={ref}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onMouseDown={(e) => e.stopPropagation()}
        className={cx(
          "flex max-h-[92vh] w-full flex-col rounded-t-[8px] bg-surface shadow-[0_8px_24px_rgb(32_36_33/.10)] sm:rounded-[8px]",
          wide ? "sm:max-w-[640px]" : "sm:max-w-[520px]",
        )}
      >
        <div className="border-b border-line px-5 py-3.5">
          <h2 className="text-[15px] font-semibold">{title}</h2>
          {description && <p className="mt-0.5 text-[12.5px] text-ink-2">{description}</p>}
        </div>
        <div className="overflow-y-auto px-5 py-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-line px-5 py-3">{footer}</div>}
      </div>
    </div>
  );
}

// --- Segment filtresi --------------------------------------------------------------------

export function Segmented<T extends string>({ value, onChange, options }: { value: T; onChange: (v: T) => void; options: { value: T; label: string; count?: number }[] }) {
  return (
    <div className="inline-flex h-8 shrink-0 items-center rounded-[6px] border border-line-strong bg-surface p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          onClick={() => onChange(o.value)}
          className={cx(
            "h-full rounded-[4px] px-2.5 text-[12.5px] font-medium",
            value === o.value ? "bg-brand-tint text-brand" : "text-ink-2 hover:text-ink",
          )}
        >
          {o.label}
          {o.count !== undefined && <span className="num ml-1 text-ink-3">{o.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function SearchInput({ value, onChange, placeholder }: { value: string; onChange: (v: string) => void; placeholder: string }) {
  return (
    <div className="relative w-full sm:w-64">
      <svg className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-3" width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
        <circle cx="7" cy="7" r="4.75" stroke="currentColor" strokeWidth="1.5" />
        <path d="M10.5 10.5L13.5 13.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
      <input type="search" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} aria-label={placeholder} className={cx(inputCls, "pl-8")} />
    </div>
  );
}

export function Progress({ done, total }: { done: number; total: number }) {
  const pct = total ? Math.round((done / total) * 100) : 0;
  return (
    <span className="inline-flex items-center gap-2">
      <span className="relative h-1.5 w-20 overflow-hidden rounded-full bg-line" aria-hidden="true">
        <span className="absolute inset-y-0 left-0 rounded-full bg-ok" style={{ width: `${pct}%` }} />
      </span>
      <span className="num text-[12.5px] text-ink-2">
        {done}/{total}
      </span>
    </span>
  );
}
