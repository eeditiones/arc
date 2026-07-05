# IIIF for Archives — Landscape Analysis

**Project:** A lightweight, IIIF-compatible standard with which researchers can assemble material from different archives into a portable, shareable corpus — while preserving archival context.

**Phase 1 of 3:** Landscape analysis → *concept* → *technical design*
**Status:** 2026-07-03

---

> ⚠️ **Feasibility study / pilot.** ARC is an exploratory proof of concept, not a ratified standard. The model, vocabularies, and reference code here are provisional and subject to change.

## 1. Executive Summary

The suspected gap **actually exists** and is precisely delineated: there is **no established, portable, cross-institutional format for a researcher-assembled corpus with preserved archival context.** The benefit is repeatedly *named* as a goal in the literature — at times word-for-word matching this project idea — but never condensed into a specification.

The natural home for this, the **IIIF Archives Community Group**, existed but has since been **closed** and left behind nothing published apart from meeting notes ([iiif.io/community/groups/archives](https://iiif.io/community/groups/archives/)). The field is thus both ripe and open.

---

## 2. The Field in Four Layers

| Layer | Established standards | Maturity | Significance for us |
|---|---|---|---|
| **1. Description** — what is this, in what context | ISAD(G); EAD3/EAC-CPF (XML); **RiC-CM 1.0 / RiC-O 1.1** (graph/RDF) | high, but heavy | Semantic source — adopt only a small subset |
| **2. Presentation** — how is it displayed | **IIIF Presentation 3.0** (JSON-LD); Image / AV / Content-Search / Change-Discovery | high, stable | Foundation — tree + structure for free |
| **3. Assembly** — researchers assemble | IIIF Content State; W3C Web Annotation; Tropy; Zotero groups; Mirador workspaces | fragmented | **This is where the gap is** |
| **4. Aggregation / Sync** — cross-institutional discovery | Archives Portal Europe → EDM → Europeana; OAI-PMH → ResourceSync / **Change Discovery** | mature, in transition | Change Discovery / Activity Streams as the sync backbone |

**Trend across all layers:** away from XML/metadata-only pull (OAI-PMH, frozen since 2002) toward **JSON-LD, resource-native, change-driven**. This confirms the fundamental decision: a JSON-LD profile on an IIIF basis is the right place.

---

## 3. Layer 1 — Description Standards

### ISAD(G)
The ICA's conceptual model based on *respect des fonds*: **multilevel description** from the general to the specific across the hierarchy **fonds → sub-fonds → series → file → item**. 26 data elements in 7 areas, 6 of them essential. Four rules decisive for the data model: (1) description from the general to the specific; (2) information appropriate to the level; (3) **explicit linking of each unit to its parent node**; (4) non-repetition (shared information at the highest level). ISAD(G) is a **strict tree**; context is inherited downward — an item without its ancestors is meaningless ([ICA ISAD(G) PDF](https://www.ica.org/app/uploads/2024/01/CBPS_2000_Guidelines_ISADG_Second-edition_EN.pdf)).

### EAD3 / EAC-CPF
**EAD3** (LoC/SAA, since Aug 2015) encodes the hierarchy in XML through recursive `<c>` components (up to 12 levels), each with a `<did>` block — mapping the ISAD hierarchy directly ([EAD3 Tag Library](https://www.loc.gov/ead/EAD3taglib/EAD3-TL-eng.html)). **EAC-CPF 2.0** (2022) separately describes the **agents/creators** (persons, corporate bodies, families) — the first step in the standards world toward treating context/provenance as an object in its own right.

**Pain points for machine-readability:** finding aids mix structured data with long running text; the same content can be encoded very differently (lossy migrations, cf. "The Devil's Shoehorn"); EAD is a **document format, not a graph** — relationships are implicit in nesting/ordering ([code4lib](https://journal.code4lib.org/articles/12239)).

### Records in Contexts (RiC)
The graph-based successor. **RiC-CM 1.0** (30 Nov 2023) unifies and replaces ISAD(G), ISAAR(CPF), ISDF and ISDIAH in a single model ([ICA EGAD](https://www.ica.org/ica-network/expert-groups/egad/records-in-contexts-conceptual-model/)). **RiC-O 1.1** (22 May 2025) is the OWL implementation — RDF, Linked Data, SPARQL-capable.

Three structural breaks with ISAD(G): (1) **relationships as first-class objects**; (2) separation of the intellectual **Record** from its **Instantiation(s)**; (3) bottom-up via **Record Sets** instead of a top-down tree → can represent **multiple provenance** (one record in several contexts), which the single tree of ISAD(G) cannot ([Wikipedia: RiC](https://en.wikipedia.org/wiki/Records_in_Contexts)).

**But:** ~107 classes, ~480 object properties, RDF/OWL/SPARQL tooling — **far too heavy** for researchers or small institutions. The ICA itself calls RiC-O a "transitional ontology" ([ICA RiC-O](https://www.ica.org/standards/RiC/ontology)). → A clear argument for a **lean profile** instead of full RiC-O.

### The Archival Bond
The **archival bond** is the contextual relationship of each record to the other records accumulated in the same transaction — the web of links that gives records their evidential value. Enforced through **provenance / respect des fonds** and **original order**. This is precisely where the difference between archive ↔ library lies: libraries describe individual objects by content/subject; archives describe a **fonds** with shared provenance. Item-level description alone "turns photo archives into stock-photo libraries" — content without meaning ([margotnote](https://www.margotnote.com/blog/2018/11/05/item-level-description)).

### Serialization & Identifiers
- **No official JSON/JSON-LD** for EAD3/EAC-CPF (XML only). EAD→RDF is possible but lossy and not canonical.
- **RiC-O is natively RDF** — the only graph-native option, but heavy.
- **IIIF is already JSON-LD** → a thin, RiC-inspired JSON-LD profile on IIIF structures is the pragmatic path and appears to be an **unfilled gap**.
- **Identifiers:** reference codes are hierarchical and institution-local, not globally resolvable. **ARK** supports granularity + containment and can be minted without a central fee. **Stable item-level IDs are often absent in archives** — a central constraint: possibly mint ARKs/IIIF URIs and bind them to the reference codes.

---

## 4. Layer 2 — IIIF (the Foundation)

Six stable specifications ([iiif.io/api](https://iiif.io/api/)): Image 3.0, **Presentation 3.0**, Content Search 2.0, **Change Discovery 1.0**, Authorization Flow 2.0, **Content State 1.0**. Presentation 4.0 (including 3D) is in preparation.

**Structure:** **Collection** (ordered list of manifests and/or further collections → **native nesting = tree**), **Manifest** (one compact object), **Canvas** (display surface, content is "painted" via annotation), **Range** (structure *within* a manifest, e.g. table of contents). The common mapping: fonds → top collection, series → nested collection, file/item → manifest, page → canvas, analytical subdivision → range.

**Where IIIF falls short for archives** (confirmed among others by [Critelli 2026, preprint](https://arxiv.org/abs/2601.14823) — *not peer-reviewed, valuable as an idea, not citable as authority*):
- **No native provenance/custody model** (`metadata` is only free text).
- **Archival bond not expressible** — nesting provides containment, not the *why* of belonging together.
- **Description-only nodes** (records without a digital surrogate — the normal case) fit poorly into the canvas/painting model.
- **Mixed media** and born-digital do not map uniformly.
- **No typed levels** (fonds/series/file/item) — only generic `label`/`metadata`.

**Idiomatic bridge (link out):** `seeAlso` → EAD/RiC XML, `partOf` → parent node, `homepage` → catalog entry, `rendering` → PDF finding aid / original download.

**Assembly already exists as UX:** Mirador (multi-user workspace, comparison across institutions), drag-manifest, Universal Viewer, Exhibit, Storiiies, Digital Manuscripts Toolkit.

---

## 5. Layer 3 — Assembly: the Gap Map

All the building blocks exist, but none is the whole:

- **IIIF Collection** — bundles portably, **but only whole manifests/collections**; no excerpts, no annotations *within* the container. (Open [IIIF issue #63](https://github.com/IIIF/discovery/issues/63): a collection that mixes whole objects *and* excerpts — unresolved.)
- **IIIF Content State 1.0** — cross-institutional and **excerpt-precise**, **but as an ephemeral "view to open"**, not a durable, describable corpus ([spec](https://iiif.io/api/content-state/1.0/)).
- **W3C Web Annotation** — can span institutions and carry context, **but models comments *about* resources**, not a curated bundle of the resources themselves; barely supported as a "collection" by viewers ([W3C](https://www.w3.org/TR/annotation-model/)).
- **RiC-O** — has the semantics, **but is too heavy** (~480 properties).
- **Tools** (Tropy, Zotero groups, Mirador workspace JSON, Recogito, Omeka-S) — allow assembly, **but each locks the corpus into its own format**; no documented exchange.

**The glue to be filled:** a *durable, describable, shareable* corpus object that (a) reuses IIIF presentation + Web Annotation (falls into existing viewers/tools), (b) allows **mixed members** — whole manifests *and* excerpts — and (c) carries **researcher context + back-provenance to the source** as first-class data.

---

## 6. Layer 4 — Aggregation & Sync

- **Archives Portal Europe** aggregates finding aids via **apeEAD** (a subset of EAD 2002; also EAD3), harvests monthly via OAI-PMH, converts to **EDM** and is the **domain aggregator for archives in Europeana**. No native IIIF service ([APE](https://www.archivesportaleurope.net/)).
- **Europeana Data Model (EDM):** pattern of `edm:ProvidedCHO` + `edm:WebResource` + `ore:Aggregation`; **three-tier provenance** (`dataProvider` / `intermediateProvider` / `provider`). IIIF is attached *alongside* the record (`dcterms:isReferencedBy`), **never as the record itself** ([EDM-IIIF-Pattern](https://europeana.atlassian.net/wiki/spaces/EF/pages/2189262875/EDM+IIIF+pattern)).
- **Linked Art** — a JSON-LD profile of CIDOC-CRM, v1.0 (Feb 2025), "90% of the cases, 10% of the complexity". **Has its own archive model:** fonds→series→item as nested **`Set`s via `member_of`**, **separates intellectual order from physical containership**, allows *one item in several archives simultaneously* — exactly our requirement. IIIF-friendly ([Linked Art Archives](https://linked.art/model/archives/)).
- **Sync direction:** from OAI-PMH (2002, XML, metadata-only) toward resource-native, change-driven sync — **ResourceSync** (on sitemaps) and **IIIF Change Discovery** (on **W3C Activity Streams**). For an IIIF-native standard, **Change Discovery / Activity Streams** is the idiomatic sync layer.
- **Wikidata** as a pragmatic identity hub for agents/places (Q-IDs, inherited VIAF/GND/ISNI links) instead of one's own authority data.
- **schema.org** (`ArchiveComponent`, `ArchiveOrganization`) as a thin discovery/exposure layer *over* the actual model — not as a replacement.

---

## 7. Prior Work We Build On

- **Linked Art archive model** (`Set` + `member_of`, intellectual ⟂ physical, multi-membership) — strongest candidate as a template.
- **Judy Chicago Research Portal** (5 institutions, IIIF 2024) — a working showcase of the target scenario ([Portal](https://judychicagoportal.org/)).
- **Archives Hub Labs (Jisc)** — explicitly tested IIIF-collection-as-archive-hierarchy, with honest notes on the limits.
- **Tropy + tropiiify + Canopy** — the only existing "researcher collects → generates static IIIF" pipeline.
- **Bodleian IIIF Manifest Editor** — builds new manifests from parts of existing ones, across the web.
- **Archival IIIF** — a framework for born-digital archives with a hierarchy viewer.

**Honesty:** the academically closest evidence (Critelli 2026) is a non-peer-reviewed preprint; the exact closure date of the IIIF Archives CG is unconfirmed. Neither changes the direction.

---

## 8. Handling Different Object Types

Guiding principle: **object type and description level are two orthogonal axes.** A node *always* has a level (A) and *optionally* content of one or more types (B).

- **Axis A — archival level:** fonds → series → file → item (media-independent).
- **Axis B — carrier/content type:** text, image, film/video, audio, spreadsheet, born-digital, physical-only, description-only.

### Record ↔ Instantiation as a Bridge
From RiC: a **Record** (intellectual unit) has **0..n Instantiations** (concrete embodiments). This solves exactly the cases where pure IIIF fails:
- **Description-only** → 0 instantiations; a first-class node with context, without a canvas, without a placeholder manifest.
- **Physical-only** → one `physical` instantiation, citable, without an IIIF resource.
- **Born-digital / non-renderable** (email, database, CAD) → instantiation via `rendering`/`seeAlso` instead of a canvas.
- **Several formats of the same record** (master TIFF + access JPEG + OCR + PDF) → several instantiations of *one* record, not several objects.

### Type by Type
Rule of thumb: **every type has (a) the original and (b) often a renderable derivative.** Renderable → IIIF canvas; original → always as a downloadable instantiation.

| Type | Original (always) | Inline via | Viewer experience |
|---|---|---|---|
| **Text file** (.txt, .docx, TEI) | `rendering` | Canvas, Body `Text`; with layout → PDF/image derivative | Display / full text (Content Search) |
| **PDF** | `rendering` | pages as canvases + text layer | paging, deep zoom, full text |
| **Image** (TIFF/JPEG/PNG) | Master (`rendering`) | Canvas + `Image` via Image API | deep zoom, region annotation |
| **Film** (analog, digitized) | Master (`rendering`) | time-based canvas, `Video` (access MP4) | player + timeline |
| **Video** (born-digital) | Original (`rendering`) | time-based canvas, `Video` | ditto |
| **Audio** | Master (`rendering`) | time-based canvas, `Sound` | player + transcript |
| **Spreadsheet** (.xlsx/.csv) | Original (`rendering`) | **no native body** → preview derivative (PDF/HTML table) | preview + download |
| **Born-digital / other** | Original (`rendering`) + `seeAlso` | usually no canvas | context + download |

Two edge cases: **spreadsheets** have no native IIIF body → an optional preview derivative, the original is preserved authentically (rendering = bonus, not obligation). **Film vs. video** is the same thing in data-model terms (time-based canvas); the analog/born-digital distinction belongs in the **instantiation metadata**, not on the rendering axis.

**Proposed vocabulary `instantiation.type`:** `text · image · pdf · moving-image · audio · dataset · born-digital · physical`. Two mandatory rules per instantiation: (1) **always** a reference to the original (`rendering`/`seeAlso`); (2) **optionally** an IIIF canvas (`iiif`).

---

## 9. Data, Text & Machine-Actionability

A blind spot of IIIF: it is **pixel- and viewer-centric**. A manifest says "this is how you *display* it", not "this is how you *load and compute* the content". For an archive corpus that also encompasses texts and data, this is precisely the core requirement. The standard therefore acquires **two faces**:

1. **Viewer-openable** (the IIIF side — image, film, deep zoom, region annotation) and
2. **Notebook-loadable** (the data side — iterable, directly against the actual bytes/texts/tables).

### Consequences for the Data Model
- **Each instantiation provides, alongside the viewer link, a direct, typed content handle:** not only `iiif: <manifest>` but also `content: <url>` + `mediaType` (e.g. `text/plain`, `application/tei+xml`, `text/csv`, `application/parquet`). The notebook fetches the *real* content, not a screenshot.
- **The corpus object is machine-iterable** — flat, resolvable JSON-LD; a corpus becomes a *dataset*.
- **Reference client (Phase 3)** turns this into idiomatic analysis:

```python
corpus = ArchiveCorpus.load("https://.../my-corpus.json")
for rec in corpus:
    rec.metadata      # title, level, date
    rec.context       # partOf chain = archival bond
    rec.text()        # full text, if a text/tei instantiation exists
    rec.table()       # -> pandas.DataFrame, if a dataset instantiation
df = corpus.to_dataframe()
```

Image/film remain addressable via IIIF; text and data get a *direct* path into the computational context.

**Anchor:** the **"Collections as Data"** movement (Santa Barbara Statement, Padilla) demands exactly this; the **Frictionless "Data Package"** (a lightweight JSON descriptor for datasets) is a direct model. Our standard sits deliberately at the **intersection of IIIF (visual) and Collections-as-Data (computational)** — the unoccupied niche. *(Verify the exact Frictionless spec details in the technical phase.)*

### Referencing Text Segments — and the DTA Question

Examined: **DTA (Deutsches Textarchiv) / DTABf (DTA base format).** Finding: DTABf is a strict **TEI-P5 subset** (~80 elements, BBAW, CC BY-SA), i.e. a full-text **encoding format**, not a referencing format ([DTABf docs](https://www.deutschestextarchiv.de/doku/basisformat), [GitHub](https://github.com/deutschestextarchiv/dtabf)). **Not** suitable as a mandatory format, because:
1. **expensive to produce** — authoring means full TEI transcription + markup (editorial edition work);
2. **XML instead of JSON-LD** — fights against the IIIF/JSON-LD foundation; sub-page referencing falls back to XPointer-into-XML, does not compose with IIIF annotations;
3. the public granularity is the **page** (`?p=217`) — which we get more cleanly via IIIF canvases ([example](https://www.deutschestextarchiv.de/book/view/sailer_selbstmord_1785?p=217)).

**Verdict:** carry DTABf **as an optional import/interop path** (DTA texts are CC-licensed and freely loadable via TEI-P5/API → ideal for the notebook), **never as a mandatory authoring format.**

**Instead, for the text layer: W3C Web Annotation selectors** ([W3C](https://www.w3.org/TR/annotation-model/)) —
- `TextQuoteSelector` (quote + prefix/suffix) as the primary, robust anchor (survives small text changes),
- optionally `TextPositionSelector` (character offsets) for machine-precise slicing.

This is **the same annotation model that IIIF Presentation 3 speaks** → text passages and image regions share *one* vocabulary. For text-in-image (OCR) additionally the **IIIF Content Search API 2.0** ([spec](https://iiif.io/api/search/2.0/)). **CTS/CTS-URN** rejected (requires a citation hierarchy + a resolver per text — overkill for ad-hoc corpora).

*Open verification: the text-plus carrier scope of DTABf and any sub-page canonical URLs on the DTA platform are unconfirmed.*

---

## 10. Load-Bearing Design Decisions (Foundation for the Concept)

1. **Link out, don't overload.** Do not press EAD/RiC into IIIF, but attach it via `seeAlso`/`partOf`/`homepage`/`rendering`; a thin profile defines which hooks carry archival semantics.
2. **Decouple level and medium** (two axes).
3. **Record ↔ Instantiation** (from RiC) for all object types and non-digital surrogates.
4. **Thin JSON-LD profile** over IIIF structures with a *small subset* of RiC relations — not full EAD, not full RiC-O.
5. **Change Discovery / Activity Streams** as the federation/sync layer instead of centralization.
6. **Machine-actionability as a first-class goal** (not only display): every instantiation provides a direct, typed content handle; the corpus is at once a viewer object and a dataset (notebook-loadable). Text segments via W3C Web Annotation selectors; DTABf only as an optional import path (see §9).

Reuse what IIIF provides for free: nested **Collections** = the tree; **Ranges** = structure within the manifest. What remains to be filled is the **semantics** (typed levels, archival bond, provenance, description-only nodes) plus a **durable corpus object with mixed members** (whole objects + excerpts) and back-provenance to the source.

---

## 11. Open Decisions for Phase 2 (Concept)

- Target scenario **generic** or sharpened to one archive type (literary, state, corporate archive)? (sharpens the personas)
- Concretize the personas/target scenarios (researcher, contributing institution, aggregator).
- Delimitation: what the standard *is not* (not a replacement for EAD/RiC, not a new viewer).

---

## Sources & Verification Notes

Central primary sources are linked inline. To be checked before being cited as load-bearing: Critelli 2026 (arXiv 2601.14823, not peer-reviewed); exact APE figures (secondary); native IIIF support at APE (inferred from the absence of documentation); the exact closure date of the IIIF Archives CG; the precise class/property counts of CIDOC-CRM and RiC-O (they vary depending on how modules/versions are counted).
