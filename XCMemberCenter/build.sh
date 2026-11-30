#!/usr/bin/env bash
# Сборка русского XCMemberCenter из стока:
#   XCMemberCenter_original.apk -> apktool d -> ru/strings.xml + ru/code.tsv -> apktool b -> zipalign -> apksigner
# Нужны в PATH: apktool, zipalign, apksigner (Android build-tools), python3
set -euo pipefail
cd "$(dirname "$0")"

KEY=../platform/platform.pk8
CERT=../platform/platform.x509.pem
SRC=XCMemberCenter_original.apk
OUT=XCMemberCenter_RU.apk
MOD=build/mod

[ -f "$SRC" ] || { echo "Нет $SRC — см. README (сток с машины)"; exit 1; }

echo "== 1. Распаковка стока"
rm -rf build/framework && mkdir -p build/framework
rm -rf "$MOD"
apktool d -f "$SRC" -o "$MOD" -p build/framework
grep -E 'versionName' "$MOD/apktool.yml" || true

echo "== 2. Перевод ресурсов (ru/strings.xml)"
python3 tools/ru_member.py apply "$MOD"

echo "== 3. Тексты в коде (ru/code.tsv)"
python3 tools/ru_member.py code "$MOD"

echo "== 4. Сборка и подпись"
apktool b -f "$MOD" -o build/member_unsigned.apk -p build/framework
zipalign -p -f 4 build/member_unsigned.apk build/member_align.apk
apksigner sign --key "$KEY" --cert "$CERT" --out "$OUT" build/member_align.apk
apksigner verify --print-certs "$OUT" | head -3
echo "Готово: $OUT"
