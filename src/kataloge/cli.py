"""kataloge: exhibition catalogues to Wikidata.

  kataloge list                         catalogues and how far each is
  kataloge pages <catalogue>            PDF → runs/<id>/pages/<scan>.txt + pages.json
  kataloge build <catalogue> <pipeline> extraction → runs/<id>/<pipeline>/ingest.json
  kataloge run <catalogue> <pipeline>   build, then wikibase-ingest's candidates → verify → triage → check

Pipelines: frame (catalogue, exhibition, series, venue), entries (artists, works).
wikibase-ingest is found as $WIKIBASE_INGEST, else `wikibase-ingest` on PATH.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

from kataloge import build, pdf
from kataloge.catalogue import ROOT, CatalogueError, all_catalogues, load

ADAPTER = ROOT / "adapter"
PIPELINES = ("frame", "entries")


def wikibase_ingest() -> list[str]:
    cmd = os.environ.get("WIKIBASE_INGEST") or shutil.which("wikibase-ingest")
    if not cmd:
        raise CatalogueError(
            "wikibase-ingest not found: install it (see docs/approach.md) or set WIKIBASE_INGEST "
            "to its launcher, e.g. <skill-dir>/scripts/wikibase-ingest"
        )
    return [cmd]


def run_wi(*args: str) -> int:
    print("$ wikibase-ingest", *args, file=sys.stderr)
    return subprocess.run([*wikibase_ingest(), *args], check=False).returncode


def cmd_list(_: argparse.Namespace) -> int:
    for cat in all_catalogues():
        parts = [f"{cat.id}: {cat.title}"]
        parts.append("pages ✓" if (cat.run_dir / "pages.json").exists() else "pages –")
        for p in PIPELINES:
            parts.append(f"{p} ✓" if cat.ingest_path(p).exists() else f"{p} –")
        n = len(list((cat.dir / "extraction" / "entries").glob("*.json")))
        parts.append(f"{n} extracted page(s)")
        print("  ".join(parts))
    return 0


def cmd_pages(a: argparse.Namespace) -> int:
    cat = load(a.catalogue)
    pages = pdf.write_pages(cat)
    sections = sorted({p["section"] for p in pages if p["section"]}, key=str)
    print(f"{len(pages)} pages → {cat.pages_dir} ({len(sections)} sections)")
    return 0


def cmd_build(a: argparse.Namespace) -> int:
    cat = load(a.catalogue)
    path = build.write(cat, a.pipeline)
    data = json.loads(path.read_text(encoding="utf-8"))
    print(f"{path}: {len(data['source_entities'])} entities, {len(data['claims'])} claims")
    return 0


def cmd_run(a: argparse.Namespace) -> int:
    cat = load(a.catalogue)
    if not a.no_build:
        cmd_build(a)
    ingest = str(cat.ingest_path(a.pipeline))
    # entries run twice: the first pass matches artists, the second searches the
    # works of the artists matched by then (relation search on P170)
    for _ in range(2 if a.pipeline == "entries" else 1):
        code = run_wi("run", str(ADAPTER), a.pipeline, ingest)
        if code not in (0, 1):
            return code
    return run_wi("status", ingest)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="kataloge", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="catalogues and how far each is").set_defaults(fn=cmd_list)
    s = sub.add_parser("pages", help="PDF → page texts and pages.json")
    s.add_argument("catalogue")
    s.set_defaults(fn=cmd_pages)
    for name, fn, help_ in (
        ("build", cmd_build, "extraction → ingest file"),
        ("run", cmd_run, "build, then reconcile, verify, triage"),
    ):
        s = sub.add_parser(name, help=help_)
        s.add_argument("catalogue")
        s.add_argument("pipeline", choices=PIPELINES)
        if name == "run":
            s.add_argument("--no-build", action="store_true", help="keep the ingest file (and its candidates)")
        s.set_defaults(fn=fn)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except CatalogueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
