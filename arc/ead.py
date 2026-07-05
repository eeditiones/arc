"""
EAD → ARC converter.

Turns an existing EAD finding aid (EAD 2002 or EAD3) into an ARC corpus, so an
institution that already has a finding aid gets an ARC corpus for free — the
adoption barrier drops to almost zero. Undigitized components become
description-only nodes naturally (ARC carries them; a IIIF viewer could not).

Mapping:
- <archdesc> (fonds/collection)         → root Record (arc:level fonds) + Corpus label
- each <c>/<c01>…<c12> component        → Record, arc:level from @level
- component nesting                     → partOf ancestor chain (the archival bond)
- <did>/<unittitle>                     → label
- <did>/<unitid>                        → arc:sourceReference
- <did>/<unitdate @normal>              → arc:date
- <did>/<repository>                    → arc:holder
- <dao xlink:href>                      → Instantiation (IIIF image if the href
                                          looks like a manifest, else born-digital)
- the finding aid itself                → seeAlso on every Record (link out to EAD)

Namespaces of EAD 2002 (urn:isbn:1-931666-22-9) and EAD3
(http://ead3.archivists.org/schema/) are both handled by matching local names.

    from arc.ead import ead_to_arc
    corpus = ead_to_arc("finding-aid.xml", ead_url="https://.../finding-aid.xml")

CLI:  python -m arc.ead <finding-aid.xml> [output.json] [--ead-url=<url>]
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ARC_CONTEXT = [
    "https://iiif.io/api/presentation/3/context.json",
    "http://www.w3.org/ns/anno.jsonld",
    "https://arc.example/context/v0.1.json",
]
ARC_PROFILE = "https://arc.example/profile/v0.1"

# EAD @level → arc:level
LEVEL_MAP = {
    "collection": "fonds", "fonds": "fonds", "recordgrp": "recordset",
    "subgrp": "subfonds", "subfonds": "subfonds",
    "series": "series", "subseries": "subseries",
    "file": "file", "item": "item", "otherlevel": "item",
}

_C_RE = re.compile(r"^c(\d{2})?$")


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _slug(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(s)).strip("-").lower() or "x"


def _child(el, name):
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def _descendant(el, name):
    for e in el.iter():
        if _local(e.tag) == name:
            return e
    return None


def _text(el):
    if el is None:
        return None
    s = " ".join(" ".join(el.itertext()).split())
    return s or None


def _child_components(el):
    return [c for c in el if _C_RE.match(_local(c.tag))]


def _attr_local(el, name):
    for k, v in el.attrib.items():
        if _local(k) == name:
            return v
    return None


def _did_fields(comp):
    """Read the interesting <did> fields of a component."""
    did = _child(comp, "did")
    out = {}
    if did is None:
        return out
    for c in did:
        ln = _local(c.tag)
        if ln == "unittitle" and "title" not in out:
            out["title"] = _text(c)
        elif ln == "unitid" and "id" not in out:
            out["id"] = _text(c)
        elif ln == "unitdate" and "date" not in out:
            out["date"] = c.get("normal") or _text(c)
        elif ln == "repository" and "repository" not in out:
            out["repository"] = _text(c)
    return out


def _instantiation(href):
    """A <dao> href → an ARC Instantiation."""
    is_iiif = "manifest" in href or "iiif" in href
    if is_iiif:
        return {
            "type": "Instantiation", "arc:instantiationType": "image",
            "arc:original": {"id": href, "mediaType": "application/ld+json"},
            "arc:iiif": href,
        }
    return {
        "type": "Instantiation", "arc:instantiationType": "born-digital",
        "arc:original": {"id": href},
    }


def _daos(comp):
    """All <dao>/<daoloc> hrefs belonging to this component — including those
    wrapped in <daogrp>/<daoset> or sitting in <did> — but NOT those of child
    components."""
    hrefs = []

    def collect(el):
        for c in el:
            ln = _local(c.tag)
            if _C_RE.match(ln):          # a child component → belongs to it, skip
                continue
            if ln in ("dao", "daoloc"):
                h = _attr_local(c, "href")
                if h:
                    hrefs.append(h)
            else:
                collect(c)               # descend into did / daogrp / daoset …

    collect(comp)
    return hrefs


def _scopecontent(comp):
    """The <scopecontent> of a component as plain text (or None)."""
    sc = _child(comp, "scopecontent")
    return _text(sc) if sc is not None else None


def _label(text):
    return {"none": [text]}


def ead_to_arc(source, ead_url=None):
    """Parse an EAD file (path) and return an ARC corpus dict."""
    tree = ET.parse(str(source))
    root = tree.getroot()

    eadid_el = _descendant(root, "eadid")
    eadid = _text(eadid_el) if eadid_el is not None else None
    archdesc = _descendant(root, "archdesc")
    if archdesc is None:
        raise ValueError("no <archdesc> found — not an EAD finding aid?")

    ad = _did_fields(archdesc)
    fonds_level = LEVEL_MAP.get((archdesc.get("level") or "fonds").lower(), "fonds")
    fonds_id = ad.get("id") or eadid or "urn:arc:fonds"
    fonds_label = ad.get("title") or "Finding aid"
    holder = ad.get("repository")
    base = "https://arc.example/ead/" + _slug(eadid or fonds_id)

    items = []
    counter = {"n": 0}

    def make_record(fields, level, ancestors, comp):
        counter["n"] += 1
        rid = base + "/" + _slug(fields.get("id") or f"c{counter['n']}")
        node = {
            "id": rid, "type": "Record", "arc:level": level,
            "label": _label(fields.get("title") or rid),
            "partOf": [
                {"id": a["id"], "arc:level": a["level"], "label": _label(a["label"])}
                for a in ancestors
            ],
        }
        if fields.get("id"):
            node["arc:sourceReference"] = fields["id"]
        if fields.get("date"):
            node["arc:date"] = {"dcterms:date": fields["date"]}
        if holder:
            node["arc:holder"] = {"label": {"none": [holder]}}
        scope = _scopecontent(comp)
        if scope:
            node["summary"] = {"none": [scope]}
        if ead_url:
            node["seeAlso"] = [{"id": ead_url, "type": "Dataset",
                                "format": "application/xml", "profile": "ead"}]
        node["arc:instantiations"] = [_instantiation(h) for h in _daos(comp)]
        return node, rid

    # Root fonds record
    fonds_node, fonds_rid = make_record(ad, fonds_level, [], archdesc)
    fonds_node["partOf"] = []
    items.append(fonds_node)

    def walk(comp, ancestors):
        fields = _did_fields(comp)
        level = LEVEL_MAP.get((comp.get("level") or "item").lower(), "item")
        node, rid = make_record(fields, level, ancestors, comp)
        items.append(node)
        child_ancestors = ancestors + [
            {"id": rid, "level": level, "label": fields.get("title") or rid}
        ]
        for child in _child_components(comp):
            walk(child, child_ancestors)

    dsc = _child(archdesc, "dsc")
    fonds_ancestor = [{"id": fonds_rid, "level": fonds_level, "label": fonds_label}]
    if dsc is not None:
        for comp in _child_components(dsc):
            walk(comp, fonds_ancestor)

    corpus = {
        "@context": ARC_CONTEXT,
        "id": base + "#corpus",
        "type": "Corpus",
        "label": _label(fonds_label),
        "arc:conformsTo": ARC_PROFILE,
        "items": items,
    }
    if ead_url:
        corpus["provenance"] = {"prov:wasDerivedFrom": ead_url}
    return corpus


def summary(corpus):
    items = corpus["items"]
    from collections import Counter
    levels = Counter(r["arc:level"] for r in items)
    digitized = sum(1 for r in items if r.get("arc:instantiations"))
    desc_only = sum(1 for r in items if not r.get("arc:instantiations"))
    return (f"EAD → ARC: {len(items)} records "
            f"({', '.join(f'{n}×{lv}' for lv, n in levels.items())}); "
            f"{digitized} digitized, {desc_only} description-only.")


def _main(argv):
    opts = [a for a in argv[1:] if a.startswith("--")]
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: python -m arc.ead <finding-aid.xml> [output.json] [--ead-url=<url>]",
              file=sys.stderr)
        return 2
    ead_url = next((o.split("=", 1)[1] for o in opts if o.startswith("--ead-url=")), None)
    corpus = ead_to_arc(args[0], ead_url=ead_url)
    text = json.dumps(corpus, ensure_ascii=False, indent=2)
    if len(args) >= 2:
        Path(args[1]).write_text(text + "\n", encoding="utf-8")
        print(f"written: {args[1]}", file=sys.stderr)
    else:
        print(text)
    print("\n" + summary(corpus), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
