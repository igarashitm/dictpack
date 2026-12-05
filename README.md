# dictpack

Compact, offline dictionary packs built from open data, for apps that look up
words on the device without a network connection.

Each pack is a single SQLite file with headwords, readings (Japanese), parts of
speech, senses, short examples, pronunciations (IPA for English, pitch-accent
types for Japanese), a common-word mark (JMdict), inflected forms (for looking up "getting" as "get" or
食べました as 食べる) and multi-word expressions ("get the hang of").

## Packs

| Pack | Source | Licence |
|---|---|---|
| `en-en` | English Wiktionary (via wiktextract / kaikki.org) | CC BY-SA 4.0 |
| `ja-ja` | Japanese Wiktionary (via wiktextract) | CC BY-SA 4.0 |
| `ja-en` | JMdict (Electronic Dictionary Research and Development Group) | CC BY-SA 4.0 |
| `en-ja` | Japanese Wiktionary (English entries), English Wiktionary translation tables, JMdict (set phrases, reversed) | CC BY-SA 4.0 |

Packs are published as release assets. Each release lists the source dump
dates, entry counts, sizes and SHA-256 checksums.

## Building

The packs are generated from the upstream dumps by the scripts in `scripts/`,
so anyone can rebuild them. See `scripts/README.md` for the steps. A GitHub
Actions workflow builds them for each release.

## Verifying a release

Each release has `manifest.json`, listing every pack file with its size and SHA-256, and
`manifest.json.sig`, an ECDSA P-256 signature over it (SHA-256). The public key is
`dictpack-public.pem` in this repository:

```sh
openssl dgst -sha256 -verify dictpack-public.pem -signature manifest.json.sig manifest.json
sha256sum en-en.sqlite.gz   # compare with manifest.json
```

## Licence and attribution

The pack contents are derived from the sources above and are distributed under
the Creative Commons Attribution-ShareAlike 4.0 International licence (see
`LICENSE`, https://creativecommons.org/licenses/by-sa/4.0/). They were
converted to SQLite and reduced to the fields listed above.

- Wiktionary content: © Wiktionary contributors, CC BY-SA.
  https://www.wiktionary.org/
- JMdict: This package uses the JMdict/EDICT dictionary files. These files
  are the property of the Electronic Dictionary Research and Development
  Group, and are used in conformance with the Group's licence.
  https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project
  https://www.edrdg.org/edrdg/licence.html

The build scripts in `scripts/` are licensed under the MIT License (see
`LICENSE-scripts`).

Not affiliated with or endorsed by Wikimedia or the EDRDG.
