"use client";

import { Suspense, useEffect, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api, ApiError, post } from "@/lib/api";
import { Logo } from "@/components/Logo";
import { Alert, Button, Field, cx, inputCls } from "@/components/ui";

// Demo hesapları backend'den gelir (GET /api/auth/demo-accounts). Uç yalnız APP_ENV=development
// veya test ortamında açıktır; canlı ortamda 404 döner ve bu bölüm hiç görünmez.
// Tek tıkla giriş POST /api/auth/demo-login ile yapılır; parola istemciye gönderilmez.
type DemoAccount = { email: string; name: string; org: string; role: string; role_label: string; title: string };

function safeNext(v: string | null): string {
  return v && v.startsWith("/") && !v.startsWith("//") && !v.startsWith("/login") ? v : "/";
}

function DemoAccounts({ onLogin, busyEmail }: { onLogin: (email: string) => void; busyEmail: string | null }) {
  const [rows, setRows] = useState<DemoAccount[] | null>(null);
  useEffect(() => {
    api<DemoAccount[]>("/auth/demo-accounts")
      .then(setRows)
      .catch(() => setRows([]));
  }, []);
  if (!rows || rows.length === 0) return null;
  const orgs = Array.from(new Set(rows.map((r) => r.org)));
  return (
    <section aria-labelledby="demo-baslik" className="border-t border-ink pt-3">
      <h2 id="demo-baslik" className="text-[15px] font-semibold">
        Demo hesabıyla gir
      </h2>
      <p className="mt-1 text-[13px] text-ink-2">Sentetik seed verisi. Bir kişiye tıklayın, o rolle oturum açılır.</p>
      {orgs.map((org) => (
        <div key={org} className="mt-4">
          <h3 className="text-[12.5px] font-medium text-ink-2">{org}</h3>
          <ul className="mt-1 divide-y divide-line border-y border-line">
            {rows
              .filter((r) => r.org === org)
              .map((r) => {
                const busy = busyEmail === r.email;
                return (
                  <li key={r.email}>
                    <button
                      type="button"
                      onClick={() => onLogin(r.email)}
                      disabled={busyEmail !== null}
                      className={cx(
                        "group flex w-full items-center gap-4 py-2.5 text-left transition-colors hover:bg-muted focus-visible:bg-muted disabled:cursor-wait",
                        busy && "bg-muted",
                      )}
                    >
                      <span className="min-w-0 flex-1 pl-1">
                        <span className="block font-semibold text-ink">{r.name}</span>
                        <span className="block truncate text-[12.5px] text-ink-2">
                          <span className="sm:hidden">{r.role_label}</span>
                          <span className="hidden sm:inline">{r.title || r.role_label}</span>
                        </span>
                      </span>
                      <span className="hidden shrink-0 text-right sm:block">
                        <span className="block text-[12.5px] font-medium text-ink">{r.role_label}</span>
                        <span className="mono block text-ink-3">{r.email}</span>
                      </span>
                      <span className="w-14 shrink-0 pr-1 text-right text-[12.5px] font-semibold text-brand group-hover:underline">
                        {busy ? "Açılıyor" : "Gir"}
                      </span>
                    </button>
                  </li>
                );
              })}
          </ul>
        </div>
      ))}
    </section>
  );
}

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [demoBusy, setDemoBusy] = useState<string | null>(null);

  useEffect(() => {
    // Zaten oturum varsa doğrudan çalışma alanına geç
    api("/auth/me")
      .then(() => router.replace(next))
      .catch(() => {});
  }, [next, router]);

  function hata(err: unknown) {
    return err instanceof ApiError ? err.message : "Sunucuya ulaşılamadı. Bağlantınızı kontrol edip tekrar deneyin.";
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError("E-posta ve parola zorunludur.");
      return;
    }
    setBusy(true);
    try {
      await post("/auth/login", { email: email.trim(), password });
      router.replace(next);
    } catch (err) {
      setError(hata(err));
      setBusy(false);
    }
  }

  async function demoLogin(mail: string) {
    setError(null);
    setDemoBusy(mail);
    try {
      await post("/auth/demo-login", { email: mail });
      router.replace(next);
    } catch (err) {
      setError(hata(err));
      setDemoBusy(null);
    }
  }

  return (
    <div className="min-h-screen bg-surface">
      <div className="mx-auto grid max-w-[1040px] gap-x-16 gap-y-12 px-5 pb-16 pt-12 md:grid-cols-[360px_minmax(0,1fr)] md:px-8 md:pt-20">
        <div>
          <Logo height={30} />
          <h1 className="mt-10 text-[24px] font-semibold leading-8">Oturum aç</h1>
          <p className="mt-1 text-ink-2">Kurumunuzun dijital varlık ve devir kayıtlarına erişmek için giriş yapın.</p>

          <form onSubmit={submit} className="mt-6 space-y-4" noValidate>
            {error && <Alert>{error}</Alert>}
            <Field label="E-posta" required>
              <input className={inputCls} type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="ad@kurum.example" />
            </Field>
            <Field label="Parola" required>
              <input className={inputCls} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <Button type="submit" variant="primary" className="w-full" busy={busy}>
              Giriş yap
            </Button>
          </form>
          <p className="mt-8 text-[12.5px] leading-5 text-ink-2">
            Devirİzi üçüncü taraf platformlardaki erişimleri kaldırmaz; kayıtlı kontroller insan beyanına dayanır. Parola veya erişim anahtarı saklanmaz.
          </p>
        </div>
        <div className="md:pt-[72px]">
          <DemoAccounts onLogin={demoLogin} busyEmail={demoBusy} />
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
