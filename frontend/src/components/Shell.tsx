"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { post, type Me } from "@/lib/api";
import { LogoMark } from "./Logo";
import { useMe } from "./session";
import { cx } from "./ui";

type NavItem = { href: string; label: string; icon: ReactNode; badge?: (me: Me) => number };

const I = {
  overview: <path d="M3 3h4v4H3zM9 3h4v4H9zM3 9h4v4H3zM9 9h4v4H9z" />,
  assets: <path d="M2.5 4.5h11M2.5 8h11M2.5 11.5h11M5 3v10" />,
  projects: <path d="M2.5 4.5h4l1 1.5h6v6.5h-11z" />,
  handovers: <path d="M2.5 5h8.5M8.5 2.5L11 5 8.5 7.5M13.5 11H5M7.5 8.5L5 11l2.5 2.5" />,
  members: <path d="M6 7a2.25 2.25 0 1 0 0-4.5A2.25 2.25 0 0 0 6 7zM2 13c0-2.2 1.8-3.75 4-3.75S10 10.8 10 13M11 7.25a1.9 1.9 0 0 0 0-3.75M12 9.5c1.3.4 2 1.6 2 3.5" />,
  notifications: <path d="M4 11V7a4 4 0 0 1 8 0v4l1 1.5H3zM6.5 14h3" />,
  audit: <path d="M8 2.5v11M4 4.5h8M4 8h8M4 11.5h5" />,
  reports: <path d="M4 2.5h5.5L12 5v8.5H4zM9.5 2.5V5H12M6 8h4M6 10.5h4" />,
  settings: <path d="M8 10a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM8 1.5v2M8 12.5v2M1.5 8h2M12.5 8h2M3.4 3.4l1.4 1.4M11.2 11.2l1.4 1.4M3.4 12.6l1.4-1.4M11.2 4.8l1.4-1.4" />,
};

function Icon({ d }: { d: ReactNode }) {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {d}
    </svg>
  );
}

const NAV: NavItem[] = [
  { href: "/", label: "Genel Bakış", icon: I.overview },
  { href: "/assets", label: "Dijital Varlıklar", icon: I.assets },
  { href: "/projects", label: "Projeler", icon: I.projects },
  { href: "/handovers", label: "Devir Paketleri", icon: I.handovers },
  { href: "/members", label: "Kurum ve Üyeler", icon: I.members },
  { href: "/notifications", label: "Bildirimler", icon: I.notifications, badge: (me) => me.unread_notifications },
  { href: "/audit", label: "Denetim Geçmişi", icon: I.audit },
  { href: "/reports", label: "Raporlar", icon: I.reports },
  { href: "/settings", label: "Ayarlar", icon: I.settings },
];

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(href + "/");
}

function initials(name: string) {
  return name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toLocaleUpperCase("tr-TR");
}

function OrgSwitcher({ me }: { me: Me }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const close = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  const many = me.organizations.length > 1;
  async function choose(id: number) {
    if (id === me.org.id) return setOpen(false);
    setBusy(true);
    try {
      await post("/auth/switch-org", { org_id: id });
      window.location.href = "/";
    } catch {
      setBusy(false);
    }
  }
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => many && setOpen((o) => !o)}
        className={cx("flex w-full items-center gap-2 rounded-[6px] border border-line bg-surface px-2.5 py-1.5 text-left", many && "hover:border-line-strong")}
        aria-haspopup={many ? "listbox" : undefined}
        aria-expanded={open}
        disabled={busy}
      >
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[12.5px] font-medium">{me.org.name}</span>
          <span className="block text-[11.5px] text-ink-2">{many ? `${me.organizations.length} kurum · değiştir` : "Kurum"}</span>
        </span>
        {many && (
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none" className="text-ink-3" aria-hidden="true">
            <path d="M3.5 4.5L6 2l2.5 2.5M3.5 7.5L6 10l2.5-2.5" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        )}
      </button>
      {open && (
        <ul role="listbox" className="absolute inset-x-0 top-full z-30 mt-1 rounded-[6px] border border-line bg-surface py-1 shadow-[0_8px_24px_rgb(32_36_33/.10)]">
          {me.organizations.map((o) => (
            <li key={o.id}>
              <button type="button" onClick={() => choose(o.id)} className="flex w-full flex-col px-2.5 py-1.5 text-left hover:bg-muted" role="option" aria-selected={o.id === me.org.id}>
                <span className={cx("text-[12.5px]", o.id === me.org.id && "font-semibold text-brand")}>{o.name}</span>
                <span className="text-[11.5px] text-ink-2">{o.role_label}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function SidebarBody({ me, onNavigate }: { me: Me; onNavigate?: () => void }) {
  const pathname = usePathname();
  const [busy, setBusy] = useState(false);
  async function logout() {
    setBusy(true);
    try {
      await post("/auth/logout");
    } finally {
      window.location.href = "/login";
    }
  }
  return (
    <div className="flex h-full flex-col">
      <div className="space-y-3 px-3 pb-3 pt-4">
        <Link href="/" className="flex items-center gap-2 px-1 text-brand" onClick={onNavigate}>
          <LogoMark size={20} />
          <span className="text-[15px] font-semibold tracking-[-0.01em] text-ink">Devirİzi</span>
        </Link>
        <OrgSwitcher me={me} />
      </div>
      <nav className="flex-1 overflow-y-auto px-2" aria-label="Ana gezinme">
        <ul className="space-y-px">
          {NAV.map((n) => {
            const active = isActive(pathname, n.href);
            const badge = n.badge?.(me) ?? 0;
            return (
              <li key={n.href}>
                <Link
                  href={n.href}
                  onClick={onNavigate}
                  aria-current={active ? "page" : undefined}
                  className={cx(
                    "flex h-8 items-center gap-2.5 rounded-[6px] px-2.5 text-[13px]",
                    active ? "bg-brand-tint font-medium text-brand" : "text-ink-2 hover:bg-surface hover:text-ink",
                  )}
                >
                  <Icon d={n.icon} />
                  <span className="flex-1">{n.label}</span>
                  {badge > 0 && <span className="num text-[11.5px] font-semibold text-brand">{badge}</span>}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <div className="border-t border-line p-3">
        <div className="flex items-center gap-2.5">
          <Link href={`/members/${me.user.id}`} onClick={onNavigate} className="flex min-w-0 flex-1 items-center gap-2.5">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-line-strong bg-surface text-[11px] font-semibold text-ink-2">
              {initials(me.user.name)}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-[12.5px] font-medium">{me.user.name}</span>
              <span className="block truncate text-[11.5px] text-ink-2">{me.role_label}</span>
            </span>
          </Link>
          <button type="button" onClick={logout} disabled={busy} className="rounded-[6px] px-2 py-1 text-[12px] text-ink-2 hover:bg-surface hover:text-danger">
            Çıkış
          </button>
        </div>
      </div>
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const me = useMe();
  const [drawer, setDrawer] = useState(false);
  const pathname = usePathname();
  useEffect(() => setDrawer(false), [pathname]);
  return (
    <div className="min-h-screen md:pl-[220px]">
      <aside className="fixed inset-y-0 left-0 hidden w-[220px] border-r border-line bg-bg md:block">
        <SidebarBody me={me} />
      </aside>
      {/* 390px: gezinme üst çubuktaki menü düğmesiyle açılan çekmece */}
      <div className="sticky top-0 z-30 flex h-12 items-center gap-2 border-b border-line bg-bg px-3 md:hidden">
        <button type="button" onClick={() => setDrawer(true)} className="flex h-8 w-8 items-center justify-center rounded-[6px] hover:bg-surface" aria-label="Menüyü aç">
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <path d="M2.5 4.5h11M2.5 8h11M2.5 11.5h11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
          </svg>
        </button>
        <Link href="/" className="flex items-center gap-2 text-brand">
          <LogoMark />
          <span className="text-[14px] font-semibold text-ink">Devirİzi</span>
        </Link>
        <span className="ml-auto truncate text-[12px] text-ink-2">{me.org.name}</span>
      </div>
      {drawer && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-ink/25" onClick={() => setDrawer(false)} />
          <aside className="absolute inset-y-0 left-0 w-[260px] max-w-[85vw] border-r border-line bg-bg">
            <SidebarBody me={me} onNavigate={() => setDrawer(false)} />
          </aside>
        </div>
      )}
      <main className="min-w-0">{children}</main>
    </div>
  );
}

/** Üst şerit (52px): breadcrumb, bağlamsal arama ve sayfanın ana aksiyonu. */
export function PageHeader({ crumbs, title, meta, actions, search }: { crumbs?: { href?: string; label: string }[]; title: ReactNode; meta?: ReactNode; actions?: ReactNode; search?: ReactNode }) {
  return (
    <>
      <div className="hidden h-[52px] items-center gap-3 border-b border-line bg-bg px-6 md:flex">
        <nav aria-label="Konum" className="flex min-w-0 items-center gap-1.5 text-[12.5px] text-ink-2">
          {(crumbs ?? []).map((c, i) => (
            <span key={i} className="flex min-w-0 items-center gap-1.5">
              {i > 0 && <span className="text-ink-3">/</span>}
              {c.href ? (
                <Link href={c.href} className="truncate hover:text-ink">
                  {c.label}
                </Link>
              ) : (
                <span className="truncate text-ink">{c.label}</span>
              )}
            </span>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2">{search}</div>
      </div>
      <div className="mx-auto max-w-[1240px] px-4 pt-5 md:px-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
          <div className="min-w-0 flex-1">
            <h1 className="text-[20px] font-semibold leading-7 tracking-[-0.01em]">{title}</h1>
            {meta && <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12.5px] text-ink-2">{meta}</div>}
          </div>
          {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
        </div>
        {search && <div className="mt-3 md:hidden">{search}</div>}
      </div>
    </>
  );
}

export function Page({ children }: { children: ReactNode }) {
  return <div className="mx-auto max-w-[1240px] space-y-4 px-4 pb-12 pt-4 md:px-6">{children}</div>;
}
