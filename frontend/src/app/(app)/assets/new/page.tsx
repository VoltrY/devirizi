"use client";

import { useRouter } from "next/navigation";
import AssetForm from "@/components/AssetForm";
import { PageHead } from "@/components/ui";

export default function NewAssetPage() {
  const router = useRouter();
  return (
    <>
      <PageHead title="Yeni varlık" />
      <AssetForm editAll onSaved={(id) => router.push(`/assets/${id}`)} onCancel={() => router.push("/assets")} />
    </>
  );
}
