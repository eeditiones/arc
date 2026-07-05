"""
ARC → Linked Art (JSON-LD profile of CIDOC-CRM) — crosswalk.

One of two optional ontology crosswalks (counterpart: arc.ric → RiC-O).
Because ARC stays ontology-neutral, the same corpus can be projected either into
the CIDOC / Linked Art world (wide adoption) or into RiC-O (archival depth).

Mapping (Linked Art 1.0):
- Corpus            → Set (classified as "collections", AAT 300025976)
- Fonds/Series …   → nested Sets, membership via member_of
- Record           → HumanMadeObject, member_of its holding
- arc:level        → classified_as (Type)
- arc:sourceReference → identified_by Identifier
- arc:holder       → current_owner
- IIIF manifest    → subject_of DigitalObject (conforms_to IIIF Presentation)

Unlike IIIF, Linked Art carries ALL records (including non-digitized ones and
data records) — just without image display.

    from arc import ArchiveCorpus
    from arc.linked_art import to_linked_art
    doc, report = to_linked_art(ArchiveCorpus.load("…/corpus.json"))

CLI:  python -m arc.linked_art <corpus.json> [output.json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import ArchiveCorpus

LA_CONTEXT = "https://linked.art/ns/v1/linked-art.json"
AAT_COLLECTION = "http://vocab.getty.edu/aat/300025976"  # "collections (object groupings)"
IIIF_PRESENTATION = "http://iiif.io/api/presentation/"


def _name(content):
    return {"type": "Name", "content": content}


def _type(label, id=None):
    t = {"type": "Type", "_label": label}
    if id:
        t["id"] = id
    return t


def _first_iiif(record):
    for i in record.instantiations:
        if i.iiif:
            return i.iiif
    return None


def to_linked_art(corpus):
    corpus_set_id = (corpus.data.get("id") or "urn:arc:corpus") + "/set"
    corpus_label = corpus.label or "Corpus"
    nodes = [{
        "id": corpus_set_id, "type": "Set", "_label": corpus_label,
        "identified_by": [_name(corpus_label)],
        "classified_as": [_type("collections", AAT_COLLECTION)],
    }]

    # Holdings (Fonds/Series …) from partOf as nested Sets
    seen = set()
    for rec in corpus:
        prev = corpus_set_id
        for a in rec.context:
            if a["id"] not in seen:
                seen.add(a["id"])
                nodes.append({
                    "id": a["id"], "type": "Set", "_label": a["label"],
                    "identified_by": [_name(a["label"])],
                    "classified_as": [_type(a["level"])],
                    "member_of": [{"id": prev, "type": "Set"}],
                })
            prev = a["id"]

    # Records → HumanMadeObject
    without_iiif = 0
    for rec in corpus:
        parent = rec.context[-1]["id"] if rec.context else corpus_set_id
        obj = {
            "id": rec.id, "type": "HumanMadeObject", "_label": rec.label,
            "identified_by": [_name(rec.label)],
            "classified_as": [_type(rec.level)],
            "member_of": [{"id": parent, "type": "Set"}],
        }
        if rec.source_reference:
            obj["identified_by"].append({"type": "Identifier", "content": rec.source_reference})
        if rec.holder:
            obj["current_owner"] = [{"type": "Group", "_label": rec.holder}]
        iiif = _first_iiif(rec)
        if iiif:
            obj["subject_of"] = [{
                "type": "DigitalObject", "_label": "IIIF Manifest",
                "conforms_to": [{"id": IIIF_PRESENTATION, "type": "InformationObject"}],
                "access_point": [{"id": iiif, "type": "DigitalObject"}],
            }]
        else:
            without_iiif += 1
        nodes.append(obj)

    doc = {"@context": LA_CONTEXT, "@graph": nodes}
    report = {
        "sets": len(seen) + 1,
        "objects": len(corpus.records),
        "without_iiif": without_iiif,
        "not_carried": [
            "cito relations (Linked Art is event-centric; no direct 'replies to')",
            "direct content handles (the data layer for the notebook)",
            "DTS citation trees",
        ],
    }
    return doc, report


def format_report(report):
    return (
        f"Linked Art: {report['objects']} HumanMadeObject(s) in {report['sets']} Set(s); "
        f"{report['without_iiif']} without IIIF (carried nonetheless).\n"
        "Not carried:\n" + "\n".join("  – " + x for x in report["not_carried"])
    )


def _main(argv):
    if len(argv) < 2:
        print("usage: python -m arc.linked_art <corpus.json> [output.json]", file=sys.stderr)
        return 2
    doc, report = to_linked_art(ArchiveCorpus.load(argv[1]))
    text = json.dumps(doc, ensure_ascii=False, indent=2)
    if len(argv) >= 3:
        Path(argv[2]).write_text(text + "\n", encoding="utf-8")
        print(f"written: {argv[2]}", file=sys.stderr)
    else:
        print(text)
    print("\n" + format_report(report), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
