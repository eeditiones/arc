"""Smoke test: validate schema + run the client end-to-end."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arc import ArchiveCorpus, resolve_text_quote  # noqa: E402

CORPUS = ROOT / "examples" / "korrespondenz-x" / "corpus.json"
SCHEMA = ROOT / "schema" / "arc.schema.json"


def check(label, cond):
    print(("  OK  " if cond else " FAIL ") + label)
    if not cond:
        raise SystemExit(1)


def main():
    # 1) Schema validation
    import jsonschema
    corpus_doc = json.loads(CORPUS.read_text("utf-8"))
    schema = json.loads(SCHEMA.read_text("utf-8"))
    jsonschema.validate(corpus_doc, schema)
    print("Schema: valid against arc.schema.json")

    # 2) Loading
    corpus = ArchiveCorpus.load(CORPUS)
    print(repr(corpus))
    check("6 records loaded", len(corpus) == 6)
    check("Corpus label present", bool(corpus.label))
    check("Provenance present", corpus.provenance is not None)

    # 3) Overview table
    df = corpus.to_dataframe()
    check("to_dataframe -> 6 rows", len(df) == 6)

    # 4) Full text + bond
    rec = corpus.get("https://archiv-a.example/item/1897-03-04")
    check("Record found", rec is not None)
    check("Ancestor chain (bond) present", len(rec.context) == 2)
    txt = rec.text()
    check("Full text loaded", txt is not None and "Manuskript" in txt)

    # 5) Description-only record
    desc = corpus.get("https://archiv-a.example/item/1897-05-10")
    check("Description node without instantiation", len(desc.instantiations) == 0)
    check("text() is None for description node", desc.text() is None)

    # 6) Dataset -> DataFrame
    ds = corpus.get("https://ex.org/corpus/korrespondenz-x/regesten")
    table = ds.table()
    check("dataset -> DataFrame with 5 rows", table is not None and len(table) == 5)

    # 7) Relations
    replies = rec.related("cito:repliesTo")
    check("repliesTo neighbor found", len(replies) == 1)
    check("Replies to 1897-02-20",
          replies[0].id == "https://archiv-b.example/item/1897-02-20")
    check("3 relations in the corpus", len(corpus.relations()) == 3)

    # 8) Annotation + selector resolution
    anns = corpus.annotations(target=rec)
    check("Annotation for record found", len(anns) == 1)
    sel = anns[0]["target"]["selector"][0]
    hit = resolve_text_quote(txt, sel)
    check("TextQuoteSelector resolved in full text", hit is not None)
    print("     Location:", repr(hit["exact"]), "@", hit["start"])

    # 9) Filter
    items_with_text = corpus.where(level="item", type="text")
    check("where(item, text) -> 4 records", len(items_with_text) == 4)

    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
