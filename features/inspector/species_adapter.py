"""Species catalogue adapter for DREAMON.

Inspects the repository for an existing teammate-owned species catalogue first
and consumes it without duplicating data. When no external catalogue is ready,
falls back to an explicitly labelled temporary demonstration adapter.
"""
import importlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

CATALOGUE_CANDIDATE_FILES = (
    ROOT / "data" / "species_catalogue.json",
    ROOT / "data" / "species" / "catalogue.json",
    ROOT / "data" / "species.json",
)

CATALOGUE_CANDIDATE_MODULES = (
    "shared.species_catalogue",
    "features.species.catalogue",
    "features.species.feature",
)

DEMO_SPECIES_CATALOGUE = [
    {
        "id": "northern-white-rhino",
        "common_name": "Northern White Rhinoceros",
        "scientific_name": "Ceratotherium simum cottoni",
        "iucn_status": "Critically Endangered (Possibly Extinct in the Wild)",
        "surviving_founders": 2,
        "closest_surrogate": "Southern White Rhinoceros (Ceratotherium simum simum)",
        "reference_data_availability": {
            "level": "Partial",
            "genome_assembly": "Surrogate reference assembly available; founder whole-genome panel limited",
            "note": "Demo metadata only; verify against authoritative RefSeq/IUCN releases before analysis.",
        },
        "climate_vulnerability": "Elevated thermal & drought stress across savanna corridors (+2.5 C scenario)",
        "documented_concerns": [
            "Extreme genetic bottleneck (2 surviving non-reproducing females, banked cell lines from ~12 founders).",
            "High inbreeding risk and loss of adaptive immune diversity (MHC loci).",
            "Cross-subspecies surrogate gestation and embryo-transfer uncertainty.",
        ],
        "evidence_gaps": [
            "Incomplete haplotype-resolved reference for historical founder alleles.",
            "Limited empirical survival rates under +2.5 C savanna heat extremes.",
        ],
        "literature_query": "Ceratotherium simum genetic rescue",
        "sample_fasta_file": "data/genomics/target_locus.fasta",
    },
    {
        "id": "vaquita",
        "common_name": "Vaquita",
        "scientific_name": "Phocoena sinus",
        "iucn_status": "Critically Endangered (~10 individuals)",
        "surviving_founders": 10,
        "closest_surrogate": "Harbour Porpoise (Phocoena phocoena)",
        "reference_data_availability": {
            "level": "Available (Reference Genome)",
            "genome_assembly": "Chromosome-level reference genome published; longitudinal pedigree incomplete",
            "note": "Demo metadata only; verify against NCBI Assembly & IUCN Red List records.",
        },
        "climate_vulnerability": "Moderate coastal warming sensitivity in Upper Gulf of California",
        "documented_concerns": [
            "Severe population bottleneck (<12 individuals) with acute demographic stochasticity.",
            "Bycatch mortality remains the primary non-genetic extinction driver.",
            "Deleterious recessive load purging vs. inbreeding depression balance.",
        ],
        "evidence_gaps": [
            "Lack of captive breeding protocols for Phocoena sinus.",
            "Limited functional annotation of adaptive fitness loci.",
        ],
        "literature_query": "Phocoena sinus vaquita genomics",
        "sample_fasta_file": "data/genomics/surrogate_locus.fasta",
    },
    {
        "id": "great-indian-bustard",
        "common_name": "Great Indian Bustard",
        "scientific_name": "Ardeotis nigriceps",
        "iucn_status": "Critically Endangered (<150 individuals)",
        "surviving_founders": 12,
        "closest_surrogate": "Kori Bustard (Ardeotis kori)",
        "reference_data_availability": {
            "level": "Scarce",
            "genome_assembly": "Draft/fragmented markers; limited whole-genome conservation panel",
            "note": "Demo metadata only; check Wildlife Institute of India / NCBI updates.",
        },
        "climate_vulnerability": "High arid grassland heat-stress and habitat fragmentation risk",
        "documented_concerns": [
            "Fragmented breeding subpopulations in Thar desert grasslands.",
            "Low effective population size and power-line collision mortality.",
            "Loss of grassland carrying capacity under warming projections.",
        ],
        "evidence_gaps": [
            "Sparse chromosome-level annotation for immune and thermal-stress genes.",
            "Unverified captive-to-wild survival coupling parameters.",
        ],
        "literature_query": "Ardeotis nigriceps conservation genetics",
        "sample_fasta_file": "data/genomics/target_locus.fasta",
    },
    {
        "id": "thylacine-demo",
        "common_name": "Thylacine (De-extinction Benchmark)",
        "scientific_name": "Thylacinus cynocephalus",
        "iucn_status": "Extinct (1936)",
        "surviving_founders": 12,
        "closest_surrogate": "Fat-tailed Dunnart (Sminthopsis crassicaudata)",
        "reference_data_availability": {
            "level": "Partial (Museum DNA)",
            "genome_assembly": "Ancient museum assemblies exist; fragmented coverage & post-mortem damage",
            "note": "Demo metadata only; ancient DNA exhibits C->T deamination artifacts.",
        },
        "climate_vulnerability": "Uncertain historical niche shift under modern Tasmanian warming",
        "documented_concerns": [
            "Ancient DNA fragmentation and cytosine deamination errors in museum specimens.",
            "Large evolutionary divergence (~25-40 Myr) from closest living marsupial surrogate.",
            "Multiplex editing scale beyond current verified experimental protocols.",
        ],
        "evidence_gaps": [
            "No complete functional epigenomic or developmental compatibility map.",
            "Unknown ecological trophic impact upon reintroduction.",
        ],
        "literature_query": "Thylacinus cynocephalus genome",
        "sample_fasta_file": "data/genomics/target_locus.fasta",
    },
]


def _normalize_entry(raw: dict, source_label: str, is_demo: bool) -> dict:
    """Normalize external or demo species records into one shared schema."""
    ref = raw.get("reference_data_availability")
    if isinstance(ref, str):
        ref = {"level": ref, "genome_assembly": ref, "note": source_label}
    elif not isinstance(ref, dict):
        ref = {
            "level": "Unknown",
            "genome_assembly": "Not specified in catalogue entry",
            "note": source_label,
        }
    return {
        "id": str(raw.get("id") or raw.get("slug") or raw.get("scientific_name") or "unknown"),
        "common_name": str(raw.get("common_name") or raw.get("name") or "Unnamed species"),
        "scientific_name": str(raw.get("scientific_name") or "Unknown taxon"),
        "iucn_status": str(raw.get("iucn_status") or raw.get("status") or "Unknown"),
        "surviving_founders": raw.get("surviving_founders", "unknown"),
        "closest_surrogate": str(raw.get("closest_surrogate") or raw.get("surrogate") or "Unknown"),
        "reference_data_availability": ref,
        "climate_vulnerability": str(raw.get("climate_vulnerability") or "Not documented"),
        "documented_concerns": list(raw.get("documented_concerns") or []),
        "evidence_gaps": list(raw.get("evidence_gaps") or []),
        "literature_query": str(
            raw.get("literature_query")
            or raw.get("scientific_name")
            or raw.get("common_name")
            or "conservation genomics"
        ),
        "sample_fasta_file": raw.get("sample_fasta_file"),
        "source_label": source_label,
        "is_demonstration_data": is_demo,
    }


def load_species_catalogue() -> dict:
    """Inspect existing repo catalogue first; fall back to temporary demo adapter."""
    for path in CATALOGUE_CANDIDATE_FILES:
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                items = data.get("species") if isinstance(data, dict) else data
                if isinstance(items, list) and items:
                    rel = path.relative_to(ROOT).as_posix()
                    return {
                        "source_mode": "repository-catalogue",
                        "source_path": rel,
                        "is_demonstration_data": False,
                        "notice": f"Loaded from repository species catalogue ({rel}).",
                        "species": [_normalize_entry(x, f"repo:{rel}", False) for x in items],
                    }
            except Exception:
                pass

    for mod_name in CATALOGUE_CANDIDATE_MODULES:
        try:
            mod = importlib.import_module(mod_name)
            items = None
            if hasattr(mod, "list_species"):
                items = mod.list_species()
            elif hasattr(mod, "SPECIES_CATALOGUE"):
                items = mod.SPECIES_CATALOGUE
            if isinstance(items, list) and items:
                return {
                    "source_mode": "repository-module",
                    "source_path": mod_name,
                    "is_demonstration_data": False,
                    "notice": f"Loaded from repository module ({mod_name}).",
                    "species": [_normalize_entry(x, f"module:{mod_name}", False) for x in items],
                }
        except Exception:
            continue

    return {
        "source_mode": "temporary-demo-adapter",
        "source_path": "features/inspector/species_adapter.py",
        "is_demonstration_data": True,
        "notice": (
            "TEMPORARY DEMONSTRATION ADAPTER: No shared species catalogue file was found in the "
            "repository yet. Displaying explicitly labelled demonstration profiles."
        ),
        "species": [
            _normalize_entry(x, "temporary-demo-adapter", True)
            for x in DEMO_SPECIES_CATALOGUE
        ],
    }


def get_species(species_id: str | None) -> dict:
    """Return the requested species record or the first catalogue entry."""
    cat = load_species_catalogue()
    items = cat["species"]
    if species_id:
        for item in items:
            if item["id"] == species_id:
                return item
    return items[0]
