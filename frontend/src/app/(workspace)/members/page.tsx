"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, patch, type MemberRow } from "@/lib/api";
import { AddMember, EditMembership } from "@/components/MemberDialogs";
import { fmtDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Page, PageHeader } from "@/components/Shell";
import { useMe } from "@/components/session";
import { Alert, Button, Code, Dialog, Empty, ErrorState, Field, Panel, SkeletonRows, Status, TableWrap, cx, inputCls, textareaCls } from "@/components/ui";

function OrgPanel() {
  const me = useMe();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(me.org.name);
  const [desc, setDesc] = useState(me.org.description);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function save() {
    setBusy(true);
    setError(null);
    try {
      await patch("/org", { name, description: desc });
      window.location.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Kaydedilemedi.");
      setBusy(false);
    }
  }
  return (
    <Panel title="Kurum" actions={me.permissions.edit_org ? <Button size="sm" onClick={() => setEditing(true)}>Düzenle</Button> : undefined}>
      <div className="font-medium">{me.org.name}</div>
      <p className="mt-0.5 text-ink-2">{me.org.description}</p>
      {editing && (
        <Dialog
          open
          onClose={() => setEditing(false)}
          title="Kurum bilgileri"
          footer={
            <>
              <Button onClick={() => setEditing(false)}>Vazgeç</Button>
              <Button variant="primary" busy={busy} onClick={save}>
                Kaydet
              </Button>
            </>
          }
        >
          <div className="space-y-4">
            {error && <Alert>{error}</Alert>}
            <Field label="Kurum adı" required>
              <input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} />
            </Field>
            <Field label="Açıklama">
              <textarea className={textareaCls} rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} />
            </Field>
          </div>
        </Dialog>
      )}
    </Panel>
  );
}

export default function MembersPage() {
  const me = useMe();
  const router = useRouter();
  const { data, error, reload } = useApi<MemberRow[]>("/members");
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<MemberRow | null>(null);
  const [flash, setFlash] = useState<string | null>(null);

  return (
    <>
      <PageHeader
        crumbs={[{ label: me.org.name }, { label: "Kurum ve Üyeler" }]}
        title="Kurum ve Üyeler"
        meta={data ? <span className="num">{data.filter((m) => m.active).length} aktif üye · {data.length} toplam</span> : null}
        actions={me.permissions.manage_members ? <Button variant="primary" onClick={() => setAdding(true)}>Üye ekle</Button> : undefined}
      />
      <Page>
        {flash && <Alert tone="ok">{flash}</Alert>}
        <OrgPanel />
        <Panel title="Üyeler" flush>
          {error ? (
            <ErrorState error={error} onRetry={reload} />
          ) : !data ? (
            <SkeletonRows rows={6} cols={5} />
          ) : data.length === 0 ? (
            <Empty title="Üye yok." />
          ) : (
            <TableWrap>
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Üye</th>
                    <th>Rol</th>
                    <th className="hide-sm text-right">Birincil varlık</th>
                    <th className="hide-sm text-right">Açık devir</th>
                    <th className="hide-sm">Katılım</th>
                    <th>Durum</th>
                    {me.permissions.manage_members && <th className="w-px" />}
                  </tr>
                </thead>
                <tbody>
                  {data.map((m) => (
                    <tr key={m.id} className={cx("row-link", !m.active && "text-ink-3")} onClick={() => router.push(`/members/${m.user.id}`)}>
                      <td>
                        <div className="font-medium">{m.user.name}</div>
                        <span className="mono text-ink-2">{m.user.email}</span>
                      </td>
                      <td>
                        <div>{m.role_label}</div>
                        {m.title && <div className="text-[12px] text-ink-2">{m.title}</div>}
                      </td>
                      <td className="hide-sm num text-right">{m.primary_asset_count}</td>
                      <td className="hide-sm num text-right">{m.open_handover_count}</td>
                      <td className="hide-sm">
                        <Code>{fmtDate(m.joined_at)}</Code>
                      </td>
                      <td>{m.active ? <Status tone="ok">Aktif</Status> : <Status tone="neutral">Pasif</Status>}</td>
                      {me.permissions.manage_members && (
                        <td onClick={(e) => e.stopPropagation()}>
                          <Button size="sm" variant="ghost" onClick={() => setEditing(m)}>
                            Düzenle
                          </Button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
          )}
        </Panel>
        <p className="text-[12.5px] text-ink-2">
          Roller: <strong className="font-medium text-ink">Yönetici</strong> üye, proje, varlık ve devir paketlerini yönetir ve paketi kapatır. <strong className="font-medium text-ink">BT sorumlusu</strong> eski erişimin kaldırıldığını manuel onaylar.{" "}
          <strong className="font-medium text-ink">Danışman/denetçi</strong> yüksek riskli maddelerde ek onay verir ve denetim geçmişini görür. Devreden ve devralan rolleri pakete atamayla belirlenir.
        </p>
      </Page>
      {adding && (
        <AddMember
          onClose={() => setAdding(false)}
          onSaved={(m) => {
            setAdding(false);
            setFlash(`${m.user.name} kuruma ${m.role_label.toLocaleLowerCase("tr-TR")} olarak eklendi.`);
            reload();
          }}
        />
      )}
      {editing && (
        <EditMembership
          m={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            setFlash("Üyelik güncellendi.");
            reload();
          }}
        />
      )}
    </>
  );
}
