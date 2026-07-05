"""Test of the EAD → ARC converter (+ EAD→ARC→IIIF pipeline)."""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arc import ArchiveCorpus                       # noqa: E402
from arc.ead import ead_to_arc, summary             # noqa: E402
from arc.iiif import to_iiif_collection             # noqa: E402

EAD = ROOT / "examples" / "ead-demo" / "finding-aid.xml"
OUT = ROOT / "examples" / "ead-demo" / "corpus.json"
SCHEMA = ROOT / "schema" / "arc.schema.json"
EAD_URL = "https://archiv-a.example/ead/nachlass-x.xml"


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
    doc = ead_to_arc(EAD, ead_url=EAD_URL)

    import jsonschema
    jsonschema.validate(doc, json.loads(SCHEMA.read_text("utf-8")))
    print("Schema: valid against arc.schema.json")

    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    corpus = ArchiveCorpus.load(OUT)

    check("7 records", len(corpus) == 7)
    levels = Counter(r.level for r in corpus)
    check("levels: 1 fonds / 2 series / 3 file / 1 item",
          (levels["fonds"], levels["series"], levels["file"], levels["item"]) == (1, 2, 3, 1))

    digitized = [r for r in corpus if r.instantiations]
    check("3 digitized (from <dao>)", len(digitized) == 3)
    check("4 description-only (no <dao>)",
          len([r for r in corpus if not r.instantiations]) == 4)

    korr5 = next(r for r in corpus if r.source_reference == "CH-A 1234, Korr. 5")
    check("Korr.5 bond chain = fonds › series",
          [c["level"] for c in korr5.context] == ["fonds", "series"])
    inst = korr5.instantiation("image")
    check("Korr.5 has an image instantiation with a IIIF manifest",
          inst is not None and bool(inst.iiif))
    check("Korr.5 has 2 instantiations (multiple <dao> in a <daogrp>)",
          len(korr5.instantiations) == 2)
    check("Korr.5 holder = Archiv A", korr5.holder == "Archiv A")
    check("Korr.5 links back to the EAD via seeAlso",
          any(s.get("profile") == "ead" for s in korr5._data.get("seeAlso", [])))

    korr7 = next(r for r in corpus if r.source_reference == "CH-A 1234, Korr. 7")
    check("Korr.7 (undigitized) is a description-only node",
          len(korr7.instantiations) == 0)

    fonds = next(r for r in corpus if r.level == "fonds")
    check("fonds carries <scopecontent> as summary", bool(fonds.summary))
    korr_series = next(r for r in corpus
                       if r.level == "series" and (r.label or "").startswith("Korrespondenz"))
    check("series Korrespondenz carries <scopecontent> as summary",
          korr_series.summary is not None and "Korrespondenz" in korr_series.summary)

    # EAD → ARC → IIIF pipeline
    coll, _ = to_iiif_collection(corpus)
    check("EAD→ARC→IIIF projection yields 3 manifests", count_manifests(coll) == 3)

    print(f"\nwritten: {OUT.relative_to(ROOT)}")
    print(summary(doc))
    print("All checks passed.")


if __name__ == "__main__":
    main()
