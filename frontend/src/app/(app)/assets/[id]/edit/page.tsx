"use client";

import { useParams, useRouter } from "next/navigation";
import AssetForm from "@/components/AssetForm";
import { ErrorNotice, PageHead } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { Asset } from "@/lib/types";

type Detail = Asset & { notes: string; permissions: { edit_all: boolean } };

export default function EditAssetPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data, error } = useApi<Detail>(`/assets/${id}`);
  return (
    <>
      <PageHead title={data ? `${data.code} · ${data.name}` : "Varlığı düzenle"} />
      <ErrorNotice error={error} />
      {data && (
        <AssetForm
          asset={data}
          editAll={data.permissions.edit_all}
          onSaved={() => router.push(`/assets/${id}`)}
          onCancel={() => router.push(`/assets/${id}`)}
        />
      )}
    </>
  );
}
