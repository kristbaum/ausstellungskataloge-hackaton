"""Catalogue config + extraction → wikibase-ingest ingest files.

Two pipelines per catalogue (see docs/approach.md):

frame    the catalogue, the exhibition, its series and its venue
         (catalogues/<id>/extraction/frame.json + [wikidata] in catalogue.toml)
entries  artists and works, one extraction file per page
         (catalogues/<id>/extraction/entries/<scan>.json); needs the QIDs of
         the catalogue and the exhibition, from catalogue.toml or the frame run

Every claim cites the page it was read on: stated in (P248) the catalogue,
page(s) (P304) the printed page, reference URL (P854) the page at UB Heidelberg.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from kataloge import notability
from kataloge import wikidata as wd
from kataloge.catalogue import Catalogue, CatalogueError

QUERY_SERVICE = "https://query-next.wikidata.org/sparql"


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def artist_key(printed: str) -> str:
    """Surname and first initial, as the catalogue prints the name ("Schmid, Mathias"
    and "Schmid, M." are the same artist): ``schmid-m``."""
    surname, _, given = printed.partition(",")
    initial = next((ch for ch in given if ch.isalpha()), "")
    return slug(f"{surname} {initial}") or slug(printed)


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise CatalogueError(f"{path}: {e}") from e


def _string(v: str) -> dict:
    return {"type": "string", "value": v}


def _year(y: int) -> dict:
    return {"type": "time", "time": f"+{y:04d}-00-00T00:00:00Z", "precision": 9}


class Builder:
    def __init__(self, cat: Catalogue, pipeline: str, catalogue_qid: str | None):
        self.cat, self.pipeline, self.catalogue_qid = cat, pipeline, catalogue_qid
        self.pages = cat.pages()
        self.sources: dict[str, dict] = {}
        self.entities: dict[str, dict] = {}
        self.claims: list[dict] = []

    def source(self, scan: int) -> str:
        if scan not in self.pages:
            raise CatalogueError(f"scan {scan} is not a page of {self.cat.pdf.name}")
        page = self.pages[scan]
        sid = f"src:{scan:04d}"
        snaks = [{"property": "P248", "value": self.catalogue_qid}] if self.catalogue_qid else []
        snaks += [
            {"property": "P304", "value": _string(page["label"])},
            {"property": "P854", "value": _string(page["url"])},
        ]
        self.sources.setdefault(
            sid,
            {
                "label": f"{self.cat.title}, S. {page['label']}",
                "url": page["url"],
                "snaks": snaks,
                "text_path": f"../{page['text_path']}",
            },
        )
        return sid

    def claim(self, cid: str, subject: str, prop: str, value, src: str, quote: str | None = None, **kw) -> None:
        c = {"id": cid, "subject": subject, "property": prop, "value": value, "reference": {"source": src}}
        if quote:
            c["quote"] = quote
        c.setdefault("extraction", "field")
        c.update(kw)
        self.claims.append(c)

    def entity(self, eid: str, kind: str, facts: dict, *, qid: str | None, types: list[str], **fields) -> dict:
        e: dict = {"kind": kind, "types": types, **fields}
        if qid:
            e.update(status="match", qid=qid, route_reason="QID confirmed in catalogue.toml [wikidata].")
        else:
            d = notability.decide(kind, facts)
            e.update(status="reconcile", on_no_match=d.on_no_match)
            e["hint"] = " ".join(x for x in (e.get("hint"), d.reason) if x)
        self.entities[eid] = e
        return e

    def ingest(self) -> dict:
        cat = self.cat
        return {
            "format": "wikibase-ingest",
            "version": 2,
            "id": f"{cat.id}-{self.pipeline}",
            "project": f"{cat.title} ({self.pipeline})",
            "origin": f"der OCR des Katalogs bei der UB Heidelberg (https://doi.org/{cat.doi})",
            "language": cat.language,
            "min_statements": 2,
            "target": {"name": "Wikidata", "sparql": QUERY_SERVICE},
            "sources": self.sources,
            "properties": wd.properties(),
            "source_entities": self.entities,
            "claims": self.claims,
        }


# --------------------------------------------------------------------------
# frame


def build_frame(cat: Catalogue) -> dict:
    x = _read(cat.dir / "extraction" / "frame.json")
    known = cat.wikidata
    b = Builder(cat, "frame", known.get("catalogue"))
    combined = bool(known.get("catalogue")) and known.get("catalogue") == known.get("exhibition")
    ids = {r: f"_:{r}" for r in ("catalogue", "exhibition", "series", "venue")}
    if combined:  # one Wikidata item for exhibition and catalogue: one entity, both roles
        ids["exhibition"] = ids["catalogue"]

    def facts(role: str) -> dict:
        f = x.get(role) or {}
        if role != "series" and role != "venue" and not f:
            raise CatalogueError(f"extraction/frame.json: {role} is missing")
        return f

    def src_quote(f: dict) -> tuple[str | None, str | None]:
        return (b.source(int(f["scan"])), f.get("quote")) if f.get("scan") else (None, None)

    title_src = b.source(int(facts("catalogue")["scan"]))
    for role, kind, types, default_desc in (
        ("catalogue", "catalogue", [wd.EXHIBITION_CATALOGUE], f"Ausstellungskatalog ({cat.year})"),
        ("exhibition", "exhibition", [wd.ART_EXHIBITION], f"Kunstausstellung {cat.year}"),
        ("series", "series", [wd.EXHIBITION_SERIES], "Ausstellungsserie"),
        ("venue", "venue", [], "Ausstellungsort"),
    ):
        f = facts(role)
        if not f and not known.get(role):
            continue
        if combined and role == "exhibition":
            continue
        src, quote = src_quote(f)
        label = f.get("label") or (cat.title if role == "catalogue" else role)
        e = b.entity(
            ids[role],
            kind,
            f,
            qid=known.get(role),
            types=types + ([wd.ART_EXHIBITION] if combined and role == "catalogue" else []),
            labels={cat.language: label},
            descriptions={cat.language: f.get("description") or default_desc},
        )
        if src:
            e.update(source=src, quote=quote)
        else:
            e["hint"] = " ".join(x for x in (e.get("hint"), "Not named on a page; from catalogue.toml.") if x)

    have = {r for r in ids if ids[r] in b.entities}
    c, ex = facts("catalogue"), facts("exhibition")
    # catalogue: what it is only if new; the Heidelberg copy always
    cq = c.get("quote")
    b.claim("catalogue:P31", ids["catalogue"], "P31", wd.EXHIBITION_CATALOGUE, title_src, cq, only_if_created=True)
    b.claim(
        "catalogue:P1476",
        ids["catalogue"],
        "P1476",
        {"type": "monolingualtext", "text": c.get("title") or cat.title, "lang": cat.language},
        title_src,
        cq,
        only_if_created=True,
    )
    if c.get("edition"):
        b.claim(
            "catalogue:P393", ids["catalogue"], "P393", _string(str(c["edition"])), title_src, cq, only_if_created=True
        )
    b.claim(
        "catalogue:P577",
        ids["catalogue"],
        "P577",
        _year(int(c.get("year", cat.year))),
        title_src,
        cq,
        only_if_created=True,
    )
    b.claim(
        "catalogue:P356",
        ids["catalogue"],
        "P356",
        _string(cat.doi.upper()),
        title_src,
        only_if_created=True,
        hint="DOI of the UB Heidelberg copy (catalogue.toml).",
    )
    b.claim(
        "catalogue:P953",
        ids["catalogue"],
        "P953",
        _string(cat.volume_url),
        title_src,
        hint="The UB Heidelberg copy (catalogue.toml).",
    )
    # exhibition
    exs, exq = src_quote(ex)
    exs = exs or title_src
    b.claim("exhibition:P31", ids["exhibition"], "P31", wd.ART_EXHIBITION, exs, exq, only_if_created=True)
    b.claim(
        "exhibition:P585",
        ids["exhibition"],
        "P585",
        _year(int(ex.get("year", cat.year))),
        exs,
        exq,
        only_if_created=True,
    )
    if "venue" in have:
        b.claim("exhibition:P276", ids["exhibition"], "P276", ids["venue"], exs, exq)
    if "series" in have:
        b.claim("exhibition:P361", ids["exhibition"], "P361", ids["series"], exs, exq)
        b.claim("series:P527", ids["series"], "P527", ids["exhibition"], exs, exq)
        b.claim("series:P31", ids["series"], "P31", wd.EXHIBITION_SERIES, exs, only_if_created=True)
    if not combined:
        b.claim("catalogue:P921", ids["catalogue"], "P921", ids["exhibition"], title_src, cq)
        b.claim("exhibition:P1343", ids["exhibition"], "P1343", ids["catalogue"], title_src, cq)
    return b.ingest()


def frame_qids(cat: Catalogue) -> dict[str, str]:
    """QIDs of the frame: catalogue.toml first, then what the frame run matched or created."""
    q = dict(cat.wikidata)
    path = cat.ingest_path("frame")
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        state = path.with_name(path.stem + ".state.json")
        ids = json.loads(state.read_text(encoding="utf-8")).get("ids", {}) if state.exists() else {}
        for role in ("catalogue", "exhibition", "series", "venue"):
            e = data["source_entities"].get(f"_:{role}") or {}
            found = e.get("qid") if e.get("status") == "match" else ids.get(f"_:{role}")
            if found:
                q.setdefault(role, found)
    return q


# --------------------------------------------------------------------------
# entries


def build_entries(cat: Catalogue) -> dict:
    q = frame_qids(cat)
    missing = [r for r in ("catalogue", "exhibition") if not q.get(r)]
    if missing:
        raise CatalogueError(
            f"{cat.id}: no QID yet for {', '.join(missing)}: finish the frame pipeline "
            f"(or add them to [wikidata] in catalogue.toml) before building entries"
        )
    b = Builder(cat, "entries", q["catalogue"])
    files = sorted((cat.dir / "extraction" / "entries").glob("*.json"))
    if not files:
        raise CatalogueError(f"{cat.dir}/extraction/entries/ has no extraction files")
    seen: dict[str, str] = {}
    for path in files:
        page_x = _read(path)
        scan = int(page_x["scan"])
        src = b.source(scan)
        section = b.pages[scan].get("section")
        for n, entry in enumerate(page_x.get("entries") or []):
            where = f"{path.name} entry {n + 1}"
            try:
                nr, title, artist, quote = entry["nr"], entry["title"], entry["artist"], entry["quote"]
                printed = artist["printed"]
            except KeyError as e:
                raise CatalogueError(f"{where}: missing {e}") from e
            if nr in seen:
                raise CatalogueError(f"{where}: no. {nr} already on {seen[nr]}")
            seen[nr] = path.name
            kind = entry.get("kind", "painting")
            if kind not in wd.WORK_CLASS:
                raise CatalogueError(f"{where}: kind must be one of {', '.join(wd.WORK_CLASS)}")
            name = artist.get("name") or printed
            aid = f"_:artist:{artist_key(printed)}"
            wid = f"_:work:{slug(nr)}"
            hint_artist = f"Katalog: „{printed}“, {artist.get('place') or 'ohne Ort'}."
            if aid not in b.entities:
                a = b.entity(
                    aid,
                    "person",
                    artist,
                    qid=None,
                    types=[wd.HUMAN],
                    labels={cat.language: name},
                    descriptions={
                        cat.language: artist.get("description")
                        or f"{wd.ARTIST_DE[kind]}, ausgestellt {cat.year} ({cat.short})"
                    },
                    attributes=[{"property": "P106", "value": wd.OCCUPATION[kind]}] if kind in wd.OCCUPATION else [],
                    source=src,
                    quote=quote,
                    hint=hint_artist,
                )
                if artist.get("search_names"):
                    a["search_names"] = {cat.language: artist["search_names"]}
                if not a["attributes"]:
                    del a["attributes"]
                b.claim(f"exhibition:P10661:{artist_key(printed)}", q["exhibition"], "P10661", aid, src, quote)
            notes = " ".join(x for x in (f"{section}." if section else None, entry.get("notes")) if x)
            b.entity(
                wid,
                kind,
                entry,
                qid=None,
                types=[wd.WORK_CLASS[kind]],
                labels={cat.language: title},
                descriptions={cat.language: f"{wd.KIND_DE[kind]} von {name}, {cat.short}, Nr. {nr}"},
                attributes=[{"property": "P170", "value": aid}],
                source=src,
                quote=quote,
                hint=notes or None,
            )
            if not b.entities[wid].get("hint"):
                b.entities[wid].pop("hint", None)
            extraction = entry.get("extraction", "field")
            cid = f"{slug(nr)}"
            b.claim(
                f"{cid}:P31", wid, "P31", wd.WORK_CLASS[kind], src, quote, only_if_created=True, extraction="inference"
            )
            b.claim(f"{cid}:P170", wid, "P170", aid, src, quote, only_if_created=True, extraction=extraction)
            b.claim(
                f"{cid}:P1476",
                wid,
                "P1476",
                {"type": "monolingualtext", "text": title, "lang": cat.language},
                src,
                quote,
                only_if_created=True,
                extraction=extraction,
            )
            b.claim(
                f"{cid}:P608",
                wid,
                "P608",
                q["exhibition"],
                src,
                quote,
                qualifiers=[
                    {"property": "P528", "value": _string(nr)},
                    {"property": "P972", "value": q["catalogue"]},
                ],
                extraction=extraction,
            )
    return b.ingest()


def write(cat: Catalogue, pipeline: str) -> Path:
    data = {"frame": build_frame, "entries": build_entries}[pipeline](cat)
    path = cat.ingest_path(pipeline)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
