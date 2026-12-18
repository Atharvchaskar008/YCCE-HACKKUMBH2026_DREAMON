# DREAMON — Genomic Inspector, Scientific Copilot, Evidence & Export

## Overview
Adds a responsive two-column **Inspector & Copilot** workspace to the existing DREAMON workbench (`server.py` + `web/`), while preserving all five core workbench modules (`pipeline`, `genomics`, `crispr`, `population`, `habitat`).

## Modules Implemented
1. **Genomic Inspection & Illustrative Simulation (`features/inspector/feature.py`)**
   - Supports FASTA upload and manual input with IUPAC DNA validation (`A, C, G, T, U, N, R, Y, W, S, M, K, B, D, H, V, -`).
   - Computes real sequence statistics: length, record metadata, canonical nucleotide counts, GC%, AT%, ambiguous base positions, quality tier, and sliding-window GC%.
   - Clearly separates real calculated statistics from predefined illustrative synthetic before-and-after curves and research uncertainty indicators.
2. **Scientific Copilot (`features/inspector/copilot.py`)**
   - Server-side `POST /api/copilot` reading `GEMINI_API_KEY` / `GOOGLE_API_KEY` strictly on the backend (never exposed to the client or committed).
   - Strips all raw DNA sequences via `sanitize_context_for_ai()` before any external AI call.
   - Provides 5 suggested questions and structured responses (`assessment_summary`, `documented_concerns`, `research_limitations`, `evidence_gaps`, `scientific_references`, `scientific_disclaimer`).
   - Automatically falls back to clearly labelled deterministic offline analysis when Gemini is unavailable.
3. **Scientific Evidence (`features/inspector/evidence.py`)**
   - Server-side `GET /api/evidence` querying the Europe PMC REST API (`title`, `authors`, `year`, `journal`, `source_url`), returning an honest offline notice with zero fabricated citations if unreachable.
4. **Species Catalogue Adapter (`features/inspector/species_adapter.py`)**
   - Inspects the repository for an external species catalogue first and consumes it cleanly; falls back to an explicitly labelled temporary demonstration adapter when none is present.
5. **Assessment Export (`web/inspector.js`, `web/styles.css`)**
   - Print-to-PDF report via `@media print` and `window.print()`, plus structured assessment JSON download.
