"""Test of the IIIF collection projector + generation of the collection file."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arc import ArchiveCorpus                      # noqa: E402
from arc.iiif import to_iiif_collection, format_report, IIIF_CONTEXT  # noqa: E402

CORPUS = ROOT / "examples" / "korrespondenz-x" / "corpus.json"
OUT = ROOT / "examples" / "korrespondenz-x" / "iiif-collection.json"


def check(label, cond):
    print(("  OK  " if cond else " FAIL ") + label)
    if not cond:
        raise SystemExit(1)


def validate_iiif_structure(coll):
    """Lightweight, offline structural invariants of a IIIF collection."""
    assert coll.get("@context") == IIIF_CONTEXT, "wrong @context"
    assert coll.get("type") == "Collection", "top-level is not a Collection"
    assert isinstance(coll.get("id"), str) and coll["id"].startswith("http")
    assert coll.get("label"), "Collection without label"
    manifests = 0

    def walk(node):
        nonlocal manifests
        for item in node.get("items", []):
            t = item.get("type")
            assert t in ("Manifest", "Collection"), f"disallowed items type: {t}"
            assert item.get("id", "").startswith("http"), "id is not a URL"
            # IIIF requires label as a language map (JSON object), not as a string
            assert isinstance(item.get("label"), dict), f"{t}: label is not a language map"
            if t == "Manifest":
                manifests += 1
            else:
                assert "items" in item, "Sub-collection without items"
                walk(item)

    walk(coll)
    return manifests


def main():
    corpus = ArchiveCorpus.load(CORPUS)
    coll, report = to_iiif_collection(corpus)

    manifests = validate_iiif_structure(coll)
    print("IIIF structure: valid")

    check("2 sub-collections (holdings)", report["collections"] == 2)
    check("4 manifests projected", report["manifests"] == 4)
    check("Structure walk also counts 4 manifests", manifests == 4)
    check("2 records not projectable (description + dataset)",
          len(report["omitted"]) == 2)
    check("Lost features reported", len(report["dropped_features"]) >= 3)

    # Manifest URLs must match the arc:iiif values
    projected = set()
    def collect(node):
        for i in node.get("items", []):
            if i["type"] == "Manifest":
                projected.add(i["id"])
            else:
                collect(i)
    collect(coll)
    expected = {inst.iiif for r in corpus for inst in r.instantiations if inst.iiif}
    check("projected manifest URLs == arc:iiif values", projected == expected)

    # requiredStatement from provenance
    check("requiredStatement generated from provenance", "requiredStatement" in coll)

    # One manifest carries the archival context as display-only metadata
    first_sub = next(i for i in coll["items"] if i["type"] == "Collection")
    first_man = first_sub["items"][0]
    check("Manifest carries archival metadata", "metadata" in first_man)

    OUT.write_text(json.dumps(coll, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwritten: {OUT.relative_to(ROOT)}")
    print("\n" + format_report(report))
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
