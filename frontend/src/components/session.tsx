"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { api, ApiError, type Me } from "@/lib/api";

type SessionCtx = { me: Me; refresh: () => void };

const Ctx = createContext<SessionCtx | null>(null);

export function useMe(): Me {
  const c = useContext(Ctx);
  if (!c) throw new Error("useMe yalnızca oturum açılmış alanda kullanılabilir");
  return c.me;
}

export function useRefreshMe(): () => void {
  return useContext(Ctx)?.refresh ?? (() => {});
}

/** Oturum yoksa giriş sayfasına yönlendirir; kurum verisi oturumsuz hiç çizilmez. */
export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const router = useRouter();
  const pathname = usePathname();

  const load = useCallback(() => {
    api<Me>("/auth/me")
      .then((m) => {
        setMe(m);
        setError(null);
      })
      .catch((e: ApiError) => {
        if (e.status === 401 || e.status === 403) {
          router.replace(`/login?next=${encodeURIComponent(window.location.pathname + window.location.search)}`);
        } else {
          setError(e);
        }
      });
  }, [router]);

  useEffect(load, [load]);
  // Sayfa değişiminde okunmamış bildirim sayısı ve rol güncel tutulur
  useEffect(() => {
    if (me) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname]);

  if (error) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 p-6 text-center">
        <p className="font-medium text-danger">Sunucuya ulaşılamadı</p>
        <p className="max-w-md text-ink-2">{error.message}</p>
        <button className="link" onClick={load}>
          Tekrar dene
        </button>
      </div>
    );
  }
  if (!me) {
    return (
      <div className="flex min-h-screen items-center justify-center text-ink-2" aria-busy="true">
        Oturum doğrulanıyor…
      </div>
    );
  }
  return <Ctx.Provider value={{ me, refresh: load }}>{children}</Ctx.Provider>;
}
