"""The notability decision point: may an entity without a Wikidata item get a new one?

Every entity that may be created passes through `decide`. Its answer becomes the
entity's ``on_no_match`` (what happens when reconciliation finds no item) and a
line in its ``hint``, so reviewers see why.

The rules are still to be defined (hackathon). Until then the default is
conservative:

- catalogue, exhibition, exhibition series: may be created, after a curator
  reviewed the batch (published works and events with a catalogue are notable);
- venues, artists, artworks: never created automatically; with no match they
  stay with a curator ("notability pending"). Statements on items that exist
  (an existing painting's exhibition history, the exhibition's artists) are
  not affected.

A rule gets the entity and the facts the catalogue gives about it (the
extraction), e.g. "an artwork is created only if it is illustrated in the
catalogue, has an owner, or is matched in another catalogue", or "an artist only
with a GND record". Add rules here; keep each one a few lines with its reason.
"""

from __future__ import annotations

from dataclasses import dataclass

FRAME_CREATABLE = {"catalogue", "exhibition", "series"}


@dataclass
class Decision:
    on_no_match: str  # create | curator | drop
    reason: str


def decide(kind: str, facts: dict | None = None) -> Decision:
    if kind in FRAME_CREATABLE:
        return Decision("create", "Notability: catalogues, exhibitions and series may be created (curator review).")
    return Decision(
        "curator",
        "Notability: rules pending, no automatic creation; without a match a curator keeps it.",
    )
