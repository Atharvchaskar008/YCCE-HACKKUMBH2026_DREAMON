# DREAMON — Conservation Genomics & Ecological Decision-Support Platform

**YCCE HackKumbh 2026 | Problem Statement: SDG-02 — Genetic Rescue of Endangered and Extinct Species**

## Overview

**DREAMON** is a scientific decision-support software platform designed for wildlife conservation departments, biodiversity researchers, and conservation authorities. When a species is reduced to a critically small population (for example, just 12 remaining individuals), conservation teams must understand both **genetic viability** and **ecological survival** before committing to high-stakes real-world interventions.

This platform integrates authentic comparative genomics, CRISPR off-target risk assessment, multi-generation population genetics simulation, and climate-aware habitat modeling into one cohesive scientific workflow—processing previously unseen biological sequences and climate scenarios dynamically rather than relying on hardcoded or precomputed results.

## Core Questions Addressed

- **Genetic Vulnerability:** Why is the target species genetically vulnerable, and how severe is diversity loss or inbreeding risk?
- **Evolutionary Divergence:** How does the endangered species differ genetically from its closest living relative?
- **Intervention Safety:** What unintended off-target risks could a proposed CRISPR-based genetic intervention introduce?
- **Demographic & Genetic Recovery:** Can a small population recover genetically and demographically over 50+ generations under different management or rescue strategies?
- **Climate Resilience:** Will the species' natural habitat remain suitable under climate warming scenarios (such as a **+2.5°C** temperature increase)?

## Mandatory System Components

1. **Comparative Genomics**
   Compares DNA sequences from a threatened/endangered species against its closest living relative to quantify sequence divergence, identify biologically meaningful variants, and assess genetic vulnerability.
2. **CRISPR Safety Assessment**
   Computationally evaluates candidate guide RNAs and target edits for off-target binding risk and unintended genomic consequences across reference sequences.
3. **Population Recovery Simulator**
   Models allele frequency dynamics, inbreeding, genetic drift, heterozygosity, and effective population size across generations (e.g., 50-generation projections) under baseline and intervention scenarios.
4. **Ecological Digital Twin**
   Simulates habitat suitability and environmental stress under baseline conditions and climate-warming perturbations (including **+2.5°C** scenarios), linking ecological capacity to long-term population survival.

## Design Principles

- **Genuine Computation:** All genomic comparisons, off-target scoring, genetic drift/inbreeding simulations, and climate-habitat projections run dynamically on live user/judge inputs—no hardcoded outputs or LLM-fabricated calculations.
- **Explainable Decision Support:** Translates quantitative metrics and simulation outputs into clear, auditable evidence for conservation scientists and policymakers (with optional narration clearly separated from computation).
- **Benchmarkable & Reproducible:** Designed for algorithmic efficiency, reproducible local installation, and transparent quantitative verification (`EVAL_REPORT.md`).

## Status

Initial repository setup (`README.md`). Architecture, scientific modules, benchmarks, and reproducible setup instructions are under active development for YCCE HackKumbh 2026.
