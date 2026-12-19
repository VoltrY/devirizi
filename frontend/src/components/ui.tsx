import type { ReactNode } from "react";
import type { ApiError } from "@/lib/api";
import type { HandoverSummary, Risk } from "@/lib/types";

const ITEM_TONE: Record<string, string> = { pending: "warn", delivered: "info", missing: "danger", approved: "ok" };

export function ItemStatus({ status, label }: { status: string; label: string }) {
  return <span className={`status ${ITEM_TONE[status] ?? "neutral"}`}>{label}</span>;
}

export function HandoverStatus({ h }: { h: Pick<HandoverSummary, "status" | "overdue" | "overdue_days"> }) {
  if (h.status === "closed") return <span className="status ok">Kapalı</span>;
  if (h.overdue) return <span className="status danger">Gecikmiş ({h.overdue_days} gün)</span>;
  return <span className="status info">Açık</span>;
}

export function RiskLevel({ risk }: { risk: Risk }) {
  const tone = risk.level === "high" ? "danger" : risk.level === "medium" ? "warn" : "ok";
  return (
    <span className={`status ${tone}`}>
      <span className="num">{risk.score}</span> {risk.level_label}
    </span>
  );
}

export function PageHead({ title, subline, children }: { title: ReactNode; subline?: ReactNode; children?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {subline && <p className="subline">{subline}</p>}
      </div>
      {children && <div className="actions">{children}</div>}
    </div>
  );
}

export function ErrorNotice({ error, onRetry }: { error: ApiError | null; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <div className="notice error" role="alert">
      {error.message}
      {error.blockers.length > 0 && (
        <ul className="blockers">
          {error.blockers.map((b, i) => (
            <li key={i}>
              {b.asset ? `${b.asset}: ` : ""}
              {b.message}
            </li>
          ))}
        </ul>
      )}
      {onRetry && (
        <>
          {" "}
          <button type="button" className="link" onClick={onRetry}>
            Tekrar dene
          </button>
        </>
      )}
    </div>
  );
}

export function TableState({ cols, loading, empty }: { cols: number; loading: boolean; empty: ReactNode }) {
  return (
    <tr className={loading ? "loading" : undefined}>
      <td colSpan={cols} className="empty">
        {loading ? "Yükleniyor…" : empty}
      </td>
    </tr>
  );
}
