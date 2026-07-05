"""
ARC → IIIF Presentation 3.0 Collection — lossy projection.

Projects an ARC corpus onto a valid IIIF Collection so that any IIIF viewer
(Mirador, Universal Viewer …) can open it. The IIIF core (tree of
Collections/Manifests) is preserved; ARC additions (levels as semantics,
text selectors, direct data handles, relations, full provenance) are dropped
or survive only as display-only `metadata`.

    from arc import ArchiveCorpus
    from arc.iiif import to_iiif_collection

    corpus = ArchiveCorpus.load("examples/korrespondenz-x/corpus.json")
    collection, report = to_iiif_collection(corpus)

CLI:  python -m arc.iiif <corpus.json> [output.json]
      (Collection to stdout or file; loss report to stderr)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import ArchiveCorpus

IIIF_CONTEXT = "http://iiif.io/api/presentation/3/context.json"


def _first_iiif(record):
    """The IIIF manifest URL of the first matching instantiation (or None)."""
    for inst in record.instantiations:
        if inst.iiif:
            return inst.iiif
    return None


def _md_pair(label, value):
    return {"label": {"en": [label]}, "value": {"none": [str(value)]}}


def _archival_metadata(record):
    """Preserve archival context as IIIF `metadata` (display only)."""
    md = []
    if record.level:
        md.append(_md_pair("Level", record.level))
    if record.date:
        md.append(_md_pair("Date", record.date))
    if record.source_reference:
        md.append(_md_pair("Reference code", record.source_reference))
    pfad = " › ".join(c["label"] for c in record.context if c["label"])
    if pfad:
        md.append(_md_pair("Fonds", pfad))
    if record.holder:
        md.append(_md_pair("Archive", record.holder))
    return md


def _arc_seealso(arc_corpus_url):
    return {
        "id": arc_corpus_url,
        "type": "Dataset",
        "format": "application/ld+json",
        "profile": "https://arc.example/profile/v0.1",
        "label": {"en": ["ARC corpus – context, relations and further records"]},
    }


def _manifest_entry(record, arc_corpus_url=None):
    """A manifest reference for a record (or None if there is no manifest)."""
    manifest = _first_iiif(record)
    if not manifest:
        return None
    entry = {
        "id": manifest,
        "type": "Manifest",
        "label": record._data.get("label") or {"none": [record.id]},
    }
    md = _archival_metadata(record)
    if md:
        entry["metadata"] = md
    if arc_corpus_url:
        entry["seeAlso"] = [_arc_seealso(arc_corpus_url)]
    return entry


def _sub_id(base_id, key):
    slug = key.rstrip("/").split("/")[-1] or "group"
    return base_id.rstrip("/") + "/iiif/" + slug


def _dropped_features(corpus):
    """Human-readable list of what IIIF cannot express."""
    dropped = []
    rels = corpus.relations()
    if rels:
        dropped.append(f"{len(rels)} typed relation(s) (e.g. cito:repliesTo)")
    anns = corpus.data.get("annotations", [])
    if anns:
        dropped.append(f"{len(anns)} annotation(s) with text selectors")
    if any(inst.content for r in corpus.records for inst in r.instantiations):
        dropped.append("direct content handles (the data layer for the notebook)")
    if corpus.provenance:
        dropped.append("PROV-O provenance (only partially, as requiredStatement)")
    dropped.append("arc:level & Bond as semantics (kept only as display-only metadata)")
    return dropped


def to_iiif_collection(corpus, base_id=None, hierarchical=True, arc_corpus_url=None):
    """ARC corpus → (IIIF Collection dict, report dict).

    hierarchical=True groups manifests by their top-level fonds (partOf[0])
    into nested sub-collections — keeping the archival tree visible.
    """
    base_id = base_id or corpus.data.get("id") or "https://example.org/corpus"

    collection = {
        "@context": IIIF_CONTEXT,
        "id": base_id.rstrip("/") + "/iiif/collection",
        "type": "Collection",
        "label": corpus.data.get("label") or {"none": ["Corpus"]},
    }
    if corpus.data.get("summary"):
        collection["summary"] = corpus.data["summary"]
    if corpus.data.get("rights"):
        collection["rights"] = corpus.data["rights"]

    prov = corpus.provenance or {}
    who = (prov.get("prov:wasAttributedTo") or {}).get("id")
    when = prov.get("prov:generatedAtTime")
    if who or when:
        teile = []
        if who:
            teile.append("by " + who)
        if when:
            teile.append("on " + when)
        collection["requiredStatement"] = {
            "label": {"en": ["Compilation"]},
            "value": {"en": ["Compiled " + " ".join(teile)]},
        }

    if arc_corpus_url:
        collection["seeAlso"] = [_arc_seealso(arc_corpus_url)]

    report = {"manifests": 0, "collections": 0, "omitted": [], "dropped_features": []}

    manifestable, omitted = [], []
    for r in corpus.records:
        if _first_iiif(r):
            manifestable.append(r)
        else:
            omitted.append({
                "id": r.id, "label": r.label,
                "reason": "no IIIF manifest (text/dataset/description node only)",
            })

    if hierarchical:
        groups, order = {}, []
        for r in manifestable:
            partof = r._data.get("partOf", [])
            # Raw label (language map!) of the top-level fonds, not the
            # flattened string from record.context.
            key = partof[0].get("id") if partof else "__root__"
            label = partof[0].get("label") if partof else None
            if key not in groups:
                groups[key] = {"label": label, "records": []}
                order.append(key)
            groups[key]["records"].append(r)

        items = []
        for key in order:
            grp = groups[key]
            entries = [_manifest_entry(r, arc_corpus_url) for r in grp["records"]]
            if key == "__root__":
                items.extend(entries)
            else:
                items.append({
                    "id": _sub_id(base_id, key),
                    "type": "Collection",
                    "label": grp["label"] or {"none": [key]},
                    "items": entries,
                })
                report["collections"] += 1
        collection["items"] = items
    else:
        collection["items"] = [_manifest_entry(r, arc_corpus_url) for r in manifestable]

    report["manifests"] = len(manifestable)
    report["omitted"] = omitted
    report["dropped_features"] = _dropped_features(corpus)
    return collection, report


def format_report(report):
    lines = [
        f"IIIF projection: {report['manifests']} manifest(s) in "
        f"{report['collections']} sub-collection(s).",
    ]
    if report["omitted"]:
        lines.append(f"Not projectable ({len(report['omitted'])}):")
        for o in report["omitted"]:
            lines.append(f"  – {o['label']}  ({o['reason']})")
    if report["dropped_features"]:
        lines.append("Loss (IIIF cannot express):")
        for d in report["dropped_features"]:
            lines.append(f"  – {d}")
    return "\n".join(lines)


def _main(argv):
    opts = [a for a in argv[1:] if a.startswith("--")]
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: python -m arc.iiif <corpus.json> [output.json] [--flat] [--arc-url=<url>]", file=sys.stderr)
        return 2
    arc_url = next((o.split("=", 1)[1] for o in opts if o.startswith("--arc-url=")), None)
    corpus = ArchiveCorpus.load(args[0])
    collection, report = to_iiif_collection(
        corpus, hierarchical="--flat" not in opts, arc_corpus_url=arc_url)
    text = json.dumps(collection, ensure_ascii=False, indent=2)
    if len(args) >= 2:
        Path(args[1]).write_text(text + "\n", encoding="utf-8")
        print(f"written: {args[1]}", file=sys.stderr)
    else:
        print(text)
    print("\n" + format_report(report), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
