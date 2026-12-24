from __future__ import annotations

"""Pendaftaran toploker.com (logika scraping ada di toploker.py)."""

from .registry import SiteSpec, register


def register_toploker() -> None:
    from toploker import toploker_to_records, search_toploker

    def fetch(query: str, limit: int) -> list[dict]:
        jobs = search_toploker(query=query, limit=limit)
        records = toploker_to_records(
            jobs, search_term=query, search_location=None,
            requested_by_chat_id="")

        keluar = []
        for r in records:
            item = {
                "title": r["title"], "url": r["job_url"], "job_id": r["job_id"],
                "location": r["location"], "company": r["company"],
                "job_type": r["job_type"], "description": r["description"],
                "date_posted": r["date_posted"], "is_remote": r["is_remote"],
                "job_function": r["job_function"],
            }
            for kolom in ("employment_type", "work_arrangement", "raw_salary",
                          "company_logo", "min_amount", "max_amount",
                          "currency", "interval"):
                if r.get(kolom) is not None:
                    item[kolom] = r[kolom]
            keluar.append(item)
        return keluar

    register(SiteSpec(
        name="toploker", label="TopLoker", company="Berbagai perusahaan",
        fetch=fetch,
        industry="Various (job aggregator)",
        company_url="https://toploker.com",
        enrich=False,
        verified=True, tags={"aggregator", "id"},
        notes="Situs baru (Next.js, Des 2026): /loker?halaman=N, ±12 kartu "
              "per halaman, ±1.069 halaman. Data diambil dari payload RSC "
              "(self.__next_f), bukan dari HTML kartu.",
    ))
