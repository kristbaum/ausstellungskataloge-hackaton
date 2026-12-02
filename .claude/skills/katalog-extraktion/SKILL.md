---
name: katalog-extraktion
description: "Extract the entries (artist, catalogue number, title) of a digitised exhibition catalogue page into this repository's extraction JSON, and run the catalogue through the Wikidata pipeline. Use when asked to extract, transcribe or process pages of a catalogue under catalogues/, to add a new catalogue PDF, or to run kataloge build/run. Builds on the wikibase-ingest skill for everything after the extraction."
---

# Katalog-Extraktion

Requires the **wikibase-ingest** skill: it owns reconciliation, verification,
routing, batches and games. This skill covers reading the catalogue.

Read first: `docs/approach.md` (the pipeline and data model) and
`docs/extraction.md` (the format and every rule). Don't restate them; follow them.

## Extracting pages

1. `uv run kataloge pages <catalogue>` if `runs/<catalogue>/pages.json` is missing.
2. Pick the pages: `runs/<catalogue>/pages.json` lists scan, printed label and
   section; skip front matter, registers and pages that only hold illustrations.
3. For each page read `runs/<catalogue>/pages/<scan>.txt` and write
   `catalogues/<catalogue>/extraction/entries/<scan>.json`. Copy `quote`
   character for character from the page text, line breaks included; fix OCR
   only in `nr`, `artist`, `title`, and say so in `notes`.
4. Check the numbering: within a section the numbers usually follow the
   artists' alphabetical order. A number out of order is a likely OCR error;
   look at the scan before you correct it.
5. Never put a name, date or fact into `artist.name` or `title` that isn't on
   the page. What you know goes into `search_names` at most.

## Running

```bash
uv run kataloge build <catalogue> entries   # format errors
uv run kataloge run <catalogue> frame       # once per catalogue, first
uv run kataloge run <catalogue> entries     # quotes verified, artists and works reconciled
wikibase-ingest status runs/<catalogue>/entries/ingest.json
```

Fix every `Textstelle nicht in der Quelle` (quote not verbatim) in the
extraction, then run again. Report what was matched, what goes to games or a
curator, and what waits for the notability rules (`src/kataloge/notability.py`).
Never create items by hand around that decision point.
