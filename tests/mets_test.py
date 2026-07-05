"""Test of the METS → ARC converter (MODS + DC + fileSec/structMap)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arc import ArchiveCorpus                       # noqa: E402
from arc.mets import mets_to_arc, summary           # noqa: E402
from arc.iiif import to_iiif_collection             # noqa: E402

METS = ROOT / "examples" / "mets-demo" / "album.mets.xml"
OUT = ROOT / "examples" / "mets-demo" / "corpus.json"
SCHEMA = ROOT / "schema" / "arc.schema.json"
METS_URL = "https://archiv-a.example/mets/album-1.xml"


def check(label, cond):
    print(("  OK  " if cond else " FAIL ") + label)
    if not cond:
        raise SystemExit(1)


def count_manifests(node):
    n = 0
    for it in node.get("items", []):
        n += 1 if it.get("type") == "Manifest" else count_manifests(it)
    return n


def main():
    doc = mets_to_arc(METS, mets_url=METS_URL)

    import jsonschema
    jsonschema.validate(doc, json.loads(SCHEMA.read_text("utf-8")))
    print("Schema: valid against arc.schema.json")

    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    corpus = ArchiveCorpus.load(OUT)

    check("2 records (described divs; the page rolled up)", len(corpus) == 2)

    album = next(r for r in corpus if r.source_reference == "CH-A 1234, Album 1")
    check("album title from MODS", album.label == "Fotoalbum X")
    check("album date from MODS", album.date == "1895")
    check("album creator from MODS", any(a for a in album.agents))
    check("album has an image instantiation with a IIIF manifest",
          album.instantiation("image") is not None and bool(album.instantiation("image").iiif))
    check("album rolled up the undescribed page's MASTER file",
          any((i.original or {}).get("id", "").endswith("bl2.tif") for i in album.instantiations))
    check("album seeAlso → the METS document",
          any(s.get("profile") == "mets" for s in album._data.get("seeAlso", [])))

    photo = next(r for r in corpus if r.source_reference == "CH-A 1234, Album 1, Bl. 1")
    check("photograph title from DC", photo.label == "Porträt Y")
    check("photograph creator from DC", any(a for a in photo.agents))
    check("photograph is a child of the album (partOf)", len(photo.context) == 1)
    check("photograph has 2 instantiations (THUMBS skipped)",
          len(photo.instantiations) == 2)
    check("all photograph instantiations are images",
          all(i.type == "image" for i in photo.instantiations))

    coll, _ = to_iiif_collection(corpus)
    check("METS→ARC→IIIF projection yields 1 manifest (only the album has one)",
          count_manifests(coll) == 1)

    print(f"\nwritten: {OUT.relative_to(ROOT)}")
    print(summary(doc))
    print("All checks passed.")


if __name__ == "__main__":
    main()
