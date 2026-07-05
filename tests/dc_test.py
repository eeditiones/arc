"""Test of the OAI-PMH / Dublin Core → ARC converter."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arc import ArchiveCorpus                       # noqa: E402
from arc.dc import oai_dc_to_arc, summary           # noqa: E402
from arc.iiif import to_iiif_collection             # noqa: E402

OAI = ROOT / "examples" / "oai-demo" / "listrecords.xml"
OUT = ROOT / "examples" / "oai-demo" / "corpus.json"
SCHEMA = ROOT / "schema" / "arc.schema.json"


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
    doc = oai_dc_to_arc(OAI, label="Archiv A — OAI-DC harvest")

    import jsonschema
    jsonschema.validate(doc, json.loads(SCHEMA.read_text("utf-8")))
    print("Schema: valid against arc.schema.json")

    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    corpus = ArchiveCorpus.load(OUT)

    check("3 records (deleted record skipped)", len(corpus) == 3)
    check("deleted record is absent",
          all("geloescht" not in (r.id or "") for r in corpus))

    letter = next(r for r in corpus if r.source_reference == "CH-A 1234, Korr. 5")
    check("dc:title → label", letter.label == "Brief X an Y, 4. März 1897")
    check("dc:description → summary", letter.summary is not None)
    check("dc:date → arc:date", letter.date == "1897-03-04")
    check("dc:creator → agents", any(a for a in letter.agents))
    check("manifest dc:identifier → image instantiation with IIIF",
          letter.instantiation("image") is not None and bool(letter.instantiation("image").iiif))
    check("OAI setSpec → partOf (record set)",
          [c["label"] for c in letter.context] == ["korrespondenz"])
    check("landing-page dc:relation → homepage",
          bool(letter._data.get("homepage")))

    photo = next(r for r in corpus if r.source_reference == "CH-A 1234, Foto 1")
    check("plain image URL → image instantiation (not IIIF)",
          photo.instantiation("image") is not None and not photo.instantiation("image").iiif)

    korr7 = next(r for r in corpus if r.source_reference == "CH-A 1234, Korr. 7")
    check("record with no media URL → description-only node",
          len(korr7.instantiations) == 0 and korr7.summary is not None)

    coll, _ = to_iiif_collection(corpus)
    check("DC→ARC→IIIF projection yields 1 manifest (only the letter has one)",
          count_manifests(coll) == 1)

    print(f"\nwritten: {OUT.relative_to(ROOT)}")
    print(summary(doc))
    print("All checks passed.")


if __name__ == "__main__":
    main()
