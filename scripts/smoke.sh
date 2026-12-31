#!/bin/sh
# Çalışan yığının temel uçlarını dener. Demo verisiyle (APP_ENV=development) kullanılır.
# Kullanım: scripts/smoke.sh [http://127.0.0.1:3000]
set -eu
base="${1:-http://127.0.0.1:3000}"
jar="$(mktemp)"
trap 'rm -f "$jar"' EXIT
fail() { echo "HATA: $1" >&2; exit 1; }
check() { code=$(curl -s -o /dev/null -w '%{http_code}' -b "$jar" "$base$1"); [ "$code" = "$2" ] || fail "$1 -> $code (beklenen $2)"; echo "ok  $1 $code"; }

check /api/health 200
check /login 200
check /api/auth/me 401
code=$(curl -s -o /dev/null -w '%{http_code}' -c "$jar" -H 'content-type: application/json' -H "origin: $base" \
  -d '{"email":"deniz@kuzeyhan.example","password":"Demo1234!"}' "$base/api/auth/login")
[ "$code" = "200" ] || fail "giriş -> $code"
echo "ok  giriş 200"
check /api/auth/me 200
check /api/dashboard 200
check /api/assets 200
check /api/projects 200
check /api/handovers 200
check /api/audit 200
hid=$(curl -s -b "$jar" "$base/api/handovers?status=closed" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d[0]["id"] if d else "")')
if [ -n "$hid" ]; then check "/api/handovers/$hid/report" 200; fi
echo "Smoke testi geçti."
