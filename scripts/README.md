# Building the packs

`build.py` turns the upstream dumps into the packs. It needs only Python 3 (standard library).

## Sources

| Pack | Dump | Where |
|---|---|---|
| `en-en` | wiktextract extract of the English Wiktionary, English entries | https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz |
| `ja-ja` | wiktextract extract of the Japanese Wiktionary, Japanese entries | https://kaikki.org/jawiktionary/日本語/kaikki.org-dictionary-日本語.jsonl |
| `ja-en` | JMdict with English glosses (`JMdict_e`) | https://www.edrdg.org/pub/Nihongo/JMdict_e.gz |
| `en-ja` | wiktextract extract of the Japanese Wiktionary, English entries; plus the `en-en` and `ja-en` dumps | https://kaikki.org/jawiktionary/英語/kaikki.org-dictionary-英語.jsonl |

## Steps

```sh
python3 scripts/build.py wiktionary --pack en-en --input kaikki.org-dictionary-English.jsonl.gz --out en-en.sqlite
python3 scripts/build.py wiktionary --pack ja-ja --input kaikki.org-dictionary-日本語.jsonl --out ja-ja.sqlite
python3 scripts/build.py jmdict --input JMdict_e.gz --out ja-en.sqlite
python3 scripts/build.py en-ja --ja-wiktionary kaikki.org-dictionary-英語.jsonl \
  --en-wiktionary kaikki.org-dictionary-English.jsonl.gz --jmdict JMdict_e.gz --out en-ja.sqlite
gzip -9 -k en-en.sqlite ja-ja.sqlite ja-en.sqlite en-ja.sqlite
```

Each run also writes `<pack>.sqlite.json`, a manifest with the source, licence, attribution, entry
and form counts, size and SHA-256. The schema version is in `meta` (`schema`, now 2: adds `pron` and
`common`). `--only words.txt` keeps only the listed headwords (and the
forms that lead to them), for small test packs.

## What a pack holds

```
meta(key, value)                                id, schema, languages, source, licence, attribution,
                                                entry counts, extraction date
entries(id, key, headword, reading, pos, senses, pron, common)
                                                senses: JSON [{"g": gloss, "x": [examples], "t": [tags]}]
                                                pron: JSON [{"ipa": "/ɡɛt/", "t": ["UK"]}] (English) or
                                                      [{"accent": "Heiban", "t": ["Tokyo"]}] (Japanese)
                                                common: 1 for JMdict's common words
forms(form, lemma)                              inflected form or other spelling -> lemma key
```

`en-ja` merges three sources and adds `entries.source` (`ja.wiktionary`, `en.wiktionary` or
`jmdict`) and `meta.sources` (JSON: per source its rank, name, licence and attribution), so each
entry can be credited. Rows are in rank order, so the lowest `id` for a key is the best entry:

1. Japanese Wiktionary, English entries: definitions in Japanese, English examples.
2. English Wiktionary translation tables: per table, its English sense label in 〔〕 and the
   Japanese translations ("〔simple or easy job〕お茶の子").
3. JMdict, looked up from its English glosses: only glosses of 2 to 4 words (set phrases such as
   "the last straw"), up to 5 Japanese words each, common words first. Single-word glosses are left
   out, as they match too loosely.

Keys are NFKC, lower case, with plain apostrophes and dashes and single spaces; look words up
the same way. To keep packs small, entries keep at most 5 senses with one short example each;
obsolete, archaic, rare, dated and nonstandard senses, form-of entries (kept as forms), proper
names and quotations are left out.

## Releases

The `Build packs` workflow runs monthly (and on manual dispatch): it downloads the current dumps,
builds and compresses the packs, and publishes them as release assets, with the dump dates, entry
counts, sizes and SHA-256 of each pack in the release notes.

Each release also has `manifest.json` (`manifest.py`: per pack the file, schema version, download
size and SHA-256, uncompressed size, counts and source dump date) and `manifest.json.sig`, an
ECDSA P-256 signature over it with SHA-256 (DER, as `openssl dgst -sha256 -sign` writes it). The
private key is the repository secret `DICTPACK_SIGNING_KEY`; without it the release job stops.
The workflow also checks the signature against the committed `dictpack-public.pem`, so a
replaced secret can't publish. Verify a manifest with that public key:

```sh
openssl dgst -sha256 -verify dictpack-public.pem -signature manifest.json.sig manifest.json
```
