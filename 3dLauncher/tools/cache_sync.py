"""Prepare a compatible Unity metadata cache, retaining known previous cached translations."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import runtime_strings

ROOT = Path(__file__).resolve().parents[1]


def legacy_base(original, spec):
    """Stock metadata plus the in-place edits of earlier cached copies."""
    legacy = bytearray(original)
    for item in spec['cache_overrides']:
        start = item['offset']
        source, cached = item['source'].encode(), item['cached'].encode()
        if len(source) != len(cached) or legacy[start:start + len(source)] != source:
            raise ValueError('Known legacy cache layout changed')
        legacy[start:start + len(source)] = cached
    return bytes(legacy)


def variant(spec, strings, base):
    return dict(spec, strings=strings, source_sha256=hashlib.sha256(base).hexdigest())


def prepare(current, original, apk_metadata, spec):
    runtime_strings.verify(original, apk_metadata, spec)
    bases = [original, legacy_base(original, spec)]
    previous = spec.get('previous', [])
    # Every recorded earlier build must still reproduce its published hash.
    for item in previous:
        hashes = {hashlib.sha256(runtime_strings.translate(base, variant(spec, item['strings'], base))).hexdigest()
                  for base in bases}
        if item['sha256'] not in hashes:
            raise ValueError('Known previous build is no longer reproducible')
    # Stock cache, the known legacy cache, recorded earlier builds and the current build are accepted.
    for base in bases:
        target = runtime_strings.translate(base, variant(spec, spec['strings'], base))
        accepted = {base, target}
        for item in previous:
            accepted.add(runtime_strings.translate(base, variant(spec, item['strings'], base)))
        if current in accepted:
            return target
    raise ValueError('Unknown metadata cache: saved backup retained; no device file will be replaced')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--restore', action='store_true')
    args = parser.parse_args()
    spec = json.loads((ROOT / 'ru/runtime-literals.json').read_text())
    with zipfile.ZipFile(ROOT / '3dLauncher_original.apk') as stock:
        original = stock.read(runtime_strings.PATH)
    with zipfile.ZipFile(ROOT / '3dLauncher_RU.apk') as apk:
        metadata = apk.read(runtime_strings.PATH)
    current = args.cache.read_bytes()
    patched = prepare(current, original, metadata, spec)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(current if args.restore else patched)
    print(f'Cache verified; prepared SHA-256: {hashlib.sha256(args.output.read_bytes()).hexdigest()}')


if __name__ == '__main__':
    main()
