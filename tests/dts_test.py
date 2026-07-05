"""Test of the DTS export adapter + generation of the DTS documents."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arc import ArchiveCorpus                       # noqa: E402
from arc.dts import (                               # noqa: E402
    DTS_CONTEXT, entry, to_dts_collection, to_dts_subcollection,
    to_dts_navigation, dts_document, format_report, _group_textable, _slug,
)

CORPUS = ROOT / "examples" / "korrespondenz-x" / "corpus.json"
OUTDIR = ROOT / "examples" / "korrespondenz-x" / "dts"


def check(label, cond):
    print(("  OK  " if cond else " FAIL ") + label)
    if not cond:
        raise SystemExit(1)


def validate_collection(coll):
    assert coll["@context"] == DTS_CONTEXT
    assert coll["@type"] == "Collection"
    assert coll["dtsVersion"] == "1.0"
    assert "member" in coll and coll["totalChildren"] == len(coll["member"])
    for m in coll["member"]:
        assert m["@type"] in ("Collection", "Resource")
        assert m.get("@id") and m.get("title")
        if m["@type"] == "Resource":
            for k in ("navigation", "document", "citationTrees", "mediaTypes"):
                assert k in m, f"Resource without {k}"


def validate_navigation(nav, expected_units):
    assert nav["@context"] == DTS_CONTEXT
    assert nav["@type"] == "Navigation"
    assert nav["resource"]["@type"] == "Resource"
    assert nav["resource"]["citationTrees"][0]["@type"] == "CitationTree"
    assert len(nav["member"]) == expected_units
    for i, u in enumerate(nav["member"], start=1):
        assert u["@type"] == "CitableUnit"
        assert u["identifier"] == str(i)
        assert u["level"] == 1 and u["parent"] is None


def main():
    corpus = ArchiveCorpus.load(CORPUS)

    # Entry
    e = entry()
    check("Entry has 3 URI templates",
          all(k in e for k in ("collection", "navigation", "document")))
    check("Entry @type == EntryPoint", e["@type"] == "EntryPoint")

    # Root collection
    coll, report = to_dts_collection(corpus)
    validate_collection(coll)
    print("DTS root collection: valid")
    check("2 sub-collections (holdings)", report["collections"] == 2)
    check("4 text resources", report["resources"] == 4)
    check("2 records not exported (image-only/dataset/description)",
          len(report["omitted"]) == 2)
    check("not_carried reported (images/relations/provenance…)",
          len(report["not_carried"]) >= 3)
    check("Root members are sub-collections",
          all(m["@type"] == "Collection" for m in coll["member"]))

    # Sub-collection (collection?id=<sub>)
    groups, order = _group_textable(corpus)
    sub_id = next(k for k in order if k != "__root__")
    sub = to_dts_subcollection(corpus, sub_id)
    validate_collection(sub)
    check("Sub-collection lists resource members",
          all(m["@type"] == "Resource" for m in sub["member"]))

    # Navigation of a letter (3 paragraphs expected)
    rec = corpus.get("https://archiv-a.example/item/1897-03-04")
    nav = to_dts_navigation(rec)
    validate_navigation(nav, expected_units=3)
    print("DTS navigation: valid (3 CitableUnits / paragraphs)")

    # Document endpoint: ref, range, TEI wrapper
    frag1 = dts_document(rec, ref=1)
    check("document(ref=1) returns first paragraph",
          frag1.startswith("Verehrter Y"))
    rng = dts_document(rec, start=1, end=2)
    check("document(start=1,end=2) spans two paragraphs",
          "Verehrter Y" in rng and "Manuskript" in rng)
    tei = dts_document(rec, ref=1, media_type="application/tei+xml")
    check("document(mediaType=tei) wrapped in dts:wrapper",
          "dts:wrapper" in tei and 'xmlns:dts="https://w3id.org/api/dts#"' in tei)

    # Generate files
    (OUTDIR / "navigation").mkdir(parents=True, exist_ok=True)
    (OUTDIR / "document").mkdir(parents=True, exist_ok=True)

    def dump(obj, path):
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    dump(entry(), OUTDIR / "entry.json")
    dump(coll, OUTDIR / "collection.json")
    for key in order:
        if key == "__root__":
            continue
        dump(to_dts_subcollection(corpus, key), OUTDIR / f"collection.{_slug(key)}.json")
        for r in groups[key]["records"]:
            dump(to_dts_navigation(r), OUTDIR / "navigation" / f"{_slug(r.id)}.json")
            (OUTDIR / "document" / f"{_slug(r.id)}.ref1.txt").write_text(
                dts_document(r, ref=1) + "\n", encoding="utf-8")

    print(f"\nwritten to: {OUTDIR.relative_to(ROOT)}/")
    print("\n" + format_report(report))
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
