# Exhibition Catalogue Hackathon

**Mon, 14 Dec 2026, from 9:00 (open end)** · WikiMUC, Angertorstraße 3, Munich (wheelchair accessible) · Language: probably English · Contact: User:Kristbaum

Event page: https://de.wikipedia.org/wiki/Wikipedia:WikiMUC/2026-12-14_Ausstellungskatalog-Hackathon

## Goal

Process scanned exhibition catalogues (OCR) and turn them into structured data on Wikidata.

## Agenda

* Project presentation
* Sample catalogues
* Reconciliation pipeline
* Validation with Como

## How it works

Each catalogue page is read into JSON (artist, catalogue number, title, verbatim quote). [wikibase-ingest](https://gitlab.wikimedia.org/kristbaum/wikibase-ingest) then matches artists and works to Wikidata, checks every quote against the OCR, and writes QuickStatements batches. Every statement cites the catalogue, the printed page and the page scan at UB Heidelberg. Items are only created after a notability decision (rules still to be defined).

* [docs/approach.md](docs/approach.md): pipeline, data model, references, notability decision point, adding a catalogue
* [docs/extraction.md](docs/extraction.md): extraction format and rules
* Sample: [catalogues/glaspalast1883/](catalogues/glaspalast1883/), the Munich Glaspalast exhibition of 1883 ([UB Heidelberg](https://doi.org/10.11588/diglit.61473))

```bash
uv run kataloge pages glaspalast1883          # PDF (in pdfs/) → page texts
uv run kataloge run glaspalast1883 frame      # catalogue, exhibition, series, venue
uv run kataloge run glaspalast1883 entries    # artists and works
```

## Inspiration / Tools

* https://nfdi4culture.github.io/Baldessari/ – exhibition guide to John Baldessari, built from OCR'd catalogue data + CPS Wikibase, Wikidata, DNB (Quarto/Python)
* https://gitlab.wikimedia.org/kristbaum/wikibase-ingest

## Registration

Add your name on the event page or email wikimuc@wikipedia.de. Free (donation jar).

## Travel costs

Apply to WMDE before travelling and before buying tickets (name, username, event, route, estimated costs). Covers e.g. 2nd-class rail and local transport.

* https://foerderung.wikimedia.de/
* https://de.wikipedia.org/wiki/Wikipedia:F%C3%B6rderung/Reisekostenerstattungen
