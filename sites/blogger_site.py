from __future__ import annotations

"""Blog lowongan Blogger lewat feed JSON resmi (blogger_loker.py).

Pasang di akhir sites/companies.py:

    from .blogger_site import register_blogger  # noqa: E402
    register_blogger()
"""

from .registry import SiteSpec, register

BLOG = [
    ("lokerbumn45", "Loker BUMN 45", "www.lokerbumn45.com"),
    ("lokerpusat", "Loker Pusat", "www.lokerpusat.com"),
]


def register_blogger() -> None:
    from blogger_loker import ambil_feed

    for nama, label, host in BLOG:
        def fetch(query: str, limit: int, _host=host) -> list[dict]:
            jobs = ambil_feed(_host, limit=limit)
            q = (query or "").strip().lower()
            if q and q not in {"semua", "all", "*"}:
                jobs = [j for j in jobs if q in f"{j['title']} {j['description'] or ''}".lower()]
            return jobs

        register(SiteSpec(
            name=nama, label=label, company="Berbagai perusahaan", fetch=fetch,
            company_url=f"https://{host}", enrich=False, verified=False,
            tags={"aggregator", "id", "bumn"},
            notes="Blogger: feed JSON /feeds/posts/default?alt=json, "
                  "postingan 45 hari terakhir, link ke postingan asli.",
        ))
