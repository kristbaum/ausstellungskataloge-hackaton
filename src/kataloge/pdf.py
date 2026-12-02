"""PDF → one layout text per page, and pages.json with each page's printed label,
Heidelberg scan number and section.

UB Heidelberg's PDFs carry everything a reference needs: page labels such as
``3 [19]`` (printed page 3, scan 19, i.e. viewer page .../0019) and bookmarks for
the catalogue's sections (Saal 2, Cabinet 25, …). The text is the OCR layer;
``pdftotext -layout`` keeps two-column pages side by side, so a catalogue
number stays on the line of its entry.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

from pypdf import PdfReader

from kataloge.catalogue import Catalogue, CatalogueError

LABEL = re.compile(r"^(?P<label>.*?)\s*\[(?P<scan>\d+)\]$")


def _outline(reader: PdfReader) -> list[tuple[int, str]]:
    """(pdf page index, title) of every bookmark, in page order."""
    out: list[tuple[int, str]] = []

    def walk(items):
        for x in items:
            if isinstance(x, list):
                walk(x)
            else:
                out.append((reader.get_destination_page_number(x), str(x.title)))

    walk(reader.outline)
    return sorted(out, key=lambda t: t[0])


def _texts(cat: Catalogue) -> list[str]:
    if not shutil.which("pdftotext"):
        raise CatalogueError("pdftotext not found: install poppler-utils (apt install poppler-utils)")
    out = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(cat.pdf), "-"], check=True, capture_output=True
    ).stdout.decode("utf-8")
    return out.split("\f")


def write_pages(cat: Catalogue) -> list[dict]:
    if not cat.pdf.exists():
        raise CatalogueError(f"{cat.pdf} is missing: download the PDF from {cat.volume_url}")
    reader = PdfReader(cat.pdf)
    texts = _texts(cat)
    outline = _outline(reader)
    cat.pages_dir.mkdir(parents=True, exist_ok=True)
    pages = []
    for i in range(len(reader.pages)):
        m = LABEL.match(reader.page_labels[i] or "")
        if not m:  # the cover sheet UB Heidelberg puts in front
            continue
        scan = int(m["scan"])
        section = next((title for page, title in reversed(outline) if page <= i), None)
        path = cat.pages_dir / f"{scan:04d}.txt"
        path.write_text(texts[i] if i < len(texts) else "", encoding="utf-8")
        pages.append(
            {
                "scan": scan,
                "label": m["label"],
                "pdf_page": i + 1,
                "section": section,
                "url": cat.scan_url(scan),
                "text_path": str(path.relative_to(cat.run_dir)),
            }
        )
    (cat.run_dir / "pages.json").write_text(json.dumps(pages, ensure_ascii=False, indent=1), encoding="utf-8")
    return pages
