#!/bin/sh
# Şifreli yedeği geri yükler. Mevcut veritabanının içeriği yedektekiyle değiştirilir.
# Kullanım: scripts/restore.sh backups/devirizi-....sql.gz.enc [--yes]
set -eu
cd "$(dirname "$0")/.."
BACKUP_PASSPHRASE="${BACKUP_PASSPHRASE:-$(grep "^BACKUP_PASSPHRASE=" .env | cut -d= -f2-)}"
: "${BACKUP_PASSPHRASE:?.env dosyasında BACKUP_PASSPHRASE tanımlayın}"
file="${1:?Yedek dosyasını belirtin}"
[ -f "$file" ] || { echo "Dosya bulunamadı: $file" >&2; exit 1; }
if [ "${2:-}" != "--yes" ]; then
  printf "Veritabanındaki bütün veri bu yedekle değiştirilecek. Devam için 'evet' yazın: "
  read -r answer
  [ "$answer" = "evet" ] || { echo "İptal edildi."; exit 1; }
fi
BACKUP_PASSPHRASE="$BACKUP_PASSPHRASE" openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:BACKUP_PASSPHRASE -in "$file" \
  | gunzip \
  | docker compose exec -T postgres psql -q -v ON_ERROR_STOP=1 -U devirizi -d devirizi >/dev/null
echo "Geri yüklendi: $file"
