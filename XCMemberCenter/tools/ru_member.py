#!/usr/bin/env python3
# Перевод XCMemberCenter: извлечение китайских строк, перевод через Yandex AI Studio,
# наложение на apktool-проект.
#
#   ru_member.py extract <apktool-dir>          — собрать CJK-строки в ru/strings.xml (без перевода)
#   ru_member.py translate                      — перевести пустые значения в ru/strings.xml (Yandex flash)
#   ru_member.py apply <apktool-dir>            — заменить строки в res/values по ru/strings.xml
#   ru_member.py scan <apktool-dir>             — китайские const-string в smali (для словаря кода)
import json
import os
import re
import sys
import glob
import time
import urllib.request
import xml.etree.ElementTree as ET

RU = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ru', 'strings.xml')
CJK = re.compile(r'[一-鿿]')

FOLDER = 'b1g7nkkqm2bjo61tu2p7'
MODEL = f'gpt://{FOLDER}/aliceai-llm-flash/latest'
API = 'https://ai.api.cloud.yandex.net/v1/chat/completions'

SYS = """Ты профессиональный технический переводчик. Переводи строки интерфейса автомобиля
с китайского на русский.

ПРАВИЛА:
- Переводи ТОЛЬКО значение, ключ не трогай.
- Сохраняй плейсхолдеры (%s, %1$s, \\n) и форматирование в точности.
- Аббревиатуры LCC, ACC, NZP, HUD, ADAS, NFC, SIM оставляй как есть.
- Коротко: строка должна влезать в тот же UI-элемент, без пояснений.
- Юридические тексты (соглашения, политики) переводи полно, но без воды.
- Ответ — строго JSON-объект {"ключ": "перевод", ...}, без markdown."""


def key_env():
    for p in ('/root/.hermes/.env',):
        for line in open(p):
            if line.startswith('HERMES_CUSTOM_AI_API_CLOUD_YANDEX_NET_API_KEY='):
                return line.split('=', 1)[1].strip().strip('"').strip("'")
    sys.exit('нет ключа HERMES_CUSTOM_AI_API_CLOUD_YANDEX_NET_API_KEY')


def extract(mod):
    out = {}
    for f in sorted(glob.glob(os.path.join(mod, 'res/values/*.xml'))):
        t = open(f, encoding='utf-8').read()
        for m in re.finditer(r'<string name="([^"]+)"[^>]*>(.*?)</string>', t, re.S):
            if CJK.search(m.group(2)):
                out[m.group(1)] = m.group(2)
    os.makedirs(os.path.dirname(RU), exist_ok=True)
    with open(RU, 'w', encoding='utf-8') as w:
        w.write('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n')
        for k, v in out.items():
            w.write(f'    <string name="{k}"></string>\n')
        w.write('</resources>\n')
    # отдельно кладём оригиналы для переводчика
    with open(RU + '.src.json', 'w', encoding='utf-8') as w:
        json.dump(out, w, ensure_ascii=False, indent=1)
    print(f'извлечено {len(out)} строк -> {RU} (+ .src.json)')


def load_ru():
    t = open(RU, encoding='utf-8').read()
    return dict(re.findall(r'<string name="([^"]+)">(.*?)</string>', t, re.S))


def save_ru(d):
    with open(RU, 'w', encoding='utf-8') as w:
        w.write('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n')
        for k, v in d.items():
            w.write(f'    <string name="{k}">{v}</string>\n')
        w.write('</resources>\n')


def chat(key, payload):
    req = urllib.request.Request(API, data=json.dumps(payload).encode(),
        headers={'Authorization': f'Api-Key {key}', 'Content-Type': 'application/json'})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except Exception as e:
            print(f'  retry {attempt+1}: {e}')
            time.sleep(3 * (attempt + 1))
    sys.exit('API недоступен')


def translate():
    src = json.load(open(RU + '.src.json', encoding='utf-8'))
    cur = load_ru()
    todo = {k: v for k, v in src.items() if not cur.get(k)}
    print(f'к переводу: {len(todo)} из {len(src)}')
    key = key_env()
    items = list(todo.items())
    B = 10
    for i in range(0, len(items), B):
        batch = dict(items[i:i + B])
        user = 'Переведи:\n' + json.dumps(batch, ensure_ascii=False)
        r = chat(key, {'model': MODEL, 'temperature': 0.1, 'max_tokens': 4000,
                       'messages': [{'role': 'system', 'content': SYS},
                                    {'role': 'user', 'content': user}]})
        txt = r['choices'][0]['message']['content'].strip()
        txt = re.sub(r'^```(json)?|```$', '', txt, flags=re.M).strip()
        try:
            tr = json.loads(txt)
        except json.JSONDecodeError:
            print(f'  !! батч {i//B}: невалидный JSON, пропуск'); continue
        for k, v in tr.items():
            if k in todo and isinstance(v, str) and v.strip():
                cur[k] = v.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        save_ru(cur)
        print(f'  {min(i+B, len(items))}/{len(items)}')
    print('готово')


def apply(mod):
    ru = load_ru()
    n = 0
    f = os.path.join(mod, 'res/values/strings.xml')
    t = open(f, encoding='utf-8').read()
    def repl(m):
        nonlocal n
        k = m.group(1)
        if k in ru and ru[k]:
            n += 1
            return f'<string name="{k}">{ru[k]}</string>'
        return m.group(0)
    t = re.sub(r'<string name="([^"]+)"[^>]*>.*?</string>', repl, t, flags=re.S)
    open(f, 'w', encoding='utf-8').write(t)
    print(f'заменено {n} строк в {f}')


def scan(mod):
    pat = re.compile(r'const-string(?:/jumbo)? \w+, "((?:[^"\\]|\\.)*)"')
    esc = re.compile(r'\\u([0-9a-fA-F]{4})')
    seen = set()
    for f in glob.glob(os.path.join(mod, 'smali*/**/*.smali'), recursive=True):
        try:
            t = open(f, encoding='utf-8').read()
        except UnicodeDecodeError:
            continue
        for m in pat.finditer(t):
            s = esc.sub(lambda x: chr(int(x.group(1), 16)), m.group(1))
            if CJK.search(s) and s not in seen:
                seen.add(s)
                print(f'{s}\t{f}')
    print(f'всего: {len(seen)}', file=sys.stderr)


def code(mod):
    tsv = os.path.join(os.path.dirname(RU), 'code.tsv')
    pairs = [l.rstrip('\n').split('\t') for l in open(tsv, encoding='utf-8') if '\t' in l]
    def esc(s):
        return ''.join('\\u%04x' % ord(c) if ord(c) > 127 else c for c in s)
    changed = set()
    for f in glob.glob(os.path.join(mod, 'smali*/**/*.smali'), recursive=True):
        t = open(f, encoding='utf-8', errors='ignore').read()
        orig = t
        for zh, ru_s in pairs:
            t = t.replace('"%s"' % esc(zh), '"%s"' % esc(ru_s))
        if t != orig:
            open(f, 'w', encoding='utf-8').write(t)
            changed.add(f.split('/')[-3] if '/smali' in f else f)
            print('  изменён', f)
    print(f'кодовых замен в {len(changed)} файлах')


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'extract':
        extract(sys.argv[2])
    elif cmd == 'translate':
        translate()
    elif cmd == 'apply':
        apply(sys.argv[2])
    elif cmd == 'code':
        code(sys.argv[2])
    elif cmd == 'scan':
        scan(sys.argv[2])
