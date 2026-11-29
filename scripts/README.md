# Building the packs

`build.py` turns the upstream dumps into the packs. It needs only Python 3 (standard library).

## Sources

| Pack | Dump | Where |
|---|---|---|
| `en-en` | wiktextract extract of the English Wiktionary, English entries | https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz |
| `ja-ja` | wiktextract extract of the Japanese Wiktionary, Japanese entries | https://kaikki.org/jawiktionary/日本語/kaikki.org-dictionary-日本語.jsonl |
| `ja-en` | JMdict with English glosses (`JMdict_e`) | http://ftp.edrdg.org/pub/Nihongo/JMdict_e.gz |

## Steps

```sh
python3 scripts/build.py wiktionary --pack en-en --input kaikki.org-dictionary-English.jsonl.gz --out en-en.sqlite
python3 scripts/build.py wiktionary --pack ja-ja --input kaikki.org-dictionary-日本語.jsonl --out ja-ja.sqlite
python3 scripts/build.py jmdict --input JMdict_e.gz --out ja-en.sqlite
gzip -9 -k en-en.sqlite ja-ja.sqlite ja-en.sqlite
```

Each run also writes `<pack>.sqlite.json`, a manifest with the source, licence, attribution, entry
and form counts, size and SHA-256. `--only words.txt` keeps only the listed headwords (and the
forms that lead to them), for small test packs.

## What a pack holds

```
meta(key, value)                                id, schema, languages, source, licence, attribution,
                                                entry counts, extraction date
entries(id, key, headword, reading, pos, senses) senses: JSON [{"g": gloss, "x": [examples], "t": [tags]}]
forms(form, lemma)                              inflected form or other spelling -> lemma key
```

Keys are NFKC, lower case, with plain apostrophes and dashes and single spaces; look words up
the same way. To keep packs small, entries keep at most 5 senses with one short example each;
obsolete, archaic, rare, dated and nonstandard senses, form-of entries (kept as forms), proper
names and quotations are left out.

## Releases

The `Build packs` workflow (manual dispatch, or a pushed `v*` tag) downloads the current dumps,
builds and compresses the packs, and publishes them as release assets, with the dump dates,
entry counts, sizes and SHA-256 of each pack in the release notes.
