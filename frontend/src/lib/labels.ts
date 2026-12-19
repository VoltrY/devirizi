export const ACTION_LABELS: Record<string, string> = {
  deliver: "Teslim beyanı ver",
  accept: "Teslimi doğrula",
  missing: "Eksik bildir",
  it_removal: "Erişimin kaldırıldığını onayla (manuel)",
  auditor: "Denetçi onayı ver",
};

export const PHASES: Record<string, string> = {
  planning: "Planlama",
  development: "Geliştirme",
  testing: "Test",
  live: "Yayında",
  closing: "Kapanış",
};

export const KINDS: Record<string, string> = {
  email: "E-posta hesabı",
  social: "Sosyal medya",
  code: "Kod deposu",
  storage: "Dosya / klasör",
  domain: "Alan adı",
  document: "Belge",
  service: "Servis paneli",
};
