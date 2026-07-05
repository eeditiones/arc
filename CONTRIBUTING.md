# Reviewing this pilot

ARC is a **feasibility study / pilot** — an exploratory proof of concept, not a
finished standard. We are circulating it for expert review. Thank you for looking.

## What we'd most like feedback on

1. **Data model** — Corpus / Record / Instantiation / Annotation / Relation /
   Provenance. Does the two-axis idea (archival *level* ⟂ carrier *type*) and the
   Record ↔ Instantiation separation hold up? See [`docs/03-technical-design.md`](docs/03-technical-design.md).
2. **Controlled vocabularies** — `arc:level` and `arc:instantiationType`, and the
   CiTO subset used for typed relations between records.
3. **Crosswalk fidelity** — the projections to IIIF, DTS 1.0, CIDOC-CRM (via the
   Linked Art profile) and RiC-O 1.1. Are the mappings faithful and idiomatic?
4. **RiC-O 1.1 terms** — the RecordSetType individuals and the date property are
   being checked against the published ontology; corrections welcome.
5. **Importers** — coverage and edge cases of the EAD, METS (+ MODS / DC) and
   OAI-PMH / Dublin Core converters.
6. **The overall stance** — "link out, don't overload," and the `seeAlso` → ARC
   convention that lets a viewer plugin discover the archival layer.

## Trying it

Setup and commands are in the [README](README.md). In short:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
for t in smoke iiif_test dts_test crosswalk_test ead_test mets_test dc_test; do
  .venv/bin/python tests/$t.py; done      # all suites
viewer/serve.sh                            # browser demos at http://127.0.0.1:8000
```

## Notes on placeholders

- `arc.example` URLs and the `@context` at `https://arc.example/context/v0.1.json`
  are **placeholders**; a real deployment would host the context under a stable
  domain (e.g. an e-editiones URL).
- The demo corpus is authentic German sample material (a reconstructed 1897
  correspondence). The prose of the docs and code comments is English.
- The collector bookmarklet targets `http://127.0.0.1:8000` for the local demo; a
  production version would be a browser extension.

## Roadmap (post-pilot)

Known next steps, deliberately out of scope for this pilot:

1. **Publish the JSON-LD `@context` at a stable, resolvable URL** under an
   e-editiones domain (it is a placeholder today, so documents do not yet
   dereference/expand with a strict JSON-LD processor).
2. A real **browser extension** for cross-archive corpus assembly (the collector
   bookmarklet is bound to a single origin).
3. **Federation** via IIIF Change Discovery, so aggregators can find and harvest
   corpora.
4. **Naming & governance** — the working title "ARC" and a possible link to the
   (dormant) IIIF Archives community group.

## How to give feedback

Open a GitHub issue per topic, or leave inline comments on a pull request. There is
no CLA; contributions are accepted under the repository's licenses (Apache-2.0 for
code, CC BY 4.0 for documentation).
