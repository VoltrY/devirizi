"use client";

import Image from "next/image";
import { useState } from "react";
import { PageHead } from "@/components/ui";

// Tanıtım listesi: bağlantılar henüz geliştirilmedi, hiçbir dış servise istek gitmez.
const GROUPS: { title: string; apps: [name: string, use: string][] }[] = [
  {
    title: "İletişim",
    apps: [
      ["Slack", "Devir ve eksik bildirimlerini kanala iletme"],
      ["Microsoft Teams", "Onay bekleyen maddeleri ekibe bildirme"],
      ["Google Chat", "Son tarih hatırlatmalarını alana gönderme"],
      ["Zoom", "Devir görüşmesi planlama"],
      ["Outlook", "Son tarihleri takvime ekleme"],
      ["Gmail", "Bildirimleri kurumsal hesaptan gönderme"],
    ],
  },
  {
    title: "Dosya ve doküman",
    apps: [
      ["Google Drive", "Klasör sahipliğini envantere alma"],
      ["OneDrive", "Paylaşılan klasörleri envantere alma"],
      ["SharePoint", "Site sahiplerini izleme"],
      ["Dropbox", "Ekip klasörlerini envantere alma"],
      ["Notion", "Proje sayfalarını devir paketine ekleme"],
      ["Confluence", "Alan sahiplerini ve belgeleri izleme"],
    ],
  },
  {
    title: "Proje ve iş takibi",
    apps: [
      ["Jira", "Açık işleri proje bilgisine aktarma"],
      ["Asana", "Görev sorumlularını izleme"],
      ["Trello", "Pano üyeliklerini izleme"],
      ["monday.com", "Açık işleri proje bilgisine aktarma"],
      ["ClickUp", "Görev sorumlularını izleme"],
      ["Linear", "Açık işleri proje bilgisine aktarma"],
    ],
  },
  {
    title: "Yazılım ve altyapı",
    apps: [
      ["GitHub", "Organizasyon ve depo yöneticilerini izleme"],
      ["GitLab", "Grup ve proje yetkilerini izleme"],
      ["Azure DevOps", "Proje yöneticilerini izleme"],
      ["AWS", "Hesap ve rol sahiplerini izleme"],
      ["Google Cloud", "Proje sahiplerini izleme"],
      ["Cloudflare", "Alan adı ve DNS yöneticilerini izleme"],
    ],
  },
  {
    title: "Kimlik ve erişim",
    apps: [
      ["Microsoft Entra ID", "Üyeleri ve grupları eşitleme"],
      ["Okta", "Uygulama erişimlerini izleme"],
      ["Google Workspace", "Kullanıcıları eşitleme"],
      ["1Password", "Kasa sahiplerini izleme"],
    ],
  },
  {
    title: "Finans ve müşteri",
    apps: [
      ["SAP", "Kullanıcı ve rol sahiplerini izleme"],
      ["Logo", "Muhasebe kullanıcılarını izleme"],
      ["Paraşüt", "Ön muhasebe hesap sahiplerini izleme"],
      ["Salesforce", "Müşteri kaydı sorumlularını devretme"],
      ["HubSpot", "Müşteri kaydı sorumlularını devretme"],
      ["Zendesk", "Açık talepleri devralana aktarma"],
      ["ServiceNow", "Erişim kaldırma talebi açma"],
    ],
  },
];

// Logolar public/integrations altında uygulama adıyla durur: "Microsoft Teams" -> microsoft-teams.svg
function logoSrc(name: string) {
  if (name === "Paraşüt") return "/integrations/parasut.png";
  return `/integrations/${name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.svg`;
}

const TOTAL = GROUPS.reduce((n, g) => n + g.apps.length, 0);

export default function IntegrationsPage() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  // Uygulama adları İngilizce; tr yerel ayarı "I" harfini "ı" yapıp "linear" gibi aramaları bozar
  const q = query.trim().toLowerCase();
  const groups = GROUPS.filter((g) => !category || g.title === category)
    .map((g) => ({ ...g, apps: g.apps.filter(([name]) => name.toLowerCase().includes(q)) }))
    .filter((g) => g.apps.length > 0);

  return (
    <>
      <PageHead title="Entegrasyonlar" subline={`${TOTAL} uygulama planlanıyor. Bağlantılar henüz kullanıma açık değil.`} />
      <div className="filters">
        <input
          type="search"
          aria-label="Uygulama ara"
          placeholder="Uygulama ara"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <select aria-label="Kategori" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">Bütün kategoriler</option>
          {GROUPS.map((g) => (
            <option key={g.title}>{g.title}</option>
          ))}
        </select>
      </div>
      {groups.length === 0 && <p className="muted">Aramanıza uyan uygulama yok.</p>}
      {groups.map((g) => (
        <section key={g.title}>
          <h2>{g.title}</h2>
          <ul className="integrations">
            {g.apps.map(([name, use]) => (
              <li key={name}>
                <Image className="app-logo" src={logoSrc(name)} alt="" width={32} height={32} unoptimized />
                <div>
                  <strong>{name}</strong>
                  <div className="muted">{use}</div>
                </div>
                <button type="button" disabled aria-label={`${name}: yakında`}>
                  Yakında
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}
