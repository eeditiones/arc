# IIIF for Archives — Concept

**Working title:** **ARC — Archival Research Corpus** *(provisional; naming still open)*
**Phase 2 of 3:** *Landscape analysis* → Concept → *Technical design*
**Status:** 2026-07-03 · builds on [`docs/01-landscape-analysis.md`](./01-landscape-analysis.md)

---

> ⚠️ **Feasibility study / pilot.** ARC is an exploratory proof of concept, not a ratified standard. The model, vocabularies, and reference code here are provisional and subject to change.

## 1. The Problem in One Paragraph

Researchers today assemble their source material from many archives — a letter here, a photo series there, an audio tape, an administrative dataset. As soon as they do this, **the archival context falls apart**: the item is detached from its fonds, its series, its provenance, and becomes a context-free file. At the same time, every tool (Tropy, Zotero, Mirador, local folders) locks the result into its own format. There is **no portable, cross-institutional format for an assembled corpus that preserves context while remaining computationally analyzable.** IIIF solves this for the *display* of images — but not for context, not for non-image material, not for *data-side* downstream processing.

## 2. Vision

**ARC is a lightweight, IIIF-compatible JSON-LD format with which researchers bundle material from any number of archives into *one* corpus — context-preserving, citable, shareable, and at the same time openable in a viewer *and* loadable in a notebook.**

An ARC corpus is at once:
- a **collection with back-provenance** — every item knows which fonds/which series it comes from (the *archival bond*),
- a **viewer object** — it opens in Mirador, Universal Viewer & co. because it reuses IIIF,
- a **dataset** — iterable, with direct content handles for text and data (Jupyter/pandas),
- a **shareable document** — a single URL that colleagues can open, fork, and extend.

## 3. Guiding Principle: what ARC is *not* (scope/non-goals)

ARC is deliberately thin. It is expressly **not**:

- **not a replacement for EAD, ISAD(G), or RiC.** Institutional in-depth description stays where it is; ARC *links* to it instead of duplicating it.
- **not a new viewer and not a hosting platform.** ARC describes a corpus; display and storage are handled by existing IIIF tools or any web server.
- **not a digitization or encoding standard.** ARC dictates to no one how text (TEI/DTABf) or image (Image API) is produced — it references what exists.
- **not a central infrastructure.** No central catalog; federation via open web mechanisms (Change Discovery / Activity Streams).

The value lies in **a thin, interoperable layer** precisely at the gap — not in completeness.

## 4. Target Audiences (personas, archive-type-neutral)

| Persona | Needs | Uses ARC as |
|---|---|---|
| **Researcher** (core) | Collect material from several institutions, cite it with context, analyze it computationally, share it | Corpus container: collect → annotate → load → publish |
| **Contributing institution** | Make its own fonds embeddable without a system change | Export target: expose existing IIIF manifests + finding aids via link |
| **Tool/aggregator developer** | A predictable format to consume/produce | Interop contract: one JSON-LD profile, many tools |

The standard is designed so that **in the minimal case the contributing institution has to do nothing new at all** — as long as it has IIIF manifests and/or a finding aid on the web, a researcher can build an ARC corpus from it.

## 5. Target Scenarios

1. **Bringing together the scattered.** A dispersed correspondence from five archives is reconstructed as *one* corpus — each piece keeps its provenance bond (cf. Judy Chicago Research Portal).
2. **Citing context-preservingly.** A citation refers not only to the item but to its level and parent chain (fonds → series → file).
3. **Referencing with excerpt precision.** A letter paragraph *or* an image region — the same annotation vocabulary (W3C Web Annotation, as in IIIF).
4. **Analyzing computationally.** `corpus.to_dataframe()` in the notebook; full texts, tables, metadata loaded directly (Collections as Data).
5. **Sharing & continuing.** Pass on the corpus as a URL; colleagues open it in a viewer or fork it for their own questions.
6. **Discovering in a federated way.** Aggregators harvest new/changed corpora via Change Discovery, without centralization.

## 6. Design Principles (the six guiding decisions)

1. **Link out, don't overload.** Attach archival semantics via `seeAlso`/`partOf`/`homepage`/`rendering`, don't force it into IIIF.
2. **Level ⟂ medium.** Archival level (fonds…item) and carrier/content type are two orthogonal axes.
3. **Record ↔ Instantiation.** A record has 0..n embodiments — this handles description-only, physical-only, born-digital, and multiple formats.
4. **Thin JSON-LD profile** over IIIF, with a *small subset* of RiC relations — not full EAD/RiC-O.
5. **Change Discovery / Activity Streams** as federation instead of centralization.
6. **Machine actionability as a first-class goal.** Every instantiation provides a direct, typed content handle; corpus = viewer object *and* dataset.

## 7. Conceptual Architecture

### 7.1 Five Core Objects

- **Corpus** — the container. Ordered, mixed member list (whole records *and* excerpts), plus corpus metadata, creator, rights, provenance of the assembly.
- **Record** — an archival unit. Carries `level` (axis A), `partOf` (parent chain = archival bond), and references to the institutional description (`seeAlso` → EAD/RiC).
- **Instantiation** — a concrete embodiment of a record (axis B). Type from `{text, image, pdf, moving-image, audio, dataset, born-digital, physical}`; **always** an original reference, **optionally** an IIIF canvas *and* a direct `content` handle (+`mediaType`).
- **Context** — the linked origin: parent nodes, finding aid, catalog entry, agents/places (preferably via Wikidata Q-IDs).
- **Selection / Annotation** — an excerpt (text span via `TextQuoteSelector`/`TextPositionSelector`, image region via IIIF) plus an optional researcher note. One vocabulary for text *and* image.

### 7.2 How It Maps onto Existing Standards

| ARC concept | Reuses | ARC adds |
|---|---|---|
| Corpus tree / bundle | IIIF **Collection** (nesting), Linked Art **Set + member_of** | mixed members (excerpts!), typed levels |
| Object structure | IIIF **Manifest / Canvas / Range** | Record↔Instantiation separation |
| Excerpts & notes | **W3C Web Annotation** (selectors), IIIF Content Search | unified text/image vocabulary within the corpus |
| Context / provenance | `seeAlso`→EAD/RiC, `partOf`, EDM provider pattern | small RiC relation subset, back-provenance of the assembly |
| Data side | **Frictionless Data Package**, "Collections as Data" | typed `content` handles, notebook client |
| Identity | **Wikidata** Q-IDs; schema.org as discovery layer | — |
| Federation | IIIF **Change Discovery** / Activity Streams | — |

### 7.3 Illustrative Skeleton *(non-normative — schema follows in Phase 3)*

```jsonc
{
  "type": "Corpus",
  "label": "Korrespondenz X (rekonstruiert)",
  "creator": "…",                     // who assembled it
  "items": [
    {
      "type": "Record",
      "level": "item",
      "label": "Brief an Y, 1897-03-04",
      "partOf": "https://archiv-a.example/fonds/…/serie/…",   // the bond
      "seeAlso": "https://archiv-a.example/ead/…#c0123",       // EAD/RiC
      "instantiations": [
        { "type": "image", "iiif": "https://archiv-a.example/iiif/…/manifest",
          "content": "https://archiv-a.example/…/master.tif", "mediaType": "image/tiff" },
        { "type": "text",  "content": "https://archiv-a.example/…/brief.txt",
          "mediaType": "text/plain" }
      ]
    }
    // … further records, also from other archives
  ],
  "annotations": [
    { "target": "…/brief.txt", "selector": { "type": "TextQuoteSelector",
        "exact": "…", "prefix": "…", "suffix": "…" }, "note": "Schlüsselstelle" }
  ]
}
```

## 8. Relationship to IIIF (the compatibility commitment)

ARC **does not reinvent IIIF** and **does not replace it** — it *wraps* it:

- An ARC `Record` with an `image`/`moving-image`/`audio` instantiation simply points to a **normal IIIF manifest**. Any IIIF viewer opens it.
- An ARC `Corpus` is designed so that a **valid IIIF Collection can be projected from it** (lossy: the ARC additions — levels, excerpts, data handles — then drop away, the IIIF base scaffold remains usable).
- ARC annotations are **W3C Web Annotations**, the same basis as IIIF.

Thus: **IIIF tools see a corpus; ARC tools additionally see context and data.** Backward compatibility without lock-in.

## 9. Open Questions for Phase 3 (technical design)

- **Normative JSON schema** for Corpus/Record/Instantiation/Selection + JSON-LD `@context`.
- **Controlled vocabularies:** `level` (ISAD/RiC subset) and `instantiation.type` — final value lists.
- **RiC relation subset:** which concrete relations (provenance, authorship, membership) are adopted?
- **Projection onto IIIF Collection:** exact mapping rules + what is lossless/lossy.
- **Identifier strategy:** when to mint ARKs/URIs at item level if the source has no stable ID?
- **Reference client (Python):** minimal API (`load`, iteration, `text()`, `table()`, `to_dataframe()`).
- **Frictionless alignment:** profile ARC as a Data Package or merely lean on it? (Verify spec details.)
- **Naming:** "ARC" is a working title — check for collision with "ARK"/others.

---

*Concept version 0.1. Feedback feeds into `docs/02-concept.md`; the technical design emerges as `docs/03-technical-design.md`.*
