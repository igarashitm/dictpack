#!/usr/bin/env python3
"""Builds offline dictionary packs from Wiktionary extracts and JMdict.

Each pack is an SQLite file plus a JSON manifest:

  meta(key, value)                      id, languages, source, licence, attribution, counts
  entries(id, key, headword, reading, pos, senses)
                                        senses: JSON [{"g": gloss, "x": [examples], "t": [tags]}]
  forms(form, lemma)                    inflected form key -> lemma key (Wiktionary form-of, JMdict spellings)

Keys are NFKC, lower case, plain apostrophes and dashes, single spaces; look words up the same way.

Sources (download them first; see scripts/README.md):
  wiktionary  a kaikki.org (wiktextract) JSONL extract, .jsonl or .jsonl.gz:
                English edition, English entries -> en-en
                Japanese edition, Japanese entries -> ja-ja
  jmdict      JMdict_e.gz from the EDRDG -> ja-en

Usage:
  build.py wiktionary --pack en-en --input kaikki.org-dictionary-English.jsonl.gz --out en-en.sqlite
  build.py wiktionary --pack ja-ja --input kaikki.org-dictionary-日本語.jsonl --out ja-ja.sqlite
  build.py jmdict --input JMdict_e.gz --out ja-en.sqlite
  add --only words.txt to keep only those headwords (and the forms leading to them), for test fixtures
"""

import argparse
import datetime
import gzip
import hashlib
import json
import os
import re
import sqlite3
import sys
import unicodedata
import xml.etree.ElementTree as ET

MAX_SENSES = 5
MAX_EXAMPLES = 1
SKIPPED_POS = {"name", "character", "symbol", "romanization", "punctuation"}
MAX_EXAMPLE_CHARS = 140
SKIPPED_SENSE_TAGS = {"obsolete", "archaic", "rare", "dated", "no-gloss", "misspelling", "nonstandard"}
KEPT_TAGS = {"idiomatic", "informal", "colloquial", "slang", "figuratively", "formal", "humorous",
             "transitive", "intransitive", "countable", "uncountable", "British", "US", "honorific", "humble"}
SKIPPED_FORM_TAGS = {"table-tags", "inflection-template", "romanization", "class", "transliteration"}

PACKS = {
    "en-en": dict(source_language="en", target_language="en",
                  source="English Wiktionary, English entries, via wiktextract (kaikki.org)",
                  licence="CC BY-SA 4.0 and GFDL (Wiktionary)",
                  attribution="Definitions from Wiktionary (en.wiktionary.org), by its contributors, "
                              "under CC BY-SA 4.0 and the GFDL; extracted with wiktextract (kaikki.org)."),
    "ja-ja": dict(source_language="ja", target_language="ja",
                  source="Japanese Wiktionary, Japanese entries, via wiktextract (kaikki.org)",
                  licence="CC BY-SA 4.0 and GFDL (Wiktionary)",
                  attribution="Definitions from Wiktionary (ja.wiktionary.org), by its contributors, "
                              "under CC BY-SA 4.0 and the GFDL; extracted with wiktextract (kaikki.org)."),
    "ja-en": dict(source_language="ja", target_language="en",
                  source="JMdict (Japanese-English), Electronic Dictionary Research and Development Group",
                  licence="CC BY-SA 4.0 (EDRDG licence)",
                  attribution="This package uses the JMdict/EDICT dictionary files. These files are the "
                              "property of the Electronic Dictionary Research and Development Group, and are "
                              "used in conformance with the Group's licence. "
                              "https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project "
                              "https://www.edrdg.org/edrdg/licence.html"),
}


def key(text):
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("’", "'").replace("‘", "'").replace("‐", "-").replace("–", "-")
    return re.sub(r"\s+", " ", text.strip())


def open_text(path):
    return gzip.open(path, "rt", encoding="utf-8") if path.endswith(".gz") else open(path, encoding="utf-8")


def create(out):
    if os.path.exists(out):
        os.remove(out)
    db = sqlite3.connect(out)
    db.executescript("""
        PRAGMA page_size = 4096;
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE entries(id INTEGER PRIMARY KEY, key TEXT NOT NULL, headword TEXT NOT NULL,
                             reading TEXT, pos TEXT, senses TEXT NOT NULL);
        CREATE TABLE forms(form TEXT NOT NULL, lemma TEXT NOT NULL);
    """)
    return db


def finish(db, out, pack, only):
    db.execute("DELETE FROM forms WHERE rowid NOT IN (SELECT MIN(rowid) FROM forms GROUP BY form, lemma)")
    db.execute("DELETE FROM forms WHERE form = lemma")
    db.execute("CREATE INDEX entries_key ON entries(key)")
    db.execute("DELETE FROM forms WHERE lemma NOT IN (SELECT key FROM entries)")
    db.execute("CREATE INDEX forms_form ON forms(form)")
    entries = db.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
    headwords = db.execute("SELECT COUNT(DISTINCT key) FROM entries").fetchone()[0]
    forms = db.execute("SELECT COUNT(*) FROM forms").fetchone()[0]
    info = dict(PACKS[pack], id=pack, schema="1", entries=str(entries), headwords=str(headwords),
                forms=str(forms), extracted=datetime.date.today().isoformat())
    db.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", sorted(info.items()))
    db.commit()
    db.execute("VACUUM")
    db.close()
    sha = hashlib.sha256()
    with open(out, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            sha.update(block)
    manifest = dict(info, file=os.path.basename(out), bytes=os.path.getsize(out), sha256=sha.hexdigest())
    with open(out + ".json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


def wiktionary(args):
    pack = args.pack
    language = PACKS[pack]["source_language"]
    only = read_only(args.only)
    db = create(args.out)
    rows, form_rows = [], []
    with open_text(args.input) as f:
        for line in f:
            e = json.loads(line)
            if e.get("lang_code") != language or "word" not in e or e.get("pos") in SKIPPED_POS:
                continue
            word = e["word"]
            word_key = key(word)
            reading = None
            for form in e.get("forms", []):
                tags = set(form.get("tags", []))
                text = form.get("form", "")
                if not text or text == word:
                    continue
                if language == "ja" and "transliteration" in tags and reading is None:
                    reading = text
                    continue
                if tags & SKIPPED_FORM_TAGS or text.startswith("-") or len(text) > 60:
                    continue
                form_rows.append((key(text), word_key))
            senses = []
            for s in e.get("senses", []):
                tags = s.get("tags", [])
                for target in s.get("form_of", []) + s.get("alt_of", []):
                    if target.get("word"):
                        form_rows.append((word_key, key(target["word"])))
                if "form-of" in tags or "alt-of" in tags or set(tags) & SKIPPED_SENSE_TAGS:
                    continue
                glosses = s.get("glosses") or []
                if not glosses:
                    continue
                gloss = glosses[-1] if language == "en" else " ".join(glosses)
                examples = [x["text"] for x in s.get("examples", [])
                            if x.get("text") and x.get("type", "example") == "example" and "ref" not in x
                            and len(x["text"]) <= MAX_EXAMPLE_CHARS][:MAX_EXAMPLES]
                sense = {"g": gloss}
                if examples:
                    sense["x"] = examples
                kept = [t for t in tags if t in KEPT_TAGS]
                if kept:
                    sense["t"] = kept
                senses.append(sense)
                if len(senses) >= MAX_SENSES:
                    break
            if not senses or (only is not None and word_key not in only):
                continue
            rows.append((word_key, word, reading, e.get("pos"), json.dumps(senses, ensure_ascii=False, separators=(",", ":"))))
            if len(rows) >= 50_000:
                flush(db, rows, form_rows)
    flush(db, rows, form_rows)
    finish(db, args.out, pack, only)


def jmdict(args):
    only = read_only(args.only)
    db = create(args.out)
    rows, form_rows = [], []
    with open_text(args.input) as f:
        for _, element in ET.iterparse(f, events=("end",)):
            if element.tag != "entry":
                continue
            kanji = [k.text for k in element.findall("k_ele/keb") if k.text]
            readings = [r.text for r in element.findall("r_ele/reb") if r.text]
            spellings = kanji + readings
            if not spellings:
                element.clear()
                continue
            headword = spellings[0]
            senses, pos = [], None
            for s in element.findall("sense"):
                glosses = [g.text for g in s.findall("gloss") if g.text]
                if not glosses:
                    continue
                pos = pos or next((p.text for p in s.findall("pos") if p.text), None)
                senses.append({"g": "; ".join(glosses)})
                if len(senses) >= MAX_SENSES:
                    break
            element.clear()
            head_key = key(headword)
            if not senses or (only is not None and not ({key(x) for x in spellings} & only)):
                continue
            rows.append((head_key, headword, readings[0] if readings and kanji else None, pos,
                         json.dumps(senses, ensure_ascii=False, separators=(",", ":"))))
            for spelling in spellings[1:]:
                form_rows.append((key(spelling), head_key))
            if len(rows) >= 50_000:
                flush(db, rows, form_rows)
    flush(db, rows, form_rows)
    finish(db, args.out, "ja-en", only)


def flush(db, rows, form_rows):
    db.executemany("INSERT INTO entries(key, headword, reading, pos, senses) VALUES (?, ?, ?, ?, ?)", rows)
    db.executemany("INSERT INTO forms(form, lemma) VALUES (?, ?)", form_rows)
    rows.clear()
    form_rows.clear()


def read_only(path):
    if path is None:
        return None
    with open(path, encoding="utf-8") as f:
        return {key(line) for line in f if line.strip()}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="source", required=True)
    w = sub.add_parser("wiktionary")
    w.add_argument("--pack", choices=["en-en", "ja-ja"], required=True)
    j = sub.add_parser("jmdict")
    for p in (w, j):
        p.add_argument("--input", required=True)
        p.add_argument("--out", required=True)
        p.add_argument("--only", help="a file of headwords to keep, one per line (test fixtures)")
    args = parser.parse_args()
    (wiktionary if args.source == "wiktionary" else jmdict)(args)


if __name__ == "__main__":
    sys.exit(main())
