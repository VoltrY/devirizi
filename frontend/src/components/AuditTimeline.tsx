"use client";

import Link from "next/link";
import type { AuditRow } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { cx } from "./ui";

export function auditHref(e: AuditRow): string | null {
  if (e.handover_id) return `/handovers/${e.handover_id}`;
  if (e.asset_id) return `/assets/${e.asset_id}`;
  if (e.target_type === "project" && e.target_id) return `/projects/${e.target_id}`;
  if (e.target_type === "user" && e.target_id) return `/members/${e.target_id}`;
  return null;
}

/** Dikey ince çizgi, olay başına bir satır, mono zaman damgası (DESIGN.md §6). */
export function AuditTimeline({ events, showTarget = true }: { events: AuditRow[]; showTarget?: boolean }) {
  return (
    <ol className="relative px-4 py-3">
      <span className="absolute bottom-4 left-[23px] top-4 w-px bg-line" aria-hidden="true" />
      {events.map((e) => {
        const href = auditHref(e);
        return (
          <li key={e.id} className="relative flex gap-3 py-1.5">
            <span
              className={cx(
                "relative z-10 mt-[6px] h-[9px] w-[9px] shrink-0 rounded-full border-2 border-surface",
                e.outcome === "success" ? "bg-ink-3" : "bg-danger",
              )}
              aria-hidden="true"
            />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-baseline gap-x-2">
                <span className="font-medium">{e.actor.name}</span>
                <span className={e.outcome === "success" ? "" : "text-danger"}>{e.action_label.toLocaleLowerCase("tr-TR")}</span>
                {e.outcome !== "success" && <span className="text-[12px] font-medium text-danger">· {e.outcome_label}</span>}
                <span className="mono ml-auto text-ink-3">{fmtDateTime(e.at)}</span>
              </div>
              {showTarget && e.target_label && (
                <div className="text-[12.5px] text-ink-2">
                  {href ? (
                    <Link href={href} className="link text-ink-2">
                      {e.target_label}
                    </Link>
                  ) : (
                    e.target_label
                  )}
                </div>
              )}
              {e.detail && <div className="mt-0.5 whitespace-pre-line text-[12.5px] text-ink-2">{e.detail}</div>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
