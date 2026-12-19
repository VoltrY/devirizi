"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { ErrorNotice, HandoverStatus, PageHead, RiskLevel } from "@/components/ui";
import { useApi } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { Asset, HandoverSummary, UserRef } from "@/lib/types";

type PersonView = {
  membership: { user: UserRef; role_label: string; title: string; active: boolean };
  projects: { id: number; code: string; name: string; is_lead: boolean; phase_label: string; asset_count: number }[];
  open_tasks: { project: { id: number; code: string; name: string }; title: string; kind_label: string; due_date: string | null }[];
  assets: (Asset & { ownership_kind: string })[];
  handovers: (HandoverSummary & { direction: "from" | "to" })[];
  past_ownerships: { asset: { id: number; code: string; name: string }; kind: string; until: string; reason: string }[];
};

export default function MemberDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data, error } = useApi<PersonView>(`/members/${id}`);
  if (error) return <ErrorNotice error={error} />;
  if (!data) return <p className="muted">Yükleniyor…</p>;
  const m = data.membership;

  return (
    <>
      <PageHead
        title={m.user.name}
        subline={`${m.role_label}${m.title ? ` · ${m.title}` : ""}${m.active ? "" : " · Pasif üyelik"}`}
      />

      <h2>Projeler</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Proje</th>
              <th>Aşama</th>
              <th>İlişki</th>
              <th>Varlık</th>
            </tr>
          </thead>
          <tbody>
            {data.projects.length === 0 ? (
              <tr>
                <td colSpan={4} className="empty">
                  İlişkili proje yok.
                </td>
              </tr>
            ) : (
              data.projects.map((p) => (
                <tr key={p.id}>
                  <td>
                    <Link href={`/projects/${p.id}`}>{p.name}</Link>
                  </td>
                  <td>{p.phase_label}</td>
                  <td>{p.is_lead ? "Proje sorumlusu" : "Varlık sorumlusu"}</td>
                  <td className="num">{p.asset_count}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <h2>Açık işler ve tarihler</h2>
      <div className="table-wrap">
        <table>
          <tbody>
            {data.open_tasks.length === 0 ? (
              <tr>
                <td className="empty">Sorumlu olduğu projelerde açık iş yok.</td>
              </tr>
            ) : (
              data.open_tasks.map((t, i) => (
                <tr key={i}>
                  <td>{t.title}</td>
                  <td>{t.kind_label}</td>
                  <td className="num">{formatDate(t.due_date)}</td>
                  <td>
                    <Link href={`/projects/${t.project.id}`}>{t.project.name}</Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <h2>Dijital varlıklar</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Varlık</th>
              <th>Sorumluluk</th>
              <th>Proje</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody>
            {data.assets.length === 0 ? (
              <tr>
                <td colSpan={4} className="empty">
                  Sorumlu olduğu varlık yok.
                </td>
              </tr>
            ) : (
              data.assets.map((a) => (
                <tr key={`${a.id}-${a.ownership_kind}`}>
                  <td>
                    <Link href={`/assets/${a.id}`}>{a.name}</Link>
                  </td>
                  <td>{a.ownership_kind === "primary" ? "Birincil" : "İkinci"}</td>
                  <td>{a.project.name}</td>
                  <td>
                    <RiskLevel risk={a.risk} />
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <h2>Devir paketleri</h2>
      <div className="table-wrap">
        <table>
          <tbody>
            {data.handovers.length === 0 ? (
              <tr>
                <td className="empty">Devir paketi yok.</td>
              </tr>
            ) : (
              data.handovers.map((h) => (
                <tr key={h.id}>
                  <td>
                    <Link href={`/handovers/${h.id}`}>
                      <span className="mono">{h.code}</span> · {h.title}
                    </Link>
                  </td>
                  <td>{h.direction === "from" ? `Devreden → ${h.to_user.name}` : `Devralan ← ${h.from_user.name}`}</td>
                  <td>
                    <HandoverStatus h={h} />
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {data.past_ownerships.length > 0 && (
        <>
          <h2>Geçmiş sorumluluklar</h2>
          <div className="table-wrap">
            <table>
              <tbody>
                {data.past_ownerships.map((o, i) => (
                  <tr key={i}>
                    <td>{o.asset.name}</td>
                    <td>{o.kind === "primary" ? "Birincil" : "İkinci"}</td>
                    <td className="num">{formatDate(o.until)}</td>
                    <td>{o.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
