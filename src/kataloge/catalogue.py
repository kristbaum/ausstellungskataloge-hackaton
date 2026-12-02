"""A catalogue: its config (catalogues/<id>/catalogue.toml), its PDF, its pages and runs."""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOGUES = ROOT / "catalogues"
RUNS = ROOT / "runs"
DIGI = "https://digi.ub.uni-heidelberg.de/diglit"
FRAME_ROLES = ("catalogue", "exhibition", "series", "venue")


class CatalogueError(Exception):
    pass


@dataclass
class Catalogue:
    id: str
    title: str
    short: str
    year: int
    language: str
    pdf: Path
    heidelberg_id: str
    doi: str
    wikidata: dict[str, str] = field(default_factory=dict)

    @property
    def dir(self) -> Path:
        return CATALOGUES / self.id

    @property
    def run_dir(self) -> Path:
        return RUNS / self.id

    @property
    def pages_dir(self) -> Path:
        return self.run_dir / "pages"

    def ingest_path(self, pipeline: str) -> Path:
        return self.run_dir / pipeline / "ingest.json"

    def scan_url(self, scan: int) -> str:
        """The page at UB Heidelberg: the scan number is the viewer's page id."""
        return f"{DIGI}/{self.heidelberg_id}/{scan:04d}"

    @property
    def volume_url(self) -> str:
        return f"{DIGI}/{self.heidelberg_id}"

    def pages(self) -> dict[int, dict]:
        """scan → {scan, label, pdf_page, section, text_path}, written by `kataloge pages`."""
        path = self.run_dir / "pages.json"
        if not path.exists():
            raise CatalogueError(f"{path} is missing: run `kataloge pages {self.id}` first")
        return {p["scan"]: p for p in json.loads(path.read_text(encoding="utf-8"))}


def load(ref: str) -> Catalogue:
    """A catalogue by id (folder name under catalogues/) or path to its catalogue.toml."""
    path = Path(ref)
    if path.is_dir():
        path = path / "catalogue.toml"
    if not path.exists():
        path = CATALOGUES / ref / "catalogue.toml"
    if not path.exists():
        known = ", ".join(sorted(p.parent.name for p in CATALOGUES.glob("*/catalogue.toml")))
        raise CatalogueError(f"no catalogue {ref!r} (known: {known})")
    c = tomllib.loads(path.read_text(encoding="utf-8"))
    unknown = set(c.get("wikidata", {})) - set(FRAME_ROLES)
    if unknown:
        raise CatalogueError(
            f"{path}: [wikidata] knows only {', '.join(FRAME_ROLES)}, not {', '.join(sorted(unknown))}"
        )
    try:
        return Catalogue(
            id=path.parent.name,
            title=c["title"],
            short=c["short"],
            year=int(c["year"]),
            language=c.get("language", "de"),
            pdf=(ROOT / c["pdf"]).resolve(),
            heidelberg_id=c["heidelberg_id"],
            doi=c["doi"],
            wikidata=dict(c.get("wikidata", {})),
        )
    except KeyError as e:
        raise CatalogueError(f"{path}: missing key {e}") from e


def all_catalogues() -> list[Catalogue]:
    return [load(str(p.parent)) for p in sorted(CATALOGUES.glob("*/catalogue.toml"))]
