"""
OAI-PMH / Dublin Core → ARC converter (the cheap breadth path).

Every OAI-PMH endpoint must expose `oai_dc` (simple Dublin Core), so a DC
converter can ingest whole repositories in one shot — broad coverage, cheaply.
The trade-off is depth: DC is flat, so you get item-level Records with basic
metadata and little archival context (unlike EAD/METS). What little structure
OAI offers — the `setSpec` — is mapped to a shallow `partOf`.

Reads an OAI-PMH response (ListRecords / ListRecord / GetRecord) or a bare
`<oai_dc:dc>` document. Per DC record:
- dc:title              → label
- dc:description        → summary
- dc:date               → arc:date
- dc:creator/contributor→ arc:agents
- dc:identifier (non-URL)→ arc:sourceReference
- dc:identifier (media URL / IIIF manifest) → Instantiation
- dc:identifier (other URL) / dc:relation   → homepage
- OAI <setSpec>         → partOf (a shallow "record set")
Records with no media URL become description-only nodes (naturally).

    from arc.dc import oai_dc_to_arc
    corpus = oai_dc_to_arc("listrecords.xml")

CLI:  python -m arc.dc <oai_response.xml> [output.json] [--base=<url>] [--label=<text>]
"""
from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from .ead import (  # shared XML helpers
    ARC_CONTEXT, ARC_PROFILE, _child, _descendant, _local, _slug, _text,
)

_MEDIA_EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif", ".pdf",
              ".mp3", ".wav", ".flac", ".mp4", ".mov", ".avi", ".csv", ".tsv", ".txt")
_DC_FIELDS = ("title", "creator", "contributor", "date", "description",
              "identifier", "relation", "subject")


def _is_url(s):
    return s.startswith("http://") or s.startswith("https://")


def _is_media_url(u):
    ul = u.lower()
    return "manifest" in ul or "iiif" in ul or ul.endswith(_MEDIA_EXT)


def _inst_from_url(u):
    ul = u.lower()
    if "manifest" in ul or "iiif" in ul:
        typ, is_iiif = "image", True
    elif ul.endswith((".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif")):
        typ, is_iiif = "image", False
    elif ul.endswith(".pdf"):
        typ, is_iiif = "pdf", False
    elif ul.endswith((".mp3", ".wav", ".flac")):
        typ, is_iiif = "audio", False
    elif ul.endswith((".mp4", ".mov", ".avi")):
        typ, is_iiif = "moving-image", False
    elif ul.endswith((".csv", ".tsv")):
        typ, is_iiif = "dataset", False
    elif ul.endswith((".txt", ".xml")):
        typ, is_iiif = "text", False
    else:
        typ, is_iiif = "born-digital", False
    inst = {"type": "Instantiation", "arc:instantiationType": typ, "arc:original": {"id": u}}
    if is_iiif:
        inst["arc:iiif"] = u
    return inst


def _parse_dc(el):
    out = {k: [] for k in _DC_FIELDS}
    if el is None:
        return out
    for c in el:
        ln, txt = _local(c.tag), _text(c)
        if ln in out and txt:
            out[ln].append(txt)
    return out


def oai_dc_to_arc(source, base_id=None, label=None):
    """Parse an OAI-PMH / oai_dc file (path) and return an ARC corpus dict."""
    root = ET.parse(str(source)).getroot()

    req = _descendant(root, "request")
    base = base_id or (_text(req) if req is not None else None) or "https://arc.example/oai"

    records = [e for e in root.iter() if _local(e.tag) == "record"]
    if not records:  # maybe a bare oai_dc:dc document
        dc_el = _descendant(root, "dc")
        records = [root] if dc_el is not None else []

    items = []
    counter = {"n": 0}
    for rec in records:
        header = _child(rec, "header")
        if header is not None and (header.get("status") == "deleted"):
            continue
        ident = None
        setspecs = []
        if header is not None:
            id_el = _descendant(header, "identifier")
            ident = _text(id_el) if id_el is not None else None
            setspecs = [_text(s) for s in header.iter()
                        if _local(s.tag) == "setSpec" and _text(s)]

        f = _parse_dc(_descendant(rec, "dc"))
        counter["n"] += 1
        url_ids = [u for u in f["identifier"] if _is_url(u)]
        nonurl_ids = [u for u in f["identifier"] if not _is_url(u)]
        rid = ident or (url_ids[0] if url_ids else base + f"/rec/{counter['n']}")

        node = {
            "id": rid, "type": "Record", "arc:level": "item",
            "label": {"none": ["; ".join(f["title"]) or rid]},
            "partOf": [
                {"id": base + "/set/" + _slug(s), "arc:level": "recordset",
                 "label": {"none": [s]}}
                for s in setspecs
            ],
        }
        if f["description"]:
            node["summary"] = {"none": [" ".join(f["description"])]}
        if f["date"]:
            node["arc:date"] = {"dcterms:date": f["date"][0]}
        agents = f["creator"] + f["contributor"]
        if agents:
            node["arc:agents"] = [{"label": {"none": [a]}} for a in agents]
        if nonurl_ids:
            node["arc:sourceReference"] = nonurl_ids[0]

        homepages = [u for u in url_ids if not _is_media_url(u)]
        homepages += [u for u in f["relation"] if _is_url(u)]
        if homepages:
            node["homepage"] = [{"id": h, "type": "Text"} for h in homepages]

        node["arc:instantiations"] = [_inst_from_url(u) for u in url_ids if _is_media_url(u)]
        items.append(node)

    corpus = {
        "@context": ARC_CONTEXT,
        "id": base.rstrip("/") + "#corpus",
        "type": "Corpus",
        "label": {"none": [label or "OAI-PMH harvest (Dublin Core)"]},
        "arc:conformsTo": ARC_PROFILE,
        "provenance": {"prov:hadPrimarySource": [base]},
        "items": items,
    }
    return corpus


def summary(corpus):
    items = corpus["items"]
    dig = sum(1 for r in items if r.get("arc:instantiations"))
    sets = {p["id"] for r in items for p in r.get("partOf", [])}
    return (f"OAI-DC → ARC: {len(items)} records, {dig} with a digital object, "
            f"{len(sets)} OAI set(s) as partOf.")


def _main(argv):
    opts = [a for a in argv[1:] if a.startswith("--")]
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print("usage: python -m arc.dc <oai_response.xml> [output.json] [--base=<url>] [--label=<text>]",
              file=sys.stderr)
        return 2
    base = next((o.split("=", 1)[1] for o in opts if o.startswith("--base=")), None)
    label = next((o.split("=", 1)[1] for o in opts if o.startswith("--label=")), None)
    corpus = oai_dc_to_arc(args[0], base_id=base, label=label)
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
