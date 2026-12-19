import { PageHead } from "@/components/ui";

export default function HelpPage() {
  return (
    <div className="help">
      <PageHead title="Yardım" />

      <section>
        <h2>Devir nasıl ilerler</h2>
        <ol>
          <li>Kurum yöneticisi veya proje yöneticisi devreden ile devralanı seçip paketi oluşturur. Pakete varlıklar ve gerekirse proje bilgisi eklenir.</li>
          <li>Devreden her madde için teslim beyanı verir. Proje maddesinde o anki aşama, açık işler, kararlar, tarihler ve bağlantılar kaydedilir.</li>
          <li>Devralan teslimi doğrular ya da gerekçe yazarak eksik bildirir.</li>
          <li>Eksik bildirilen maddeyi devreden düzeltme açıklamasıyla yeniden teslim eder. Önceki revizyonun onayları geçersiz olur ve yeniden alınır.</li>
          <li>Varlık maddelerinde BT sorumlusu eski erişimin kaldırıldığını beyan eder. Yüksek riskli maddede denetçi onayı da gerekir.</li>
          <li>Bütün maddeler onaylanınca kurum yöneticisi paketi kapatır. Sahiplikler devralana geçer ve PDF raporu alınabilir.</li>
        </ol>
      </section>

      <section>
        <h2>Madde durumları</h2>
        <div className="table-wrap">
          <table>
            <tbody>
              <tr>
                <td><span className="status warn">Bekliyor</span></td>
                <td>Devredenin teslim beyanı bekleniyor.</td>
              </tr>
              <tr>
                <td><span className="status info">Teslim Edildi</span></td>
                <td>Devreden teslim etti. Devralan doğrulaması ve gerekli onaylar bekleniyor.</td>
              </tr>
              <tr>
                <td><span className="status danger">Eksik</span></td>
                <td>Devralan eksik bildirdi. Devreden düzeltip yeniden teslim etmeli.</td>
              </tr>
              <tr>
                <td><span className="status ok">Onaylandı</span></td>
                <td>Gerekli bütün kontroller bu revizyon için tamam. Paket açık kaldıkça devralan yeniden eksik bildirebilir.</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="muted" style={{ marginTop: 8 }}>
          Son tarihi geçen açık paket Gecikmiş olarak gösterilir ve ilgililere bildirim gider. Paket kendiliğinden kapanmaz.
          Kapalı paket değiştirilemez.
        </p>
      </section>

      <section>
        <h2>Risk puanı</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Ölçüt</th>
                <th>Puan</th>
              </tr>
            </thead>
            <tbody>
              <tr><td>Ayrıcalıklı (yönetici düzeyi) erişim</td><td className="num">+30</td></tr>
              <tr><td>İkinci sorumlu tanımlı değil</td><td className="num">+20</td></tr>
              <tr><td>Sahiplik hiç doğrulanmamış ya da son doğrulama en az 90 gün önce</td><td className="num">+20</td></tr>
              <tr><td>Açık devirde eksik bildirilmiş kontrol</td><td className="num">+30</td></tr>
            </tbody>
          </table>
        </div>
        <p style={{ marginTop: 8 }}>
          0-39 Düşük, 40-69 Orta, 70-100 Yüksek. Pakette yüksek risk bir kez görülürse o madde için denetçi onayı paket
          kapanana kadar zorunlu kalır; puan sonradan düşse de kalkmaz.
        </p>
      </section>

      <section>
        <h2>Manuel onaylar</h2>
        <p>
          Devirİzi Instagram, Google, GitHub gibi platformlara bağlanmaz, erişim kaldırmaz ve parola saklamaz. BT onayı, eski
          sorumlunun erişiminin platformun kendi panelinden kaldırıldığına dair BT sorumlusunun beyanıdır. Teslim, doğrulama ve
          denetçi onayları da kişilerin beyanıdır. PDF raporu bunu açıkça belirtir.
        </p>
      </section>

      <section>
        <h2>Roller</h2>
        <div className="table-wrap">
          <table>
            <tbody>
              <tr><td>Kurum yöneticisi</td><td>Üye ve rol yönetimi, paket kapatma, PDF ve denetim geçmişi.</td></tr>
              <tr><td>Proje yöneticisi</td><td>Proje, varlık ve devir paketi oluşturma ve düzenleme.</td></tr>
              <tr><td>Ekip üyesi</td><td>Kendi varlıklarını ve sorumlusu olduğu projeleri görür, projesinin bilgisini günceller, atandığı pakette teslim veya doğrulama yapar.</td></tr>
              <tr><td>BT sorumlusu</td><td>Devralan doğrulamasından sonra manuel erişim kaldırma beyanı.</td></tr>
              <tr><td>Danışman / denetçi</td><td>Yüksek riskli maddede ek onay, PDF ve denetim geçmişi.</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
