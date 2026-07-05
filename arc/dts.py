"""
ARC → DTS 1.0 (Distributed Text Services) — export adapter for the text side.

Counterpart to the IIIF projector: projects the *text* instantiations of an
ARC corpus onto DTS 1.0 responses (Entry / Collection / Navigation / Document),
so that DTS-capable clients (e.g. MyCapytain) can navigate and retrieve the
texts. Faithful to DTS 1.0 (spec: https://dtsapi.org, @context
https://dtsapi.org/context/v1.0.json).

Because archival letters usually have no canonical citation structure, the
adapter creates a simple **paragraph citation tree** (`citeType: "paragraph"`) —
enough for Navigation and Document to actually work. Structured texts
(TEI editions) could supply their own tree instead.

Not carried by DTS (stays with IIIF/ARC): images/IIIF manifests, datasets,
cito relations, PROV-O provenance, W3C text selectors (DTS uses its ref system).

    from arc import ArchiveCorpus
    from arc.dts import to_dts_collection, to_dts_navigation, dts_document

CLI:  python -m arc.dts <corpus.json> <output-folder>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from . import ArchiveCorpus

DTS_CONTEXT = "https://dtsapi.org/context/v1.0.json"
DTS_VERSION = "1.0"


# --------------------------------------------------------------------------- #
# Helper functions
# --------------------------------------------------------------------------- #

def _flat(langmap):
    if langmap is None or isinstance(langmap, str):
        return langmap
    if isinstance(langmap, dict):
        for k in ("de", "en", "none"):
            if k in langmap:
                v = langmap[k]
                return v[0] if isinstance(v, list) else v
        for v in langmap.values():
            return v[0] if isinstance(v, list) else v
    return None


def _dc_title(langmap):
    """ARC language map → DTS `dublinCore.title` (list of {lang,value})."""
    if isinstance(langmap, str):
        return {"title": [{"value": langmap}]}
    if not isinstance(langmap, dict):
        return None
    entries = []
    for lang, vals in langmap.items():
        vals = vals if isinstance(vals, list) else [vals]
        for v in vals:
            entries.append({"value": v} if lang == "none" else {"lang": lang, "value": v})
    return {"title": entries} if entries else None


def _has_text(record):
    return record.instantiation("text") is not None


def _paragraphs(record):
    """Text of a record → paragraphs (split on blank lines) or None."""
    inst = record.instantiation("text")
    if inst is None:
        return None
    text = inst.load_text()
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text.strip())]
    return [b for b in blocks if b]


def _citation_trees(cite_by="paragraph"):
    return [{
        "@type": "CitationTree",
        "citeStructure": [{"@type": "CiteStructure", "citeType": cite_by}],
    }]


def _resource_stub(record, base_url, include_trees=True):
    """A DTS `Resource` object for a text-bearing record."""
    rid = record.id
    paras = _paragraphs(record) or []
    stub = {
        "@id": rid,
        "@type": "Resource",
        "title": _flat(record._data.get("label")) or rid,
        "totalParents": 1,
        "totalChildren": len(paras),
        "collection": f"{base_url}/collection?id={rid}{{&page,nav}}",
        "document": f"{base_url}/document?resource={rid}{{&ref,start,end,tree,mediaType}}",
        "navigation": f"{base_url}/navigation?resource={rid}{{&ref,down,start,end,tree,page}}",
        "mediaTypes": ["text/plain"],
    }
    dc = _dc_title(record._data.get("label"))
    if dc:
        stub["dublinCore"] = dc
    if include_trees:
        stub["citationTrees"] = _citation_trees()
    return stub


def _subcollection_stub(key, grp, base_url):
    stub = {
        "@id": key,
        "@type": "Collection",
        "title": _flat(grp["label"]) or key,
        "collection": f"{base_url}/collection?id={key}{{&page,nav}}",
        "totalParents": 1,
        "totalChildren": len(grp["records"]),
    }
    dc = _dc_title(grp["label"])
    if dc:
        stub["dublinCore"] = dc
    return stub


def _group_textable(corpus):
    """Group text records by top-level fonds (partOf[0])."""
    groups, order = {}, []
    for r in corpus.records:
        if not _has_text(r):
            continue
        partof = r._data.get("partOf", [])
        key = partof[0].get("id") if partof else "__root__"
        label = partof[0].get("label") if partof else None
        if key not in groups:
            groups[key] = {"label": label, "records": []}
            order.append(key)
        groups[key]["records"].append(r)
    return groups, order


def _not_carried(corpus):
    notes = []
    n_img = sum(1 for r in corpus.records for i in r.instantiations
                if i.type in ("image", "moving-image", "audio"))
    if n_img:
        notes.append(f"{n_img} image/AV instantiation(s) → stay with the IIIF projection")
    if any(i.type == "dataset" for r in corpus.records for i in r.instantiations):
        notes.append("datasets (stay with ARC/notebook)")
    if corpus.relations():
        notes.append(f"{len(corpus.relations())} cito relation(s)")
    if corpus.data.get("annotations"):
        notes.append("W3C text selectors (DTS addresses via its own ref system)")
    if corpus.provenance:
        notes.append("PROV-O provenance")
    return notes


# --------------------------------------------------------------------------- #
# Public API — the four DTS responses
# --------------------------------------------------------------------------- #

def entry(base_url="/api/dts"):
    """DTS entry endpoint: the URI templates for the other endpoints."""
    return {
        "@context": DTS_CONTEXT,
        "dtsVersion": DTS_VERSION,
        "@id": base_url + "/",
        "@type": "EntryPoint",
        "collection": f"{base_url}/collection/{{?id,page,nav}}",
        "navigation": f"{base_url}/navigation/{{?resource,ref,start,end,down,tree,page}}",
        "document": f"{base_url}/document/{{?resource,ref,start,end,tree,mediaType}}",
    }


def to_dts_collection(corpus, base_url="/api/dts"):
    """Root collection: members are sub-collections (one per fonds) and/or
    resource stubs. Returns (collection_dict, report)."""
    groups, order = _group_textable(corpus)
    members = []
    for key in order:
        grp = groups[key]
        if key == "__root__":
            members += [_resource_stub(r, base_url) for r in grp["records"]]
        else:
            members.append(_subcollection_stub(key, grp, base_url))

    coll = {
        "@context": DTS_CONTEXT,
        "@id": corpus.data.get("id", "corpus"),
        "@type": "Collection",
        "dtsVersion": DTS_VERSION,
        "collection": f"{base_url}/collection/{{?id,page,nav}}",
        "totalParents": 0,
        "totalChildren": len(members),
        "title": corpus.label or "Corpus",
        "member": members,
    }
    dc = _dc_title(corpus.data.get("label"))
    if dc:
        coll["dublinCore"] = dc

    n_subs = sum(1 for k in order if k != "__root__")
    n_res = sum(len(groups[k]["records"]) for k in order)
    omitted = [
        {"id": r.id, "label": r.label,
         "reason": "no text instantiation (image/dataset/description node)"}
        for r in corpus.records if not _has_text(r)
    ]
    report = {
        "resources": n_res,
        "collections": n_subs,
        "omitted": omitted,
        "not_carried": _not_carried(corpus),
    }
    return coll, report


def to_dts_subcollection(corpus, collection_id, base_url="/api/dts"):
    """Response to `collection?id=<sub>`: the resource members of a fonds."""
    groups, _ = _group_textable(corpus)
    grp = groups.get(collection_id)
    if grp is None:
        raise KeyError(collection_id)
    members = [_resource_stub(r, base_url) for r in grp["records"]]
    coll = {
        "@context": DTS_CONTEXT,
        "@id": collection_id,
        "@type": "Collection",
        "dtsVersion": DTS_VERSION,
        "collection": f"{base_url}/collection?id={collection_id}{{&page,nav}}",
        "totalParents": 1,
        "totalChildren": len(members),
        "title": _flat(grp["label"]) or collection_id,
        "member": members,
    }
    dc = _dc_title(grp["label"])
    if dc:
        coll["dublinCore"] = dc
    return coll


def to_dts_navigation(record, base_url="/api/dts", cite_by="paragraph"):
    """Navigation endpoint: the CitableUnits (paragraphs) of a text."""
    paras = _paragraphs(record)
    if paras is None:
        return None
    members = []
    for i, para in enumerate(paras, start=1):
        snippet = para.replace("\n", " ")[:60]
        members.append({
            "identifier": str(i),
            "@type": "CitableUnit",
            "level": 1,
            "parent": None,
            "citeType": cite_by,
            "dublinCore": {"title": [{"value": snippet}]},
        })
    return {
        "@context": DTS_CONTEXT,
        "dtsVersion": DTS_VERSION,
        "@type": "Navigation",
        "@id": f"{base_url}/navigation?resource={record.id}&down=1",
        "resource": _resource_stub(record, base_url, include_trees=True),
        "member": members,
    }


def _tei_wrap(text):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<TEI xmlns="http://www.tei-c.org/ns/1.0">\n'
        "  <text><body>\n"
        '    <dts:wrapper xmlns:dts="https://w3id.org/api/dts#">\n'
        f"      <ab>{escape(text)}</ab>\n"
        "    </dts:wrapper>\n"
        "  </body></text>\n"
        "</TEI>"
    )


def dts_document(record, ref=None, start=None, end=None, media_type="text/plain"):
    """Document endpoint: retrieve the text (whole, or a paragraph/range).

    ref=<n> returns a single paragraph; start/end an inclusive range; without
    parameters the whole text. media_type='application/tei+xml' wraps the
    fragment in a DTS `<dts:wrapper>` (TEI).
    """
    paras = _paragraphs(record)
    if paras is None:
        raise ValueError("Record has no text instantiation.")
    index = {str(i): p for i, p in enumerate(paras, start=1)}
    if ref is not None:
        if str(ref) not in index:
            raise KeyError(f"unknown ref: {ref}")
        text = index[str(ref)]
    elif start is not None and end is not None:
        text = "\n\n".join(paras[int(start) - 1:int(end)])
    else:
        text = "\n\n".join(paras)
    if media_type in ("application/tei+xml", "tei"):
        return _tei_wrap(text)
    return text


def format_report(report):
    lines = [
        f"DTS export: {report['resources']} text resource(s) in "
        f"{report['collections']} sub-collection(s)."
    ]
    if report["omitted"]:
        lines.append(f"Not exported ({len(report['omitted'])}):")
        for o in report["omitted"]:
            lines.append(f"  – {o['label']}  ({o['reason']})")
    if report["not_carried"]:
        lines.append("Not carried by DTS (stays with IIIF/ARC):")
        for d in report["not_carried"]:
            lines.append(f"  – {d}")
    return "\n".join(lines)


def _slug(uri):
    return uri.rstrip("/").split("/")[-1] or "res"


def _main(argv):
    if len(argv) < 3:
        print("usage: python -m arc.dts <corpus.json> <output-folder>", file=sys.stderr)
        return 2
    corpus = ArchiveCorpus.load(argv[1])
    outdir = Path(argv[2])
    (outdir / "navigation").mkdir(parents=True, exist_ok=True)
    (outdir / "document").mkdir(parents=True, exist_ok=True)

    def dump(obj, path):
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    dump(entry(), outdir / "entry.json")
    coll, report = to_dts_collection(corpus)
    dump(coll, outdir / "collection.json")

    groups, order = _group_textable(corpus)
    for key in order:
        if key == "__root__":
            continue
        dump(to_dts_subcollection(corpus, key), outdir / f"collection.{_slug(key)}.json")
        for rec in groups[key]["records"]:
            dump(to_dts_navigation(rec), outdir / "navigation" / f"{_slug(rec.id)}.json")
            frag = dts_document(rec, ref=1)
            (outdir / "document" / f"{_slug(rec.id)}.ref1.txt").write_text(
                frag + "\n", encoding="utf-8")

    print(f"written to: {outdir}", file=sys.stderr)
    print("\n" + format_report(report), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
