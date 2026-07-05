"""
METS → ARC converter (handles MODS and Dublin Core dmdSec).

METS is a structural/packaging standard: descriptive metadata (dmdSec, usually
MODS or DC), a file inventory (fileSec), and a structural map (structMap). This
converter turns a METS package into an ARC corpus and, on the way, reads both
MODS and DC — so those two formats come along for free.

Heuristic:
- Each <div> that carries a DMDID (plus the top div) becomes a Record.
- Purely structural <div>s (only <fptr>, no DMDID — e.g. pages) are NOT their own
  Records; their files roll up as instantiations of the nearest described ancestor.
- <div> nesting                → partOf chains
- dmdSec (MODS or DC)          → label / date / sourceReference / agents
- <fptr> → <file> in fileSec   → Instantiation (IIIF image if the href/MIMETYPE
                                  looks like a manifest, else by MIME type)
- the METS document            → seeAlso on every Record (link out)

    from arc.mets import mets_to_arc
    corpus = mets_to_arc("object.mets.xml", mets_url="https://.../object.mets.xml")

CLI:  python -m arc.mets <mets.xml> [output.json] [--mets-url=<url>]
"""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from .ead import (  # shared, namespace-agnostic XML helpers
    ARC_CONTEXT, ARC_PROFILE, _attr_local, _child, _descendant, _local, _slug, _text,
)

# METS <div> TYPE → arc:level (best effort; METS TYPEs are free-form)
LEVEL_MAP = {
    "collection": "fonds", "fonds": "fonds", "series": "series",
    "subseries": "subseries", "file": "file", "folder": "file", "item": "item",
}
_SKIP_USE = {"THUMBS", "THUMBNAIL", "THUMBNAILS"}


def _parse_mods(el):
    out = {"creators": []}
    t = _descendant(el, "title")
    out["title"] = _text(t) if t is not None else None
    for dn in ("dateIssued", "dateCreated", "dateOther"):
        d = _descendant(el, dn)
        if d is not None:
            out["date"] = _text(d)
            break
    idn = _descendant(el, "identifier")
    out["identifier"] = _text(idn) if idn is not None else None
    for n in el.iter():
        if _local(n.tag) == "namePart" and _text(n):
            out["creators"].append(_text(n))
    return out


def _parse_dc(el):
    out = {"creators": []}
    for c in el.iter():
        ln, txt = _local(c.tag), _text(c)
        if ln == "title" and "title" not in out:
            out["title"] = txt
        elif ln == "date" and "date" not in out:
            out["date"] = txt
        elif ln == "identifier" and "identifier" not in out:
            out["identifier"] = txt
        elif ln == "creator" and txt:
            out["creators"].append(txt)
    return out


def _dmd_index(root):
    """DMDID → descriptive fields (parsed from MODS or DC)."""
    idx = {}
    for dmd in root.iter():
        if _local(dmd.tag) != "dmdSec":
            continue
        wrap = _descendant(dmd, "mdWrap")
        xmldata = _descendant(dmd, "xmlData")
        if xmldata is None:
            continue
        mdtype = ((wrap.get("MDTYPE") if wrap is not None else "") or "").upper()
        idx[dmd.get("ID")] = _parse_mods(xmldata) if mdtype == "MODS" else _parse_dc(xmldata)
    return idx


def _file_index(root):
    """FILEID → {href, mime, use} (USE inherited from the fileGrp if absent)."""
    idx = {}
    for grp in root.iter():
        if _local(grp.tag) != "fileGrp":
            continue
        guse = grp.get("USE")
        for f in grp:
            if _local(f.tag) != "file":
                continue
            floc = _descendant(f, "FLocat")
            idx[f.get("ID")] = {
                "href": _attr_local(floc, "href") if floc is not None else None,
                "mime": f.get("MIMETYPE"),
                "use": f.get("USE") or guse,
            }
    return idx


def _inst_type(mime, href):
    mime = (mime or "").lower()
    href = (href or "").lower()
    if "manifest" in href or mime in ("application/ld+json", "application/json"):
        return "image", True
    if mime.startswith("image/"):
        return "image", False
    if mime.startswith("audio/"):
        return "audio", False
    if mime.startswith("video/"):
        return "moving-image", False
    if mime == "application/pdf":
        return "pdf", False
    if mime.startswith("text/"):
        return "text", False
    return "born-digital", False


def _instantiation(finfo):
    href = finfo["href"]
    typ, is_iiif = _inst_type(finfo.get("mime"), href)
    original = {"id": href}
    if finfo.get("mime"):
        original["mediaType"] = finfo["mime"]
    inst = {"type": "Instantiation", "arc:instantiationType": typ, "arc:original": original}
    if is_iiif:
        inst["arc:iiif"] = href
    return inst


def _pick_structmap(root):
    maps = [m for m in root.iter() if _local(m.tag) == "structMap"]
    for m in maps:
        if (m.get("TYPE") or "").upper() == "LOGICAL":
            return m
    return maps[0] if maps else None


def _child_divs(el):
    return [c for c in el if _local(c.tag) == "div"]


def _fptr_fileids(el):
    return [c.get("FILEID") for c in el if _local(c.tag) == "fptr" and c.get("FILEID")]


def mets_to_arc(source, mets_url=None):
    """Parse a METS file (path) and return an ARC corpus dict."""
    root = ET.parse(str(source)).getroot()
    dmd = _dmd_index(root)
    files = _file_index(root)
    smap = _pick_structmap(root)
    if smap is None:
        raise ValueError("no <structMap> found — not a METS package?")
    top = _child(smap, "div")
    if top is None:
        raise ValueError("<structMap> has no <div>")

    base = "https://arc.example/mets/" + _slug(top.get("DMDID") or top.get("LABEL") or "object")
    items = []
    counter = {"n": 0}

    def make_record(div, ancestors):
        counter["n"] += 1
        meta = dmd.get(div.get("DMDID"), {}) if div.get("DMDID") else {}
        rid = base + "/" + _slug(
            div.get("DMDID") or meta.get("identifier") or div.get("LABEL") or f"d{counter['n']}")
        label = meta.get("title") or div.get("LABEL") or rid
        node = {
            "id": rid, "type": "Record",
            "arc:level": LEVEL_MAP.get((div.get("TYPE") or "item").lower(), "item"),
            "label": {"none": [label]},
            "partOf": [
                {"id": a["id"], "arc:level": a["level"], "label": {"none": [a["label"]]}}
                for a in ancestors
            ],
        }
        if meta.get("identifier"):
            node["arc:sourceReference"] = meta["identifier"]
        if meta.get("date"):
            node["arc:date"] = {"dcterms:date": meta["date"]}
        if meta.get("creators"):
            node["arc:agents"] = [{"label": {"none": [c]}} for c in meta["creators"]]
        if mets_url:
            node["seeAlso"] = [{"id": mets_url, "type": "Dataset",
                                "format": "application/xml", "profile": "mets"}]
        node["arc:instantiations"] = []
        return node, rid, label

    def attach_files(div, owner):
        for fid in _fptr_fileids(div):
            finfo = files.get(fid)
            if finfo and finfo.get("href") and (finfo.get("use") or "").upper() not in _SKIP_USE:
                owner["arc:instantiations"].append(_instantiation(finfo))

    def walk(div, owner, ancestors):
        attach_files(div, owner)
        for child in _child_divs(div):
            if child.get("DMDID") is not None:
                node, rid, label = make_record(child, ancestors)
                items.append(node)
                walk(child, node, ancestors + [{"id": rid, "level": node["arc:level"], "label": label}])
            else:
                walk(child, owner, ancestors)  # undescribed div → files roll up to owner

    top_node, top_rid, top_label = make_record(top, [])
    items.append(top_node)
    walk(top, top_node, [{"id": top_rid, "level": top_node["arc:level"], "label": top_label}])

    corpus = {
        "@context": ARC_CONTEXT,
        "id": base + "#corpus",
        "type": "Corpus",
        "label": top_node["label"],
        "arc:conformsTo": ARC_PROFILE,
        "items": items,
    }
    if mets_url:
        corpus["provenance"] = {"prov:wasDerivedFrom": mets_url}
    return corpus


def summary(corpus):
    items = corpus["items"]
    lv = Counter(r["arc:level"] for r in items)
    dig = sum(1 for r in items if r.get("arc:instantiations"))
    return (f"METS → ARC: {len(items)} records "
            f"({', '.join(f'{n}×{l}' for l, n in lv.items())}); {dig} with digital files.")


def _main(argv):
    opts = [a for a in argv[1:] if a.startswith("--")]
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: python -m arc.mets <mets.xml> [output.json] [--mets-url=<url>]",
              file=sys.stderr)
        return 2
    mets_url = next((o.split("=", 1)[1] for o in opts if o.startswith("--mets-url=")), None)
    corpus = mets_to_arc(args[0], mets_url=mets_url)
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
