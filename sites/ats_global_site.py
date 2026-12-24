from __future__ import annotations

"""Pendaftaran Greenhouse/Lever/Ashby/Workable lintas perusahaan (ats_global.py)
dan Hacker News "Who is hiring?" (hackernews_jobs.py).

Semua hanya mengambil lowongan di Indonesia atau remote tanpa batasan
negara lain. Pasang di akhir sites/companies.py:

    from .ats_global_site import register_ats_global  # noqa: E402
    register_ats_global()
"""

from .registry import SiteSpec, register

_ATS = {
    "greenhouse": ("Greenhouse (startup & remote)", "https://www.greenhouse.com"),
    "lever": ("Lever (startup & remote)", "https://www.lever.co"),
    "ashby": ("Ashby (startup & remote)", "https://www.ashbyhq.com"),
    "workable": ("Workable (startup & remote)", "https://www.workable.com"),
}


def register_ats_global() -> None:
    from ats_global import cari
    from hackernews_jobs import search_hackernews

    for ats, (label, url) in _ATS.items():
        def fetch(query: str, limit: int, _ats=ats) -> list[dict]:
            return cari(_ats, query=query, limit=limit)

        register(SiteSpec(
            name=ats, label=label, company="Berbagai perusahaan",
            fetch=fetch, industry="Various (ATS publik)", company_url=url,
            enrich=False, verified=True, tags={"aggregator", "remote", "global"},
            notes="API lowongan publik resmi ATS, daftar perusahaan di "
                  "ats_perusahaan.json (hasil cek_ats.py). Hanya Indonesia/remote.",
        ))

    def fetch_hn(query: str, limit: int) -> list[dict]:
        return search_hackernews(query=query, limit=limit)

    register(SiteSpec(
        name="hackernews", label="Hacker News (Who is hiring)",
        company="Berbagai perusahaan", fetch=fetch_hn,
        industry="Tech startups (Y Combinator / Hacker News)",
        company_url="https://news.ycombinator.com",
        enrich=False, verified=True, tags={"aggregator", "remote", "global"},
        notes="Thread bulanan 'Ask HN: Who is hiring?' lewat API resmi HN. "
              "Hanya remote tanpa batasan negara lain atau Indonesia.",
    ))
