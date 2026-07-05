"""Test of the ontology crosswalks ARC → Linked Art and ARC → RiC-O."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arc import ArchiveCorpus                                  # noqa: E402
from arc.linked_art import to_linked_art, LA_CONTEXT, format_report as la_report  # noqa: E402
from arc.ric import to_ric_o, RICO, format_report as ric_report                    # noqa: E402

CORPUS = ROOT / "examples" / "korrespondenz-x" / "corpus.json"
OUT_LA = ROOT / "examples" / "korrespondenz-x" / "linked-art.json"
OUT_RIC = ROOT / "examples" / "korrespondenz-x" / "ric-o.json"


def check(label, cond):
    print(("  OK  " if cond else " FAIL ") + label)
    if not cond:
        raise SystemExit(1)


def main():
    corpus = ArchiveCorpus.load(CORPUS)

    # ---- Linked Art ----
    la, la_rep = to_linked_art(corpus)
    check("Linked Art @context korrekt", la["@context"] == LA_CONTEXT)
    graph = la["@graph"]
    objs = [n for n in graph if n["type"] == "HumanMadeObject"]
    sets = [n for n in graph if n["type"] == "Set"]
    check("6 HumanMadeObjects", len(objs) == 6)
    check("4 Sets (corpus + estate X + correspondence + holding Y)", len(sets) == 4)
    check("every object has member_of", all("member_of" in o for o in objs))
    with_iiif = [o for o in objs if "subject_of" in o]
    check("4 objects with IIIF DigitalObject", len(with_iiif) == 4)
    check("Report: 2 without IIIF (carried nonetheless)", la_rep["without_iiif"] == 2)
    check("Report lists non-transferred cito relations",
          any("cito" in x for x in la_rep["not_carried"]))
    print("  →", la_report(la_rep).splitlines()[0])

    # ---- RiC-O ----
    ric, ric_rep = to_ric_o(corpus)
    check("RiC @context binds rico namespace", ric["@context"]["rico"] == RICO)
    rgraph = ric["@graph"]
    records = [n for n in rgraph if n["@type"] == "rico:Record"]
    rsets = [n for n in rgraph if n["@type"] == "rico:RecordSet"]
    check("6 rico:Record (ARC carries ALL, not just the 4 with an image)", len(records) == 6)
    check("4 rico:RecordSet", len(rsets) == 4)
    check("Holdings typed (rico:hasOrHadType)",
          all("rico:hasOrHadType" in s for s in rsets if s["rico:title"] != corpus.label))
    check("every record isDirectlyIncludedIn", all("rico:isDirectlyIncludedIn" in r for r in records))
    desc = [r for r in records if "rico:hasOrHadInstantiation" not in r]
    check("1 description node without instantiation carried", len(desc) == 1)
    check("Report counts 1 description-only", ric_rep["description_only_carried"] == 1)
    print("  →", ric_report(ric_rep).splitlines()[0])

    OUT_LA.write_text(json.dumps(la, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_RIC.write_text(json.dumps(ric, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nwritten: {OUT_LA.relative_to(ROOT)} · {OUT_RIC.relative_to(ROOT)}")
    print("All checks passed.")


if __name__ == "__main__":
    main()
