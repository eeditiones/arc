"""
ARC — Archival Research Corpus · Reference Client (Prototype 0.1)

A thin wrapper that loads an ARC corpus (JSON-LD) and makes it accessible
for further processing in the notebook:

    from arc import ArchiveCorpus
    corpus = ArchiveCorpus.load("examples/korrespondenz-x/corpus.json")
    for rec in corpus:
        rec.text()        # full text from a text instantiation
        rec.table()       # pandas.DataFrame from a dataset instantiation
    corpus.to_dataframe() # an overview, one row per record

No JSON-LD expansion, no network requirement: content handles may be relative
paths (resolved relative to the corpus file) or http(s) URLs.
pandas is only imported for table()/to_dataframe().
"""
from __future__ import annotations

import io
import json
import urllib.request
from pathlib import Path

__all__ = ["ArchiveCorpus", "Record", "Instantiation", "resolve_text_quote"]

_LANG_PREFERENCE = ("de", "en", "none")


def _lang(value, prefer=_LANG_PREFERENCE):
    """Get a displayable string from an IIIF-style language map."""
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, list):
        return value[0] if value else None
    if isinstance(value, dict):
        for key in prefer:
            if key in value:
                v = value[key]
                return v[0] if isinstance(v, list) else v
        for v in value.values():
            return v[0] if isinstance(v, list) else v
    return None


def _g(d, key, default=None):
    """Get a value, tolerant of the 'arc:' prefix (compact form)."""
    if not isinstance(d, dict):
        return default
    if key in d:
        return d[key]
    if "arc:" + key in d:
        return d["arc:" + key]
    return default


def resolve_text_quote(text, selector):
    """Resolve a W3C TextQuoteSelector against the actual text.

    Returns {start, end, exact, context} or None if not found.
    """
    exact = selector.get("exact")
    if not exact:
        return None
    idx = text.find(exact)
    if idx < 0:
        return None
    end = idx + len(exact)
    return {
        "start": idx,
        "end": end,
        "exact": exact,
        "context": text[max(0, idx - 40): end + 40],
    }


class Instantiation:
    def __init__(self, data, corpus):
        self._data = data
        self._corpus = corpus
        self.type = _g(data, "instantiationType")
        self.original = _g(data, "original") or {}
        self.content = _g(data, "content")
        self.iiif = _g(data, "iiif")
        self.carrier = _g(data, "carrier")

    @property
    def media_type(self):
        src = self.content or self.original
        return src.get("mediaType") if isinstance(src, dict) else None

    def _source_ref(self):
        # For loading we prefer the direct content handle, otherwise the original.
        src = self.content or self.original
        return src.get("id") if isinstance(src, dict) else None

    def load_bytes(self):
        ref = self._source_ref()
        if ref is None:
            raise ValueError("Instantiation has no loadable handle.")
        return self._corpus._read(ref)

    def load_text(self, encoding="utf-8"):
        return self.load_bytes().decode(encoding)

    def __repr__(self):
        return f"<Instantiation {self.type} {self.media_type}>"


class Record:
    def __init__(self, data, corpus):
        self._data = data
        self._corpus = corpus
        self.id = data.get("id")
        self.level = _g(data, "level")
        self.instantiations = [
            Instantiation(i, corpus) for i in _g(data, "instantiations", [])
        ]

    @property
    def label(self):
        return _lang(self._data.get("label"))

    @property
    def date(self):
        d = _g(self._data, "date")
        if isinstance(d, dict):
            return d.get("dcterms:date") or d.get("date")
        return d

    @property
    def context(self):
        """The ancestor chain (fonds → …) as a list of simple dicts — the bond."""
        out = []
        for p in self._data.get("partOf", []):
            out.append({
                "id": p.get("id"),
                "level": _g(p, "level"),
                "label": _lang(p.get("label")),
            })
        return out

    @property
    def holder(self):
        h = _g(self._data, "holder")
        return _lang(h.get("label")) if isinstance(h, dict) else h

    @property
    def source_reference(self):
        return _g(self._data, "sourceReference")

    @property
    def summary(self):
        """Short description (e.g. from EAD scopecontent), or None."""
        return _lang(self._data.get("summary"))

    @property
    def agents(self):
        return _g(self._data, "agents", [])

    def instantiation(self, type=None):
        for inst in self.instantiations:
            if type is None or inst.type == type:
                return inst
        return None

    def has(self, type):
        return self.instantiation(type) is not None

    def text(self):
        """Full text from the first text-like instantiation (or None)."""
        inst = self.instantiation("text")
        if inst is None:
            for i in self.instantiations:
                mt = i.media_type or ""
                if mt.startswith("text/") or mt == "application/tei+xml":
                    inst = i
                    break
        return inst.load_text() if inst else None

    def table(self):
        """dataset instantiation as a pandas.DataFrame (or None)."""
        inst = self.instantiation("dataset")
        if inst is None:
            return None
        import pandas as pd
        raw = inst.load_bytes()
        mt = inst.media_type or ""
        if "parquet" in mt:
            return pd.read_parquet(io.BytesIO(raw))
        return pd.read_csv(io.BytesIO(raw))

    def related(self, relation_type=None):
        """Records that originate from here via a (typed) relation."""
        out = []
        for r in self._corpus._relations:
            if _g(r, "from") == self.id and (
                relation_type is None or _g(r, "relationType") == relation_type
            ):
                target = self._corpus.get(_g(r, "to"))
                if target is not None:
                    out.append(target)
        return out

    def __repr__(self):
        return f"<Record {self.level} {self.label!r}>"


class ArchiveCorpus:
    def __init__(self, data, base):
        self.data = data
        self.base = base
        self.records = [Record(x, self) for x in data.get("items", [])]
        self._relations = data.get("relations", [])
        self._by_id = {r.id: r for r in self.records}

    @classmethod
    def load(cls, src):
        s = str(src)
        if s.startswith(("http://", "https://")):
            with urllib.request.urlopen(s) as resp:
                data = json.loads(resp.read())
            return cls(data, base=None)
        path = Path(src)
        data = json.loads(path.read_text("utf-8"))
        return cls(data, base=path.parent)

    def _read(self, ref):
        if ref.startswith(("http://", "https://")):
            with urllib.request.urlopen(ref) as resp:
                return resp.read()
        if ref.startswith("file://"):
            ref = ref[len("file://"):]
        p = Path(ref)
        if not p.is_absolute() and self.base is not None:
            p = self.base / ref
        return p.read_bytes()

    @property
    def label(self):
        return _lang(self.data.get("label"))

    @property
    def creator(self):
        c = self.data.get("creator")
        return _lang(c.get("label")) if isinstance(c, dict) else c

    @property
    def provenance(self):
        return self.data.get("provenance")

    def __iter__(self):
        return iter(self.records)

    def __len__(self):
        return len(self.records)

    def get(self, id):
        return self._by_id.get(id)

    def where(self, level=None, type=None):
        """A filtered sub-corpus (keeps relations/annotations)."""
        selected = [
            r for r in self.records
            if (level is None or r.level == level) and (type is None or r.has(type))
        ]
        sub = ArchiveCorpus.__new__(ArchiveCorpus)
        sub.data = self.data
        sub.base = self.base
        sub.records = selected
        sub._relations = self._relations
        sub._by_id = {r.id: r for r in selected}
        return sub

    def relations(self, type=None):
        return [
            r for r in self._relations
            if type is None or _g(r, "relationType") == type
        ]

    def annotations(self, target=None):
        anns = self.data.get("annotations", [])
        if target is None:
            return anns
        if isinstance(target, Record):
            sources = set()
            for i in target.instantiations:
                if isinstance(i.original, dict):
                    sources.add(i.original.get("id"))
                if isinstance(i.content, dict):
                    sources.add(i.content.get("id"))
        else:
            sources = {target}
        out = []
        for a in anns:
            t = a.get("target", {})
            src = t.get("source") if isinstance(t, dict) else t
            if src in sources:
                out.append(a)
        return out

    def to_dataframe(self):
        """An overview, one row per record."""
        import pandas as pd
        rows = []
        for r in self.records:
            rows.append({
                "id": r.id,
                "level": r.level,
                "label": r.label,
                "date": r.date,
                "holder": r.holder,
                "context": " > ".join(c["label"] for c in r.context if c["label"]),
                "n_instantiations": len(r.instantiations),
                "types": ",".join(i.type for i in r.instantiations),
            })
        return pd.DataFrame(rows)

    def __repr__(self):
        return f"<ArchiveCorpus {self.label!r} · {len(self)} Records>"
