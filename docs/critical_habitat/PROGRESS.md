CONTRACT v1 read: yes
My paths: features/critical_habitat/, tests/critical_habitat/, docs/critical_habitat/, data/critical_habitat/
run(payload) -> dict with metrics/tables/charts/citations/assumptions/limitations/gates: yes
Seeded from payload["seed"] only: yes
Gates molecular-comparison and crispr-design-specificity reported open: yes

The lead can register the panel by inserting this entry inside FEATURES in server.py and restarting the server.

```python
"critical_habitat": {"label": "Critical Habitat Detector", "blurb": "Wildlife Connectivity & Fragmentation Analysis"},
```

The preview registers the same entry in memory. See [the walkthrough](EXPLAIN.md) for verification and scope.
