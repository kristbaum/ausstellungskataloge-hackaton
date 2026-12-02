# From exhibition catalogue to Wikidata

How this repository turns a digitised exhibition catalogue (a PDF from UB
Heidelberg) into Wikidata statements: the catalogue, its exhibition, the
exhibition series, the venue, the artists and the works shown, each statement
citing the page of the catalogue it was read on.

The generic machinery (reconciliation, verification, routing, QuickStatements
batches, Como games) is [wikibase-ingest](https://gitlab.wikimedia.org/kristbaum/wikibase-ingest).
This repository adds what only exhibition catalogues need: reading the PDF,
the data model, the extraction format, the policies and the notability
decision point.

## Overview

```mermaid
flowchart LR
  PDF[(UB Heidelberg PDF)] --> P[kataloge pages<br/>page texts, labels, scans, sections]
  P --> X[Extraction<br/>LLM reads each page<br/>→ extraction/*.json]
  X --> F[frame pipeline<br/>catalogue, exhibition,<br/>series, venue]
  F -->|QIDs| E[entries pipeline<br/>artists, works]
  X --> E
  E --> R[wikibase-ingest:<br/>candidates → verify → triage]
  R --> N{match?}
  N -->|yes| S[statements on existing items]
  N -->|no| D[notability decision point]
  S --> Q[QuickStatements batches<br/>curator review / Como]
```

| Step | Command | Writes |
| --- | --- | --- |
| 1. Page texts | `kataloge pages <catalogue>` | `runs/<id>/pages/<scan>.txt`, `runs/<id>/pages.json` |
| 2. Extraction | a person or an LLM, following [extraction.md](extraction.md) | `catalogues/<id>/extraction/frame.json`, `…/entries/<scan>.json` |
| 3. Frame | `kataloge run <catalogue> frame` | `runs/<id>/frame/ingest.json` |
| 4. Entries | `kataloge run <catalogue> entries` | `runs/<id>/entries/ingest.json` |
| 5. Review, upload | `wikibase-ingest next / decide / como / resolve` on the ingest files | `runs/<id>/<pipeline>/batches/` |

## The source and the references

UB Heidelberg's PDFs contain everything a reference needs, so the PDF is the
only input:

- **Text**: the OCR layer. `pdftotext -layout` keeps two-column pages side by
  side, so a catalogue number stays on the line of its entry.
- **Page labels** such as `3 [19]`: printed page 3 is scan 19, which is the page
  `https://digi.ub.uni-heidelberg.de/diglit/<heidelberg_id>/0019` in the viewer.
- **Bookmarks**: the catalogue's sections (Saal 2, Cabinet 25, …), recorded per page.
- **Cover sheet**: the volume's DOI (e.g. `10.11588/diglit.61473`).

Every statement gets one reference:

| Reference snak | Value |
| --- | --- |
| stated in (P248) | the catalogue's item |
| page(s) (P304) | the printed page label (`3`, or `i` for front matter) |
| reference URL (P854) | the page at UB Heidelberg (`…/diglit/<id>/0019`) |

Because P248 needs the catalogue's QID, the frame pipeline runs first.

## Data model

Every ID below was looked up on Wikidata; they live in
[src/kataloge/wikidata.py](../src/kataloge/wikidata.py). Statements marked
"new items only" are written only if the item is created
(`only_if_created`); on an existing item they are dropped.

**frame pipeline** (one per catalogue)

| Entity | Class | Statements |
| --- | --- | --- |
| catalogue | exhibition catalogue (Q780605) | P31, P1476 title, P393 edition, P577 year, P356 DOI (new items only); P953 Heidelberg URL; P921 main subject → exhibition |
| exhibition | art exhibition (Q667276) | P31, P585 year (new items only); P276 → venue; P361 → series; P1343 described by source → catalogue |
| series | exhibition series (Q124216082) | P31 (new items only); P527 has part → exhibition |
| venue | – (reconciled by name) | – |

When one item stands for both exhibition and catalogue (as Q125314135 does for
1883), `catalogue.toml` gives the same QID for both. The builder then makes one
entity with both roles and leaves out the links between them.

**entries pipeline** (one entity per artist, one per catalogue entry)

| Entity | Class | Statements |
| --- | --- | --- |
| work | painting (Q3305213), sculpture (Q860861) or work of art (Q838948) | P31, P170 creator, P1476 title (new items only); P608 exhibition history → exhibition, with qualifiers P528 catalogue number and P972 catalogue |
| artist | human (Q5) | none on the artist; the exhibition gets P10661 exhibited creator → artist |

The modelling follows what exists: Q134087919 (a painting created from the
1888 catalogue) uses P31/P170/P608; P10661 on exhibitions is the established
way to list the artists (about 50,000 uses, against 1,900 for P1344 on people).

## Reconciliation

wikibase-ingest proposes candidates, recomputes the evidence and routes every
entity from the policy (`adapter/policy/*.json`):

- **Artists**: label search, then an automatic match only if one candidate has
  the name, is human and has the occupation the section implies (painter
  Q1028181, sculptor Q1281618). Two such candidates (Friedrich Kaulbach vs.
  Friedrich August von Kaulbach; Hugo von Habermann the elder and the younger)
  go to a game or a curator. The catalogue gives no life dates, so occupation is
  the second piece of evidence.
- **Works**: searched **only among the works of their matched artist**
  (`relation` on P170, with the artist's temporary id resolved to its QID).
  A title search alone finds same-titled works by other painters ("Canal in
  Amsterdam" → Monet). A work whose artist isn't matched yet is not searched,
  and so never treated as missing. `kataloge run … entries` therefore runs twice:
  the first pass matches artists, the second searches their works. Run it again
  after artist decisions.
- **Frame**: matched from `[wikidata]` in `catalogue.toml` when the items are
  known; otherwise label search and a curator decides (no automatic match).

What wikibase-ingest verifies before anything is uploaded: each quote occurs in
the page text, classes and occupations of candidates, statements already on
Wikidata (skipped), items matched twice.

## The notability decision point

Most artworks in a 19th-century exhibition catalogue have no Wikidata item,
and an item made from one catalogue line (title, artist, catalogue number) is
nearly empty. So creation passes through one function,
[src/kataloge/notability.py](../src/kataloge/notability.py), which decides per
entity what happens when no item is found (`on_no_match`) and says why in the
entity's `hint`.

Current default, until the rules are defined:

| Kind | Without a match |
| --- | --- |
| catalogue, exhibition, series | created after curator review |
| venue, artist, artwork | **not created**; stays with a curator ("notability pending") |

Everything else still flows: statements on items that exist (exhibition
history of a matched painting, the exhibition's artists) are uploaded. The
statements a new item would need are already prepared, so a rule that allows
creation needs no other change. Candidate rules to discuss: a work is created
if it is illustrated in the catalogue, has a named owner, or appears in more
than one catalogue; an artist if they have a GND record or several exhibitions.

## Review and upload

This is wikibase-ingest's loop, on each ingest file:

```bash
wikibase-ingest status  runs/<id>/entries/ingest.json        # what is ready, what waits
wikibase-ingest decide  runs/<id>/entries/ingest.json _:artist:kaulbach-f=Q447981
wikibase-ingest como    runs/<id>/entries/ingest.json        # reconciliation games for the rest
wikibase-ingest preflight runs/<id>/entries/ingest.json --write
wikibase-ingest next    runs/<id>/entries/ingest.json        # batches/*.qs (+ review sheet .md)
#   upload to QuickStatements 3, then:
wikibase-ingest resolve runs/<id>/entries/ingest.json batch-<id>-report.csv
```

Decisions and uploads are recorded in `ingest.state.json` next to the ingest
file. Commit it: it is the record of what was decided and uploaded. The ingest
file can be rebuilt from the extraction at any time (ids are stable); rerun
`kataloge run` afterwards.

## Adding a catalogue

1. Download the PDF from UB Heidelberg (the volume page has a PDF download)
   into `pdfs/`.
2. Create `catalogues/<id>/catalogue.toml` (copy `glaspalast1883`): title,
   short name, year, PDF path, `heidelberg_id` (the name in the viewer URL),
   DOI (on the PDF's cover sheet), and under `[wikidata]` the items that already
   exist, each looked up.
3. `kataloge pages <id>`, then extract the title page into `extraction/frame.json`
   and the catalogue pages into `extraction/entries/<scan>.json`
   ([extraction.md](extraction.md); the Claude Code skill `katalog-extraktion`
   does this page by page).
4. `kataloge run <id> frame`, settle the frame (all four roles matched or created),
   then `kataloge run <id> entries`.

## Setup

```bash
sudo apt install poppler-utils          # pdftotext
uv sync                                 # this package (pypdf)
# wikibase-ingest: the skill's launcher, or a clone
export WIKIBASE_INGEST=<path>/wikibase-ingest/skill/scripts/wikibase-ingest
uv run kataloge list
```

Queries go to `query-next.wikidata.org`. For runs over whole catalogues, set up
a read-only Wikimedia token for wikibase-ingest
(`~/.config/wikibase-ingest/endpoints.toml`, see its `reference/evidence.md`).

## Known limits

- **OCR digits**: `io6i` for 1061, `8o` for 80. In the 1883 catalogue the numbers
  run alphabetically by artist, which makes misreads visible; the extraction
  notes each correction.
- **Ditto marks** (`— —` for the previous artist) must be resolved in the extraction.
- **Artist identity across pages** uses surname + first initial (`schmid-m`);
  two artists who share both are merged. Check such cases in review.
- **Sections** are taken from the bookmarks; a page where a new room starts
  is filed under the later one.
- **Existing statements are skipped**, not given the catalogue as an extra
  reference (wikibase-ingest's preflight).
- **Images**: illustrated entries (`(S. 3.)`) could go to Commons and into Como
  games; not done yet.
