"""Generates notebooks/demo.ipynb programmatically (more reliable than hand-written JSON)."""
from pathlib import Path
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s))
code = lambda s: cells.append(nbf.v4.new_code_cell(s))

md("""# ARC in the Notebook — an Archival Corpus as Data

**Application example for ARC (Archival Research Corpus, draft 0.1).**

This notebook loads a letter corpus merged from *two archives* and processes it
directly — metadata, full texts, a dataset, relationships and annotations. The
core idea: an ARC corpus is at once a **viewer object** (IIIF) *and* a **dataset**
(here, in the notebook).

All content lives locally under `examples/korrespondenz-x/` — the notebook runs
without a network connection.""")

code("""import sys
from pathlib import Path

# Find the repo root (where the 'arc' package lives) — robust, no matter where started from
ROOT = Path.cwd()
while not (ROOT / "arc" / "__init__.py").exists() and ROOT != ROOT.parent:
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT))

import pandas as pd
from arc import ArchiveCorpus, resolve_text_quote

CORPUS = ROOT / "examples" / "korrespondenz-x" / "corpus.json"
corpus = ArchiveCorpus.load(CORPUS)
corpus""")

md("""## 1. Overview — one row per record

`to_dataframe()` turns the corpus into a table right away. You can see the
archival **level**, the holding archive, the **context path** (fonds › series)
and which **instantiations** exist for each record. Row 5 is a pure
*description node* (catalogued, not digitised) — first-class in ARC, entirely
without a digital surrogate.""")
code("""df = corpus.to_dataframe()
df""")

md("""## 2. The archival bond is preserved

Unlike a loose collection of files, the **chain of ancestry** travels with each
item. This keeps a letter citable *in the context* of its holdings — not as a
context-less "stock photo".""")
code("""rec = corpus.get("https://archiv-a.example/item/1897-03-04")
pfad = " › ".join(f'{c["level"]}: {c["label"]}' for c in rec.context)
print(pfad, "›", f"item: {rec.label}")
print("Reference code:", rec.source_reference)
print("Holding archive:", rec.holder)""")

md("""## 3. Full-text analysis across archive boundaries

The text instantiations deliver real full text (not a screenshot). This makes
classic text methods directly possible — here a **concordance** (KWIC) for a
keyword across all four letters, from *both* archives.""")
code("""import re

keyword = "Manuskript"
zeilen = []
for r in corpus.where(type="text"):
    t = r.text()
    for m in re.finditer(keyword, t):
        s, e = max(0, m.start() - 32), min(len(t), m.end() + 32)
        zeilen.append({"Date": r.date, "Letter": r.label,
                       "Context": "… " + t[s:e].replace("\\n", " ") + " …"})
pd.DataFrame(zeilen)""")

code("""# Simple word frequency over the whole text corpus
from collections import Counter

tokens = []
for r in corpus.where(type="text"):
    tokens += re.findall(r"\\w+", r.text().lower())
pd.DataFrame(Counter(tokens).most_common(8), columns=["Word", "Frequency"])""")

md("""## 4. A dataset — directly as a DataFrame

Not everything is text or image. A `dataset` instantiation (here a CSV of the
letter abstracts) comes via `rec.table()` straight away as a **pandas.DataFrame** —
including aggregation.""")
code("""ds = corpus.get("https://ex.org/corpus/korrespondenz-x/regesten")
regesten = ds.table()
regesten""")
code("""# Letters and extent per place of dispatch
regesten.groupby("ort").agg(briefe=("id", "count"),
                            seiten=("umfang_seiten", "sum"))""")

md("""## 5. Relationships between records (horizontal bond)

Besides the vertical provenance (`partOf`), ARC carries **typed** relationships
between records — here `cito:repliesTo` (from the CiTO ontology). This makes the
letter series reconstructable as a chain of replies, even though the pieces sit in
different archives.""")
code("""for r in sorted(corpus, key=lambda r: r.date or ""):
    for nb in r.related("cito:repliesTo"):
        print(f'{r.date}  "{r.label}"\\n      → replies to: {nb.date} "{nb.label}" [{nb.holder}]\\n')""")

md("""## 6. Annotations — one vocabulary for text *and* image

Excerpts are carried as **W3C Web Annotations** — the same basis that IIIF also
uses for image regions. A `TextQuoteSelector` pins a passage robustly (survives
small edition changes); we resolve it here against the real full text.""")
code("""for ann in corpus.annotations(target=rec):
    sel = ann["target"]["selector"][0]
    hit = resolve_text_quote(rec.text(), sel)
    print("Note:    ", ann["body"]["value"])
    print("Passage: ", repr(hit["exact"]), "@ character", hit["start"])
    print("Context: …", hit["context"].replace(chr(10), " "), "…")""")

md("""## 7. A sub-corpus via filter

`where(...)` returns a filtered sub-corpus (relationships are preserved) — such
as "all items with full text" as the basis for the next analysis.""")
code("""sub = corpus.where(level="item", type="text")
print(f"{len(sub)} records with full text:")
for r in sub:
    print(" •", r.date, r.label)""")

md("""---
### What this example demonstrates

- **One** format carries metadata, context, full texts, data, relationships and
  annotations — across institutions.
- The same file could be loaded into a viewer as an **IIIF collection**; here we
  analysed it as a **dataset**. Exactly the dual nature that ARC aims for.
- None of this required a server: a static corpus + a thin client.""")

nb.cells = cells
nb.metadata = {
    "kernelspec": {"display_name": "Python 3 (ARC venv)", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
}

out = Path(__file__).resolve().parent / "demo.ipynb"
nbf.write(nb, out)
print("written:", out)
