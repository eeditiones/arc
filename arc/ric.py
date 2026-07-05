"""
ARC → RiC-O 1.1 (Records in Contexts Ontology) — crosswalk.

Second ontology crosswalk (counterpart: arc.linked_art → CIDOC / Linked Art).
RiC-O is archive-native — this is where the archival depth shows: ALL records are
carried (including the non-digitized one and the data record), holdings are typed
RecordSets, and the instantiation separation is built into the model itself.

Mapping (RiC-O 1.1, ns https://www.ica.org/standards/RiC/ontology#):
- Corpus              → rico:RecordSet (type ric-rst:Collection)
- Fonds/Series/File   → rico:RecordSet + rico:hasOrHadType → ric-rst:Fonds/Series/File
- Membership          → rico:isDirectlyIncludedIn
- Record (item)       → rico:Record
- arc:instantiations  → rico:hasOrHadInstantiation → rico:Instantiation
- arc:sourceReference → rico:identifier
- arc:date            → rico:hasCreationDate → rico:Date
- arc:holder          → rico:hasOrHadHolder → rico:CorporateBody
- Title               → rico:title (subproperty of rico:name)

    from arc import ArchiveCorpus
    from arc.ric import to_ric_o
    doc, report = to_ric_o(ArchiveCorpus.load("…/corpus.json"))

CLI:  python -m arc.ric <corpus.json> [output.json]

Verified against RiC-O 1.1 (May 2025): the record-set-type individuals live in a
separate vocabulary namespace (prefix ric-rst:), not in rico:; rico:expressedDate
is confirmed (with rico:normalizedDateValue as its machine-readable companion).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import ArchiveCorpus

RICO = "https://www.ica.org/standards/RiC/ontology#"
RIC_RST = "https://www.ica.org/standards/RiC/vocabularies/recordSetTypes#"
RIC_CONTEXT = {
    "rico": RICO,
    "ric-rst": RIC_RST,
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
}

# arc:level → RiC-O record-set-type individual, from the ric-rst: vocabulary
# (a SEPARATE namespace, not rico:). RiC-O 1.1 defines exactly four individuals:
# Fonds, Series, File, Collection. Levels without a matching individual are emitted
# as a plain rico:RecordSet with no record-set type.
LEVEL_TYPE = {
    "fonds": "ric-rst:Fonds",
    "series": "ric-rst:Series",
    "file": "ric-rst:File",
}


def _inst_url(inst):
    if inst.iiif:
        return inst.iiif
    for src in (inst.content, inst.original):
        if isinstance(src, dict) and src.get("id"):
            return src["id"]
    return None


def to_ric_o(corpus):
    corpus_set_id = (corpus.data.get("id") or "urn:arc:corpus") + "#recordset"
    nodes = [{
        "@id": corpus_set_id, "@type": "rico:RecordSet",
        "rico:title": corpus.label or "Corpus",
        "rico:hasOrHadType": {"@id": "ric-rst:Collection"},
    }]

    # Holdings as typed RecordSets (nested via isDirectlyIncludedIn)
    seen = set()
    for rec in corpus:
        prev = corpus_set_id
        for a in rec.context:
            if a["id"] not in seen:
                seen.add(a["id"])
                node = {
                    "@id": a["id"], "@type": "rico:RecordSet",
                    "rico:title": a["label"],
                    "rico:isDirectlyIncludedIn": {"@id": prev},
                }
                t = LEVEL_TYPE.get(a["level"])
                if t:
                    node["rico:hasOrHadType"] = {"@id": t}
                nodes.append(node)
            prev = a["id"]

    # Records
    for rec in corpus:
        parent = rec.context[-1]["id"] if rec.context else corpus_set_id
        node = {
            "@id": rec.id, "@type": "rico:Record",
            "rico:title": rec.label,
            "rico:isDirectlyIncludedIn": {"@id": parent},
        }
        if rec.source_reference:
            node["rico:identifier"] = rec.source_reference
        if rec.date:
            node["rico:hasCreationDate"] = {"@type": "rico:Date", "rico:expressedDate": rec.date}
        if rec.holder:
            node["rico:hasOrHadHolder"] = {"@type": "rico:CorporateBody", "rico:name": rec.holder}
        insts = []
        for i in rec.instantiations:
            inst = {"@type": "rico:Instantiation"}
            url = _inst_url(i)
            if url:
                inst["rico:identifier"] = url
            if i.type:
                inst["rdfs:label"] = i.type
            insts.append(inst)
        if insts:
            node["rico:hasOrHadInstantiation"] = insts
        nodes.append(node)

    doc = {"@context": RIC_CONTEXT, "@graph": nodes}
    n_desc_only = sum(1 for r in corpus if len(r.instantiations) == 0)
    report = {
        "record_sets": len(seen) + 1,
        "records": len(corpus.records),
        "description_only_carried": n_desc_only,
        "not_carried": [
            "cito relations (no direct RiC 'replies to'; would need rico:Relation reification)",
        ],
    }
    return doc, report


def format_report(report):
    lines = [
        f"RiC-O: {report['records']} rico:Record in {report['record_sets']} rico:RecordSet; "
        f"{report['description_only_carried']} description-only carried.",
        "Not carried:",
    ]
    lines += ["  – " + x for x in report["not_carried"]]
    return "\n".join(lines)


def _main(argv):
    if len(argv) < 2:
        print("usage: python -m arc.ric <corpus.json> [output.json]", file=sys.stderr)
        return 2
    doc, report = to_ric_o(ArchiveCorpus.load(argv[1]))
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
