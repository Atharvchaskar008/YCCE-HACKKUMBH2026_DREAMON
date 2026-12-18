"""Module 3: Europe PMC Scientific Evidence client.

Queries the public Europe PMC REST API server-side and returns verified
publication metadata (title, authors, year, source_url). Never fabricates
publications or citations when offline or unavailable.
"""
import json
import urllib.error
import urllib.parse
import urllib.request


EUROPE_PMC_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def search_europe_pmc(query: str, limit: int = 5) -> dict:
    """Search Europe PMC public API for real publications. Never fabricates results."""
    q = str(query or "").strip()
    if not q:
        raise ValueError("Evidence search query cannot be empty.")

    limit = max(1, min(10, int(limit or 5)))
    params = urllib.parse.urlencode({
        "query": q,
        "format": "json",
        "resultType": "lite",
        "pageSize": limit,
        "sort": "CITED desc",
    })
    url = f"{EUROPE_PMC_URL}?{params}"
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "DREAMON-HackKumbh2026/1.0"},
    )

    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
        return {
            "status": "unavailable",
            "query": q,
            "hit_count": 0,
            "articles": [],
            "message": (
                f"Live Europe PMC API unavailable ({type(exc).__name__}). "
                "Zero citations fabricated."
            ),
        }

    raw_results = ((data.get("resultList") or {}).get("result")) or []
    articles = []
    for item in raw_results[:limit]:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        pmid = item.get("pmid")
        pmcid = item.get("pmcid")
        doi = item.get("doi")
        source = item.get("source") or "MED"
        ext_id = item.get("id") or pmid or pmcid

        if pmcid:
            source_url = f"https://europepmc.org/article/PMC/{pmcid}"
        elif pmid:
            source_url = f"https://europepmc.org/article/MED/{pmid}"
        elif ext_id:
            source_url = f"https://europepmc.org/article/{source}/{ext_id}"
        elif doi:
            source_url = f"https://doi.org/{doi}"
        else:
            continue

        articles.append({
            "title": title.rstrip("."),
            "authors": (item.get("authorString") or "Authors not listed").strip(),
            "year": str(item.get("pubYear") or "unknown"),
            "journal": (item.get("journalTitle") or "Journal not listed").strip(),
            "pmid": str(pmid) if pmid else "",
            "pmcid": str(pmcid) if pmcid else "",
            "doi": str(doi) if doi else "",
            "source_url": source_url,
        })

    return {
        "status": "ok",
        "query": q,
        "hit_count": int(data.get("hitCount") or len(articles)),
        "articles": articles,
        "message": (
            f"Retrieved {len(articles)} publication(s) from Europe PMC."
            if articles
            else "No matching publications returned by Europe PMC for this query."
        ),
    }
