#!/bin/sh
# PostgreSQL yedeği alır ve AES-256 ile şifreler. Parola .env içindeki BACKUP_PASSPHRASE.
# Kullanım: scripts/backup.sh   ->  backups/devirizi-YYYYMMDD-HHMMSS.sql.gz.enc
set -eu
cd "$(dirname "$0")/.."
BACKUP_PASSPHRASE="${BACKUP_PASSPHRASE:-$(grep "^BACKUP_PASSPHRASE=" .env | cut -d= -f2-)}"
: "${BACKUP_PASSPHRASE:?.env dosyasında BACKUP_PASSPHRASE tanımlayın}"
mkdir -p backups
out="backups/devirizi-$(date +%Y%m%d-%H%M%S).sql.gz.enc"
docker compose exec -T postgres pg_dump -U devirizi -d devirizi --clean --if-exists --no-owner \
  | gzip \
  | BACKUP_PASSPHRASE="$BACKUP_PASSPHRASE" openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:BACKUP_PASSPHRASE -out "$out"
chmod 600 "$out"
echo "$out"
