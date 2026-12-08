import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

// PDF raporlarıyla aynı yazı ailesi: Noto Sans (SIL OFL 1.1). Türkçe karakterlerin tamamını kapsar;
// ekran ve basılı rapor aynı görünür. Kod ve tarih alanları için Noto Sans Mono.
const sans = localFont({
  src: [
    { path: "./fonts/NotoSans-Regular.ttf", weight: "400", style: "normal" },
    { path: "./fonts/NotoSans-Medium.ttf", weight: "500", style: "normal" },
    { path: "./fonts/NotoSans-SemiBold.ttf", weight: "600", style: "normal" },
    { path: "./fonts/NotoSans-Bold.ttf", weight: "700", style: "normal" },
  ],
  variable: "--font-noto-sans",
  display: "swap",
});
const mono = localFont({
  src: [{ path: "./fonts/NotoSansMono-Regular.ttf", weight: "400", style: "normal" }],
  variable: "--font-noto-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "Devirİzi", template: "%s | Devirİzi" },
  description: "Kurumsal dijital varlık, erişim ve iş sürekliliği yönetim sistemi",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#FFFFFF" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="tr" className={`${sans.variable} ${mono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
