import Link from "next/link";

export default function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-2 p-6 text-center">
      <p className="font-medium">Sayfa bulunamadı</p>
      <p className="text-ink-2">Adres hatalı olabilir veya kayıt kaldırılmış olabilir.</p>
      <Link href="/" className="link mt-1">Genel Bakış’a dön</Link>
    </div>
  );
}
