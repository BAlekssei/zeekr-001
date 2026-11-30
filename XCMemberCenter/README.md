# XCMemberCenter — русификация центра пользователей

Приложение `ecarx.membercenter` (`/system/app/XCMemberCenter/XCMemberCenter.apk`),
прошивка **5.6.1**, версия приложения `5.1.9`. Экраны: профиль и аккаунты, привычки вождения,
вход/выход, QR-логин, распознавание лица, сообщения, соглашения.

## Что изменено

- `ru/strings.xml` — перевод 765 строк ресурсов (по именам ресурсов, переносится между версиями);
  перевод снят через Yandex AI Studio (`aliceai-llm-flash`), спорные строки вычитаны вручную.
- `ru/code.tsv` — 6 текстов, зашитых в код (webview «Загрузка…», «Страница недоступна»,
  тосты настроек лица). Остальные китайские const-string в smali — логи и аналитика
  (`TrackManager`, SensorsData), на экран не выводятся.

## Структура

```
XCMemberCenter_original_5.6.1.apk  сток с машины
XCMemberCenter_original.apk        симлинк на актуальный сток
XCMemberCenter_RU.apk              готовая сборка, platform-подпись
ru/strings.xml, ru/code.tsv        словари перевода
tools/ru_member.py                 extract / translate / apply / code / scan
build.sh                           сборка: apktool -> zipalign -> apksigner
install.sh                         установка по adb
```

## Сборка

```bash
./build.sh
```

## Установка

```bash
./install.sh     # root, remount, push в /system/app/XCMemberCenter, rm oat, reboot
```

Перенос на новую прошивку: снять сток с машины (`adb_pull_chunked.sh`), заменить
`XCMemberCenter_original_*.apk`, `./build.sh` — перевод накладывается по именам ресурсов;
`python3 tools/ru_member.py scan build/mod` покажет новые китайские строки в коде.
