"use client";

import { Suspense, useEffect, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api, ApiError, post } from "@/lib/api";
import { Logo } from "@/components/Logo";
import { Alert, Button, Field, inputCls } from "@/components/ui";

// Yalnızca sentetik demo verisi (backend/app/seed.py). Parolalar sunucuda Argon2 ile hashlenir.
const DEMO = [
  ["deniz@kkyt.example", "Organizasyon yöneticisi"],
  ["ece@kkyt.example", "Devreden (eski dönem başkanı)"],
  ["mert@kkyt.example", "Devralan (yeni dönem başkanı)"],
  ["selin@kkyt.example", "BT sorumlusu"],
  ["can@kkyt.example", "Danışman / denetçi"],
  ["ada@kkyt.example", "Ekip üyesi"],
];

function safeNext(v: string | null): string {
  return v && v.startsWith("/") && !v.startsWith("//") && !v.startsWith("/login") ? v : "/";
}

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    // Zaten oturum varsa doğrudan çalışma alanına geç
    api("/auth/me")
      .then(() => router.replace(next))
      .catch(() => {});
  }, [next, router]);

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
      setError(err instanceof ApiError ? err.message : "Giriş yapılamadı.");
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center px-4 pt-[12vh]">
      <div className="w-full max-w-[380px]">
        <div className="mb-8">
          <Logo size={22} />
        </div>
        <h1 className="text-[20px] font-semibold tracking-[-0.01em]">Oturum aç</h1>
        <p className="mt-1 text-ink-2">Kurumunuzun dijital varlık ve devir kayıtlarına erişmek için giriş yapın.</p>

        <form onSubmit={submit} className="mt-6 space-y-4 rounded-[8px] border border-line bg-surface p-5" noValidate>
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

        <details className="mt-6 rounded-[8px] border border-line bg-surface">
          <summary className="cursor-pointer select-none px-4 py-2.5 text-[12.5px] font-medium text-ink-2">Demo hesapları (sentetik veri)</summary>
          <div className="border-t border-line px-4 py-2">
            <p className="py-1 text-[12px] text-ink-2">
              Tüm hesapların parolası <span className="mono text-ink">Demo1234!</span> — ayrıntılar README’de.
            </p>
            <ul className="divide-y divide-line">
              {DEMO.map(([mail, role]) => (
                <li key={mail}>
                  <button type="button" className="flex w-full items-center justify-between gap-3 py-1.5 text-left hover:text-brand" onClick={() => { setEmail(mail); setPassword("Demo1234!"); }}>
                    <span className="mono text-ink">{mail}</span>
                    <span className="text-[12px] text-ink-2">{role}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </details>
        <p className="mt-6 text-[12px] leading-5 text-ink-3">
          Devirİzi üçüncü taraf platformlardaki erişimleri kaldırmaz; kayıtlı kontroller insan beyanına dayanır. Parola veya erişim anahtarı saklanmaz.
        </p>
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
