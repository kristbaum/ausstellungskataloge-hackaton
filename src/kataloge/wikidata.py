"""Wikidata IDs of the data model. Every ID was looked up on Wikidata (2026-12-02);
add new ones only after a lookup, never from memory."""

# classes
EXHIBITION_CATALOGUE = "Q780605"  # exhibition catalogue
ART_EXHIBITION = "Q667276"  # art exhibition
EXHIBITION_SERIES = "Q124216082"  # exhibition series
HUMAN = "Q5"

# entry kinds: class of the work, occupation of its artist (verified evidence for artist matches)
WORK_CLASS = {"painting": "Q3305213", "sculpture": "Q860861", "artwork": "Q838948"}
OCCUPATION = {"painting": "Q1028181", "sculpture": "Q1281618"}  # painter, sculptor
KIND_DE = {"painting": "Gemälde", "sculpture": "Skulptur", "artwork": "Kunstwerk"}
ARTIST_DE = {"painting": "Maler(in)", "sculpture": "Bildhauer(in)", "artwork": "Künstler(in)"}

PROPERTIES = {
    "P31": ("ist ein(e)", "wikibase-item"),
    "P106": ("Tätigkeit", "wikibase-item"),
    "P170": ("Urheber", "wikibase-item"),
    "P248": ("Fundstelle", "wikibase-item"),
    "P276": ("Ort", "wikibase-item"),
    "P304": ("Seite(n)", "string"),
    "P356": ("DOI", "external-id"),
    "P361": ("Teil von", "wikibase-item"),
    "P393": ("Ausgabe", "string"),
    "P527": ("besteht aus", "wikibase-item"),
    "P528": ("Katalognummer", "string"),
    "P577": ("Veröffentlichungsdatum", "time"),
    "P585": ("Zeitpunkt", "time"),
    "P608": ("Ausstellung", "wikibase-item"),
    "P854": ("URL der Fundstelle", "url"),
    "P921": ("Hauptthema", "wikibase-item"),
    "P953": ("Volltext-URL", "url"),
    "P972": ("Katalog", "wikibase-item"),
    "P1343": ("beschrieben in", "wikibase-item"),
    "P1476": ("Titel", "monolingualtext"),
    "P10661": ("ausgestellter Urheber", "wikibase-item"),
}


def properties() -> dict:
    return {p: {"label": label, "datatype": dt} for p, (label, dt) in PROPERTIES.items()}
