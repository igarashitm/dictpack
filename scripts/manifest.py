#!/usr/bin/env python3
"""Writes a release's manifest.json and release notes from the built packs.

manifest.json lists, per pack: name, file, schema version, size and SHA-256 of the compressed
download, uncompressed size, entry and form counts, and the source dumps' URLs and dates (`source`
is the first; `sources` lists them all, for a pack merged from several dumps). It is signed
separately (manifest.json.sig, ECDSA P-256 over SHA-256), so a client can trust the sizes and
checksums it then checks each download against.

Usage: manifest.py --tag v2026.12.03 --out out --dates dumps/dates.txt --notes notes.md
"""

import argparse
import datetime
import hashlib
import json
import os

PACKS = ("en-en", "ja-ja", "ja-en", "en-ja")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--dates", required=True)
    parser.add_argument("--notes", required=True)
    args = parser.parse_args()

    sources = {}
    with open(args.dates, encoding="utf-8") as f:
        for line in f:
            pack, url, date = (line.strip().split(" ", 2) + ["", ""])[:3]
            sources.setdefault(pack, []).append({"url": url, "date": date})

    packs = []
    for pack in PACKS:
        meta = json.load(open(os.path.join(args.out, f"{pack}.sqlite.json"), encoding="utf-8"))
        gz = os.path.join(args.out, f"{pack}.sqlite.gz")
        packs.append({
            "name": pack,
            "file": f"{pack}.sqlite.gz",
            "schema": int(meta["schema"]),
            "bytes": os.path.getsize(gz),
            "sha256": sha256(gz),
            "sqlite_bytes": meta["bytes"],
            "entries": int(meta["entries"]),
            "forms": int(meta["forms"]),
            "source": (sources.get(pack) or [{}])[0],
            "sources": sources.get(pack, []),
        })
    manifest = {
        "release": args.tag,
        "created": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "packs": packs,
    }
    with open(os.path.join(args.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")

    lines = ["Dictionary packs built from these dumps (Last-Modified):", ""]
    for p in packs:
        for source in p["sources"] or [{}]:
            lines.append(f"- `{p['name']}`: {source.get('url', '?')}, {source.get('date', '?')}")
    lines += ["", "| Pack | Schema | Entries | Forms | SQLite | Download (.sqlite.gz) | SHA-256 of the download |",
              "|---|---|---|---|---|---|---|"]
    for p in packs:
        lines.append(f"| `{p['name']}` | {p['schema']} | {p['entries']} | {p['forms']} | {p['sqlite_bytes']} bytes | "
                     f"{p['bytes']} bytes | `{p['sha256']}` |")
    lines += ["", "`manifest.json` lists the same values and is signed (`manifest.json.sig`, ECDSA P-256, SHA-256).",
              "", "Licences and attribution: see README.md. The pack contents are CC BY-SA 4.0."]
    with open(args.notes, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
