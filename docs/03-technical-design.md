# IIIF for Archives — Technical Design

**Working title:** **ARC — Archival Research Corpus** *(provisional)*
**Phase 3 of 3:** *Landscape analysis* → *Concept* → technical design
**Version:** Draft 0.1 · **Status:** 2026-07-03 · builds on [`02-concept.md`](./02-concept.md)

> Non-normative working draft. Goal: make the data model concrete enough that one can write an example corpus and build a client against it. Value lists and mappings are proposals, not final decisions.

---

> ⚠️ **Feasibility study / pilot.** ARC is an exploratory proof of concept, not a ratified standard. The model, vocabularies, and reference code here are provisional and subject to change.

## 1. Design principles (from Phase 1–2, condensed)

1. **Link rather than overload** — archival semantics by reference, not duplicated.
2. **Level ⟂ medium** — two orthogonal axes.
3. **Record ↔ Instantiation** — a record has 0..n embodiments.
4. **Thin JSON-LD profile** over IIIF + a small RiC/CiTO subset.
5. **Change Discovery / Activity Streams** as federation.
6. **Machine actionability** — viewer object *and* dataset.

**Reused standards (none of this newly invented):**

| Purpose | Standard | Role in ARC |
|---|---|---|
| Presentation/display | IIIF Presentation 3.0 | image/AV via Manifest/Canvas; Collection `member` pattern |
| Collection/text federation | DTS 1.0 | optional export profile; Collection pattern; citation trees |
| Segments & notes | W3C Web Annotation | native text/image selectors |
| Relations between records | CiTO (SPAR), subset | typed horizontal relations |
| Provenance of the assembly | W3C PROV-O (4 core facts) | who/when/from what/derived |
| Descriptive metadata | Dublin Core Terms | title, date, language … |
| Identity (actors/places) | Wikidata Q-IDs | authority-data anchor |
| Discovery layer | schema.org `ArchiveComponent` | optional SEO/search exposure |
| Federation import | EAD/RiC-O, DTABf, DTS | reference targets, never a mandatory format |

---

## 2. Conformance levels

Analogous to IIIF/DTS, so that static files can participate too:

- **Level 0 — Minimal / static.** A single static JSON-LD file: `Corpus` with `items[]`, each `Record` with `label`, `arc:level`, `partOf` and ≥ 1 `Instantiation` with **at least** one original reference. No annotations/relations/provenance required. Hostable on any web server.
- **Level 1 — Full.** Additionally: typed `arc:content` handles (data layer), `annotations[]` with selectors, `relations[]`, a `provenance` block.
- **Level 2 — Interop.** Additionally: projectable as a valid **IIIF Collection** and/or exportable as **DTS** endpoints; publication into a Change Discovery stream.

---

## 3. JSON-LD foundation

```jsonc
"@context": [
  "https://iiif.io/api/presentation/3/context.json",
  "http://www.w3.org/ns/anno.jsonld",
  "https://arc.example/context/v0.1.json"   // ARC namespace + prov, cito, dcterms prefixes
]
```

The ARC `@context` binds in the prefixes `arc:` (own vocabulary), `prov:`, `cito:`, `dcterms:`, `wd:` (Wikidata) and aliases the few ARC core terms. **Language values** are carried as *language maps* as in IIIF (`{"de": ["…"], "none": ["…"]}`).

---

## 4. Core objects (schema sketches, JSON Schema 2020-12 style)

### 4.1 Corpus

```jsonc
{
  "id": "https://…/corpus/korrespondenz-x",     // required, URI
  "type": "Corpus",                               // required
  "label": { "de": ["Korrespondenz X (rekonstruiert)"] },
  "arc:conformsTo": "https://arc.example/profile/v0.1",
  "summary": { "de": ["Aus fünf Archiven zusammengeführte Briefreihe."] },
  "creator": { "id": "https://orcid.org/0000-0002-…", "type": "Agent",
               "label": { "none": ["A. Kränzle"] } },
  "rights": "https://creativecommons.org/licenses/by/4.0/",
  "provenance": { /* §4.6 */ },
  "items":       [ /* Record[] — §4.2 */ ],
  "relations":   [ /* Relation[] — §4.5 */ ],
  "annotations": [ /* Annotation[] — §4.4 */ ]
}
```

`items` is the **ordered, mixed** member list. Members are usually `Record`s; but a member may also be a *segment* (a `Record` with an `arc:partSelector` property, see §4.4) — precisely what IIIF Collections forbid and what ARC fills.

### 4.2 Record

```jsonc
{
  "id": "https://archiv-a.example/item/1897-03-04-brief",   // required
  "type": "Record",                                          // required
  "arc:level": "item",                                       // required, controlled §5.1
  "label": { "de": ["Brief an Y, 4. März 1897"] },
  "arc:date": { "dcterms:date": "1897-03-04" },
  "partOf": [                                                // the parent chain = archival bond
    { "id": "https://archiv-a.example/fonds/nachlass-x", "type": "Record",
      "arc:level": "fonds", "label": { "de": ["Nachlass X"] } },
    { "id": "https://archiv-a.example/fonds/nachlass-x/serie/korrespondenz",
      "type": "Record", "arc:level": "series", "label": { "de": ["Korrespondenz"] } }
  ],
  "arc:sourceReference": "CH-001234, Nachlass X, Korr. 5",   // human-readable reference code
  "seeAlso": [                                               // → institutional in-depth description
    { "id": "https://archiv-a.example/ead/nachlass-x.xml#c0123",
      "type": "Dataset", "format": "application/xml", "profile": "urn:isbn:ead3" } ],
  "homepage": [ { "id": "https://archiv-a.example/katalog/1897-03-04",
                  "type": "Text", "label": { "de": ["Katalogeintrag"] } } ],
  "arc:holder":   { "id": "https://ror.org/…", "label": { "none": ["Archiv A"] } },
  "arc:agents":   [ { "id": "https://www.wikidata.org/entity/Q123", "arc:role": "author" } ],
  "arc:instantiations": [ /* Instantiation[] — §4.3 */ ]
}
```

- `partOf` is an **ordered array from the fonds downward** — the complete ancestry chain travels with the item (solves the "stock photo library" problem). On DTS export it becomes the `nav=parents` chain.
- `arc:instantiations` **may be empty** → a pure description-only node (series/fonds without a digitized version), first-class, without a placeholder manifest.

### 4.3 Instantiation

```jsonc
{
  "type": "Instantiation",
  "arc:instantiationType": "text",                 // required, controlled §5.2
  "arc:original": {                                 // required: reference to the authentic item
    "id": "https://archiv-a.example/master/1897-03-04.tif",
    "mediaType": "image/tiff" },
  "arc:content": {                                  // optional: directly loadable handle (compute)
    "id": "https://archiv-a.example/text/1897-03-04.txt",
    "mediaType": "text/plain" },
  "arc:iiif": "https://archiv-a.example/iiif/1897-03-04/manifest",  // optional: viewer
  "arc:carrier": {                                  // optional: carrier metadata
    "arc:format": "Silbergelatine, 35 mm", "arc:extent": "1 Blatt",
    "arc:preservation": "Master + Zugangskopie" }
}
```

Rules per instantiation: **(R1)** exactly one `arc:instantiationType`; **(R2)** `arc:original` **always** present; **(R3)** `arc:content` and `arc:iiif` optional, at least one *recommended* as soon as renderable/loadable. Multiple instantiations = multiple formats *of one* record (master TIFF + OCR text + PDF), **not** multiple objects.

### 4.4 Annotation (W3C Web Annotation) — segments & notes

A vocabulary for **text and image segments**. Text spans carry W3C selectors; image regions the IIIF `FragmentSelector` (`xywh`); structured texts *additionally* a DTS ref selector.

```jsonc
{
  "type": "Annotation",
  "motivation": "commenting",
  "body": { "type": "TextualBody", "value": "Schlüsselstelle zur Datierung",
            "language": "de" },
  "target": {
    "source": "https://archiv-a.example/text/1897-03-04.txt",
    "selector": [
      { "type": "TextQuoteSelector",                       // primary: robust against editions
        "exact": "am vierten des Monats",
        "prefix": "…schrieb ich Ihnen ", "suffix": " bereits ausführlich…" },
      { "type": "TextPositionSelector", "start": 1420, "end": 1443 },  // exact slicing
      { "type": "arc:DtsRefSelector",                       // optional: only if a citation tree exists
        "arc:resource": "https://archiv-a.example/dts/…", "arc:ref": "p.3.line.7" }
    ]
  }
}
```

For an image region:
```jsonc
"target": { "source": "https://…/iiif/…/canvas/1",
            "selector": { "type": "FragmentSelector", "conformsTo": "http://www.w3.org/TR/media-frags/",
                          "value": "xywh=1200,340,560,180" } }
```

**Why both text mechanisms?** Selectors hit *arbitrary* spans in unstructured sources (letters, typescripts, born-digital) — the archival normal case. The DTS ref addresses *pre-declared* units of structured texts (editions/TEI). They sit side by side as **alternative selectors on the same target**; clients take the one they understand.

### 4.5 Relation — horizontal, typed connections

Vertical = `partOf` (bond to origin). Horizontal = named relations between records, as **lightweight typed predicates** (no `cito:Citation` reification, unless the relation itself needs metadata):

```jsonc
{ "type": "Relation",
  "arc:from": "https://…/item/1897-03-04-brief",
  "arc:relationType": "cito:repliesTo",                 // controlled §5.3
  "arc:to":   "https://archiv-b.example/item/1897-02-20-brief" }
```

### 4.6 Provenance block (PROV-O, four core facts)

```jsonc
"provenance": {
  "prov:wasAttributedTo": { "id": "https://orcid.org/0000-0002-…" },   // who assembled it
  "prov:generatedAtTime": "2026-07-03",                                 // when
  "prov:hadPrimarySource": [ "https://archiv-a.example/", "https://archiv-b.example/" ],
  "prov:wasDerivedFrom": "https://…/corpus/korrespondenz-x?version=0"   // optional: derivation
}
```

Deliberately **without** OCDM snapshot chains/SPARQL deltas — only the semantics "who/when/from what/derived".

---

## 5. Controlled vocabularies (proposal)

### 5.1 `arc:level` (axis A — ISAD/RiC subset)
`fonds` · `subfonds` · `series` · `subseries` · `file` · `item`
*Extensible; `recordset` held in reserve for non-hierarchical bundlings (RiC Record Set).*

### 5.2 `arc:instantiationType` (axis B — medium)
`text` · `image` · `pdf` · `moving-image` · `audio` · `dataset` · `born-digital` · `physical`

### 5.3 `arc:relationType` (horizontal relations)
**CiTO subset (reuse established IRIs):** `cito:repliesTo` · `cito:includesQuotationFrom` · `cito:citesAsSourceDocument` · `cito:usesDataFrom` · `cito:extends` · `cito:agreesWith` · `cito:disagreesWith`
**ARC micro-vocabulary (where CiTO has nothing):** `arc:enclosedWith` · `arc:sameFileAs` · `arc:precedes` / `arc:follows` (original order) · `arc:continues`

---

## 6. The data layer (notebook)

Every renderable/loadable instantiation provides `arc:content` + `mediaType`. The **reference client** reads from it:

| `instantiationType` | `mediaType` examples | Client access |
|---|---|---|
| `text` | `text/plain`, `application/tei+xml` | `rec.text() -> str` |
| `dataset` | `text/csv`, `application/parquet` | `rec.table() -> DataFrame` |
| `image` | `image/tiff`, via `arc:iiif` | `rec.image()` (IIIF/bytes) |
| `moving-image`/`audio` | via `arc:iiif` (time-based) | `rec.media()` |

### Minimal API (Python)
```python
from arc import ArchiveCorpus

corpus = ArchiveCorpus.load("https://…/corpus/korrespondenz-x")   # follows @context
len(corpus)                                    # number of records
for rec in corpus:
    rec.label, rec.level, rec.date
    rec.context                                # partOf chain (fonds→…)
    rec.holder, rec.agents
    rec.text()                                 # from text instantiation
    rec.table()                                # from dataset instantiation -> pandas.DataFrame

corpus.to_dataframe()                          # one row per record (metadata overview)
corpus.where(level="item", type="text")        # filter -> sub-corpus
corpus.relations(type="cito:repliesTo")        # horizontal edges
rec.related("cito:repliesTo")                  # neighbors of a record
corpus.annotations(target=rec)                 # segments/notes
```

The client is a thin HTTP+JSON-LD wrapper (can additionally use MyCapytain for DTS sources, but does not depend on it).

---

## 7. Interop projections (Level 2)

### 7.1 ARC → IIIF Collection *(lossy, but always possible)*
| ARC | IIIF | Note |
|---|---|---|
| `Corpus` | `Collection` | `items` → `items` |
| `Record` with `image`/`moving-image`/`audio` instantiation | `Manifest` reference (`arc:iiif`) | direct |
| pure description-only `Record` | nested `Collection` **or** omitted | IIIF handles an empty node poorly |
| `partOf` | `partOf` (upward) | partial |
| **dropped:** `arc:level`, text selectors, `arc:content` handles, `relations`, `provenance` | — | ARC additions are unknown to IIIF |

→ **IIIF tools see a valid corpus; ARC tools additionally see context + data.**

**Implemented** in [`arc/iiif.py`](../arc/iiif.py) (`to_iiif_collection()`): hierarchical grouping by fonds (`partOf[0]` → nested sub-Collection), provenance → `requiredStatement`, archival context → display-only `metadata`; records without a manifest and non-expressible features (relations, selectors, data layer) are noted in the report (no silent omission). Structure-checked in `tests/iiif_test.py`.

### 7.2 ARC → DTS 1.0 *(only for texts with declared structure)*
- `Corpus`/`Record` → DTS `Collection`/`Resource` (shared `member` pattern).
- `partOf` chain → DTS `nav=parents`.
- Only if a text has a **citation tree**: DTS `Navigation` (CitableUnits, `citeType`) + `Document` endpoint (TEI). Unstructured texts remain selector-addressed (no DTS coercion).

**Implemented** in [`arc/dts.py`](../arc/dts.py) (faithful to DTS 1.0, `@context https://dtsapi.org/context/v1.0.json`): `entry()`, `to_dts_collection()` (root + `to_dts_subcollection()` per fonds), `to_dts_navigation()` (CitableUnits) and `dts_document(ref|start,end, media_type)` (paragraph/range, optionally in the `dts:wrapper` TEI). A paragraph citation tree is laid over unstructured letters; unsupported portions (images, datasets, cito relations, provenance, W3C selectors) are reported. Spec conformance in `tests/dts_test.py`.

### 7.3 Import / consumption
- **IIIF manifests** (image/AV) → directly as `arc:iiif`.
- **EAD/RiC-O** → as a `seeAlso` target (never a mandatory authoring format).
- **DTS-/DTABf-hosted TEI texts** → as `arc:content` (`application/tei+xml`) or `seeAlso`; CC-licensed, notebook-loadable.

---

### 7.4 ARC → Ontologies (CIDOC / RiC — both)

Because ARC stays ontology-neutral, the same corpus projects into *both* the CIDOC-CRM world and RiC-O — the heavy ontology as a projection, exactly like IIIF/DTS. **Implemented** in [`arc/linked_art.py`](../arc/linked_art.py) (`to_linked_art()` — Corpus→`Set`, Record→`HumanMadeObject`, `member_of`, `arc:level`→`classified_as`, IIIF manifest as `subject_of` DigitalObject) and [`arc/ric.py`](../arc/ric.py) (`to_ric_o()` — Corpus/fonds/series→`rico:RecordSet` typed via `rico:hasOrHadType`→Fonds/Series/File, Record→`rico:Record`, `partOf`→`rico:isDirectlyIncludedIn`, instantiations→`rico:hasOrHadInstantiation`, date→`rico:hasCreationDate`, holder→`rico:hasOrHadHolder`). Both carry **all records** — RiC-O even the description-only node natively — unlike the IIIF projection, which carries only manifest-bearing records; each emits an honest "not carried" report (cito relations, content handles, DTS trees). Linked Art gives reach (broad CIDOC adoption), RiC-O archival depth. RiC-O terms verified against RiC-O 1.1; conformance checked in `tests/crosswalk_test.py`.

## 8. Identifier strategy

1. **Prefer existing stable IDs** (institutional URIs, ARK, DOI, Handle).
2. **If an item ID is missing** (the archival normal case): ARC mints a URI (recommended **ARK**, no central fee, granularity/containment-capable) and **binds it to the reference code** via `arc:sourceReference` + `partOf` + `seeAlso`. This keeps the bond resolvable even when the source is only described in analog form.
3. **Actors/places** → Wikidata Q-IDs (inherited VIAF/GND/ISNI links).

---

## 9. Complete example (abridged, Level 1)

```jsonc
{
  "@context": ["https://iiif.io/api/presentation/3/context.json",
               "http://www.w3.org/ns/anno.jsonld",
               "https://arc.example/context/v0.1.json"],
  "id": "https://ex.org/corpus/korrespondenz-x", "type": "Corpus",
  "label": { "de": ["Korrespondenz X (rekonstruiert)"] },
  "arc:conformsTo": "https://arc.example/profile/v0.1",
  "creator": { "id": "https://orcid.org/0000-0002-0000", "label": { "none": ["A. K."] } },
  "rights": "https://creativecommons.org/licenses/by/4.0/",
  "provenance": { "prov:wasAttributedTo": { "id": "https://orcid.org/0000-0002-0000" },
                  "prov:generatedAtTime": "2026-07-03",
                  "prov:hadPrimarySource": ["https://archiv-a.example/","https://archiv-b.example/"] },
  "items": [
    { "id": "https://archiv-a.example/item/1897-03-04", "type": "Record", "arc:level": "item",
      "label": { "de": ["Brief an Y, 1897-03-04"] }, "arc:date": { "dcterms:date": "1897-03-04" },
      "partOf": [ { "id": "https://archiv-a.example/fonds/x", "arc:level": "fonds",
                    "label": { "de": ["Nachlass X"] } } ],
      "arc:sourceReference": "CH-001234, Nachlass X, Korr. 5",
      "seeAlso": [ { "id": "https://archiv-a.example/ead/x.xml#c0123", "format": "application/xml" } ],
      "arc:instantiations": [
        { "type": "Instantiation", "arc:instantiationType": "image",
          "arc:original": { "id": "https://archiv-a.example/master/1897-03-04.tif", "mediaType": "image/tiff" },
          "arc:iiif": "https://archiv-a.example/iiif/1897-03-04/manifest" },
        { "type": "Instantiation", "arc:instantiationType": "text",
          "arc:original": { "id": "https://archiv-a.example/text/1897-03-04.txt", "mediaType": "text/plain" },
          "arc:content":  { "id": "https://archiv-a.example/text/1897-03-04.txt", "mediaType": "text/plain" } }
      ] },
    { "id": "https://archiv-b.example/item/1897-02-20", "type": "Record", "arc:level": "item",
      "label": { "de": ["Brief von Y, 1897-02-20"] },
      "partOf": [ { "id": "https://archiv-b.example/fonds/y", "arc:level": "fonds",
                    "label": { "de": ["Bestand Y"] } } ],
      "arc:instantiations": [] }        // pure description-only node (not yet digitized)
  ],
  "relations": [
    { "type": "Relation", "arc:from": "https://archiv-a.example/item/1897-03-04",
      "arc:relationType": "cito:repliesTo", "arc:to": "https://archiv-b.example/item/1897-02-20" }
  ],
  "annotations": [
    { "type": "Annotation", "motivation": "commenting",
      "body": { "type": "TextualBody", "value": "Datierungshinweis", "language": "de" },
      "target": { "source": "https://archiv-a.example/text/1897-03-04.txt",
                  "selector": [ { "type": "TextQuoteSelector", "exact": "am vierten des Monats" } ] } }
  ]
}
```

---

## 10. Open points for 0.2

- **Write out `@context` concretely** and publish it under a stable URL (namespace decision, `w3id.org`?).
- **JSON Schema validator** (Draft 2020-12) + example test corpora per conformance level.
- **DTS export adapter** and **IIIF Collection projector** as reference code.
- **Frictionless Data Package alignment**: can an ARC corpus additionally be profiled as a Data Package? (Verify spec details.)
- **Naming/governance:** "ARC" vs. collision with "ARK"; possible affiliation with a (reactivated) IIIF Archives Community Group.
- **Selector robustness:** recommendation to always pair `TextQuoteSelector` + `TextPositionSelector`.
- **Rights per instantiation** (not only per corpus) — check the need.

---

*Draft 0.1. Next sensible step: fix `@context` + JSON Schema and run the example corpus against a prototype client.*
