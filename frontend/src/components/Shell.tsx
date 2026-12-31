"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import type { Me } from "@/lib/types";

const MeContext = createContext<{ me: Me; refreshMe: () => Promise<void> } | null>(null);

export function useMe() {
  const ctx = useContext(MeContext);
  if (!ctx) throw new Error("useMe yalnız uygulama kabuğu içinde kullanılabilir");
  return ctx;
}

export default function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  async function refreshMe() {
    setMe(await api<Me>("/auth/me"));
  }

  useEffect(() => {
    refreshMe().catch(() => router.replace("/login"));
  }, [router]);

  useEffect(() => {
    setMenuOpen(false);
    if (me) refreshMe().catch(() => undefined);
    // Sayfa değişiminde okunmamış bildirim sayısı yenilenir
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname]);

  if (!me) return null;

  const nav = [
    { href: "/", label: "Genel bakış" },
    { href: "/projects", label: "Projeler" },
    { href: "/assets", label: "Dijital varlıklar" },
    { href: "/handovers", label: "Devir paketleri" },
    { href: "/members", label: "Kurum ve üyeler" },
    { href: "/integrations", label: "Entegrasyonlar" },
    { href: "/notifications", label: "Bildirimler", count: me.unread_notifications },
    ...(me.permissions.view_audit ? [{ href: "/audit", label: "Denetim geçmişi" }] : []),
    { href: "/help", label: "Yardım" },
  ];
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  async function logout() {
    await api("/auth/logout", { method: "POST" }).catch(() => undefined);
    router.replace("/login");
  }

  async function switchOrg(orgId: number) {
    await api("/auth/switch-org", { method: "POST", body: { org_id: orgId } });
    window.location.href = "/";
  }

  return (
    <MeContext.Provider value={{ me, refreshMe }}>
      <div className="shell">
        <header className="topbar">
          <Link href="/">
            <Image src="/logo.png" alt="Devirİzi" width={96} height={20} unoptimized priority />
          </Link>
          <button type="button" aria-expanded={menuOpen} aria-controls="sidebar" onClick={() => setMenuOpen(!menuOpen)}>
            Menü
          </button>
        </header>
        <aside id="sidebar" className={`sidebar${menuOpen ? " open" : ""}`}>
          <Link href="/">
            <Image src="/logo.png" alt="Devirİzi" width={105} height={22} unoptimized priority />
          </Link>
          {me.organizations.length > 1 ? (
            <label>
              <span className="hint">Kurum</span>
              <select value={me.org.id} onChange={(e) => switchOrg(Number(e.target.value))}>
                {me.organizations.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.name}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <div className="muted">{me.org.name}</div>
          )}
          <nav aria-label="Ana gezinme">
            {nav.map((n) => (
              <Link key={n.href} href={n.href} aria-current={isActive(n.href) ? "page" : undefined}>
                {n.label}
                {n.count ? <span className="num">{n.count}</span> : null}
              </Link>
            ))}
          </nav>
          <div className="user">
            <div>{me.user.name}</div>
            <div className="muted">{me.role_label}</div>
            <button type="button" className="link" onClick={logout}>
              Çıkış
            </button>
          </div>
        </aside>
        <main>{children}</main>
      </div>
    </MeContext.Provider>
  );
}
