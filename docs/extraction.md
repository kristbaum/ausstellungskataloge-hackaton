# Extraction format and rules

The extraction is the only step that needs reading: a person or an LLM turns
each catalogue page into JSON. Everything after it is checked by tools, so the
rules below exist to make the extraction checkable.

Input: `runs/<id>/pages/<scan>.txt` (from `kataloge pages`; the scan number is
the page's number in the UB Heidelberg viewer, see `runs/<id>/pages.json`).
When the OCR is unclear, look at the scan: `https://digi.ub.uni-heidelberg.de/diglit/<heidelberg_id>/<scan>`.

## Entries: `catalogues/<id>/extraction/entries/<scan>.json`

One file per page, named by its four-digit scan number:

```json
{
 "scan": 20,
 "entries": [
  {
   "nr": "1180",
   "kind": "painting",
   "artist": {"printed": "Liebermann, Max", "name": "Max Liebermann", "place": "München"},
   "title": "Die Schusterwerkstatt",
   "quote": "1180 Liebermann, Max, Mün-\nchen. Die Schuster-\nwerkstatt.",
   "notes": "Im Privatbesitz."
  }
 ]
}
```

| Field | Rule |
| --- | --- |
| `nr` | the catalogue number as printed, OCR fixed (`io6i` → `1061`, `744a` stays). Explain any correction in `notes` |
| `kind` | `painting`, `sculpture` or `artwork` (anything else: drawings, prints, architecture). From the section and the entry ("Gipsmodell", "Marmorbüste" = sculpture) |
| `artist.printed` | the name as the catalogue prints it, surname first, OCR fixed (`Knabl, C„` → `Knabl, C.`). Ditto marks (`— —`) take the previous entry's artist. Titles and honours (Prof., Hofmaler, Ritter) are left out |
| `artist.name` | natural order, only what the page says (`J. F. Hennings`, not a full name from memory) |
| `artist.search_names` | optional: other spellings or the full name if you know it (`Johann Friedrich Hennings`). Used for searching, never written to Wikidata |
| `artist.place` | the place given after the name (where the artist lived in that year) |
| `title` | the title, OCR fixed, historical spelling kept (`Leichenbegängniss`, `Portrait`); hyphenation at line ends removed |
| `quote` | **verbatim** from the page text, OCR errors and line breaks included, from the number to the end of the title. Tools check that it occurs in the page; a fixed typo makes the check fail |
| `notes` | optional: owner (`Im Privatbesitz`, `Eigenthum der grossh. Gallerie Karlsruhe`), illustration (`Abgebildet auf S. 6`), corrections and how they were made |
| `extraction` | optional: `field` (default) or `inference` when the number or artist had to be inferred (e.g. from the alphabetical order) |

Not entries: room headings, directions ("Links vom Eingänge"), page numbers,
and the captions of illustrations (`1814 Schmid, Mathias. Rettung. (S. 3.)`).
A caption repeats an entry: note the illustration on that entry instead.

The kinds decide the artist's occupation used as evidence (painting → painter,
sculpture → sculptor) and the work's class.

## Frame: `catalogues/<id>/extraction/frame.json`

From the title page (and the foreword if needed):

```json
{
 "catalogue":  {"scan": 9, "title": "…", "edition": "3", "year": 1883, "quote": "ILLUSTRIRTER KATALOG …"},
 "exhibition": {"scan": 9, "label": "…", "year": 1883, "quote": "…"},
 "series":     {"label": "…"},
 "venue":      {"scan": 9, "label": "Glaspalast", "description": "Ausstellungsgebäude in München", "quote": "GLASPALASTE IN MÜNCHEN"}
}
```

`catalogue` and `exhibition` are required; `series` and `venue` are optional.
A role without `scan` and `quote` (the series is rarely named on the page) is
marked "from catalogue.toml" for the reviewer.

## Checking an extraction

```bash
uv run kataloge build <id> entries     # format errors, duplicate numbers
uv run kataloge run <id> entries       # quotes verified against the page text, then reconciliation
```

A failed quote shows up in `verify` as `Textstelle nicht in der Quelle: »…«`.
