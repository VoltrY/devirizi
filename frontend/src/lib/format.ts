// DESIGN.md §10: tarih 30.11.2026, saatli kayıt 30.11.2026 14:05 (Europe/Istanbul)

const TZ = "Europe/Istanbul";

function parse(v: string): Date {
  // Yalnız tarih ("2026-11-30") yerel gün olarak okunur, saat dilimi kayması olmaz
  if (/^\d{4}-\d{2}-\d{2}$/.test(v)) {
    const [y, m, d] = v.split("-").map(Number);
    return new Date(Date.UTC(y, m - 1, d, 12));
  }
  return new Date(v);
}

export function fmtDate(v: string | null | undefined): string {
  if (!v) return "—";
  return new Intl.DateTimeFormat("tr-TR", { timeZone: TZ, day: "2-digit", month: "2-digit", year: "numeric" }).format(parse(v));
}

export function fmtDateTime(v: string | null | undefined): string {
  if (!v) return "—";
  const d = parse(v);
  const date = fmtDate(v);
  const time = new Intl.DateTimeFormat("tr-TR", { timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false }).format(d);
  return `${date} ${time}`;
}

export function daysBetween(from: string, to: string): number {
  return Math.round((parse(to).getTime() - parse(from).getTime()) / 86400000);
}

export function daysSince(v: string | null, today: string): number | null {
  if (!v) return null;
  return daysBetween(v, today);
}

export function todayIso(): string {
  const parts = new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
  return parts;
}

export function relDue(due: string, today: string): string {
  const d = daysBetween(today, due);
  if (d === 0) return "bugün";
  if (d > 0) return `${d} gün kaldı`;
  return `${-d} gün gecikti`;
}

export const ACTION_LABELS: Record<string, string> = {
  deliver: "Teslim beyanı ver",
  accept: "Teslimi doğrula",
  missing: "Eksik bildir",
  it_removal: "Erişimin kaldırıldığını onayla (manuel)",
  auditor: "Denetçi onayı ver",
};

export const ACTION_SHORT: Record<string, string> = {
  deliver: "Teslim beyanı",
  accept: "Doğrulama",
  missing: "Eksik bildirimi",
  it_removal: "BT onayı",
  auditor: "Denetçi onayı",
};
