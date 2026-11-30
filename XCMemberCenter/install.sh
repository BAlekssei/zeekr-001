#!/usr/bin/env bash
# Установка русского XCMemberCenter на ГУ Zeekr 001 (Android 9, userdebug: adb root + remount)
set -euo pipefail
cd "$(dirname "$0")"
APK=XCMemberCenter_RU.apk
DST=/system/app/XCMemberCenter/XCMemberCenter.apk

[ -f "$APK" ] || { echo "Нет $APK — сначала ./build.sh"; exit 1; }

echo "== 1. root + remount /system"
adb root
sleep 2
adb wait-for-device
adb remount

echo "== 2. Заливка (через /data/local/tmp: /system забит впритык)"
adb push "$APK" /data/local/tmp/XCMemberCenter_RU.apk
adb shell 'cp /data/local/tmp/XCMemberCenter_RU.apk '"$DST"' && rm /data/local/tmp/XCMemberCenter_RU.apk'
adb shell chmod 644 "$DST"
adb shell chown root:root "$DST"
adb shell rm -rf /system/app/XCMemberCenter/oat

echo "== 3. Перезагрузка"
adb reboot
echo "Готово. После загрузки центр пользователей должен быть на русском."
