from __future__ import annotations

"""
Scraper untuk toploker.com -- versi situs baru (Next.js, Desember 2026).

Situs lama (/rekomendasi/daftar + kartu "div.card.shadoww" + link
/lowongan/{tanggal}!{judul}!di!{perusahaan}) sudah tidak ada. Sekarang:

  Daftar   : https://toploker.com/loker?halaman=N   (N = 1, 2, ... ~1.069)
             ±12 kartu per halaman. robots.txt mengizinkan; yang dilarang
             hanya /api/, /akun, /cari/, dan parameter pilih/urut/kelompok,
             jadi parameter itu TIDAK dipakai di sini.
  Lowongan : https://toploker.com/loker/{slug}

Data kartu tidak ada di HTML biasa, tapi di payload React Server Components
(`self.__next_f.push([1, "..."])`). Tiap kartu berbentuk:

    ["$","$L98","18290",{"slug":"karyawan-dealer-marketing", ... children ...}]

dan memuat objek analitik yang rapi:

    "jobId":18290,"item":{"item_id":"18290","item_name":"Karyawan Dealer / Marketing",
      "item_brand":"CV Valmar Rezeki Motor","item_category":"Pemasaran",
      "item_category2":"Staf Pemasaran","item_category3":"Full Time",
      "item_category4":"Onsite","item_variant":"Sigi, SULAWESI TENGAH"}

ditambah teks gaji (`tl-job__salary`), waktu (`tl-job__time`, mis.
"Diposting kemarin") dan logo perusahaan. Judul di sini LENGKAP (masalah judul
terpotong di situs lama sudah tidak ada). `job_id` = id numerik TopLoker.

Halaman lowongan tidak dibuka satu per satu (±12.000 lowongan); sama seperti
versi lama, deskripsi tidak diambil.
"""

import json
import re
import time
from datetime import date, timedelta

from categorize import classify_job

BASE_URL = "https://toploker.com"
LIST_URL = f"{BASE_URL}/loker"
MAKS_HALAMAN = 1500
JEDA = 0.3  # detik antar halaman, supaya sopan

ALL_KEYWORDS = {"all", "semua", "*", ""}

_PUSH = re.compile(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', re.S)
_AWAL_KARTU = re.compile(r'(?=\["\$","\$L\w+","\d+",\{"slug":")')
_KARTU = re.compile(r'\["\$","\$L\w+","(\d+)",\{"slug":"([^"]+)"')
_ITEM = re.compile(r'"jobId":(\d+),"item":(\{[^{}]*\})')


def _is_browse_all(query: str | None) -> bool:
    return not query or query.strip().lower() in ALL_KEYWORDS


def _payload(html: str) -> str:
    """Gabungkan semua potongan payload RSC jadi satu teks."""
    bagian = []
    for mentah in _PUSH.findall(html):
        try:
            bagian.append(json.loads('"' + mentah + '"'))
        except ValueError:
            continue
    return "".join(bagian)


def _ambil(seg: str, kelas: str) -> str | None:
    m = re.search(r'"className":"' + kelas + r'[^"]*","children":"([^"]*)"', seg)
    return m.group(1).strip() if m else None


def _rapikan_lokasi(teks: str | None) -> str | None:
    """'Sigi, SULAWESI TENGAH' -> 'Sigi, Sulawesi Tengah' (DKI/DI tetap)."""
    if not teks:
        return None
    hasil = []
    for bagian in teks.split(","):
        b = bagian.strip()
        if b.isupper():
            b = " ".join(w if w in {"DKI", "DI", "DIY"} else w.capitalize()
                         for w in b.split())
        hasil.append(b)
    return ", ".join(x for x in hasil if x)


def _tanggal(teks: str | None) -> str | None:
    """'Diposting hari ini' / 'Diperbarui kemarin' / '3 hari lalu' -> ISO."""
    if not teks:
        return None
    t = teks.lower()
    hari = None
    if "hari ini" in t or "jam" in t or "menit" in t:
        hari = 0
    elif "kemarin" in t:
        hari = 1
    else:
        m = re.search(r"(\d+)\s*(hari|minggu|bulan)", t)
        if m:
            hari = int(m.group(1)) * {"hari": 1, "minggu": 7, "bulan": 30}[m.group(2)]
    return (date.today() - timedelta(days=hari)).isoformat() if hari is not None else None


def _angka(teks: str, satuan: str | None) -> float | None:
    teks = teks.strip()
    if satuan:  # "3,5 jt" -> 3.5 juta
        try:
            nilai = float(teks.replace(".", "").replace(",", "."))
        except ValueError:
            return None
        return nilai * (1_000_000 if satuan.startswith("j") else 1_000)
    digit = re.sub(r"[^\d]", "", teks)
    return float(digit) if digit else None


def _gaji(teks: str | None) -> dict:
    """Best-effort: 'Rp3–5 jt/bulan', 'Rp 4.500.000 - Rp 6.000.000'."""
    kosong = {"min_amount": None, "max_amount": None, "currency": None, "interval": None}
    if not teks or "rahasia" in teks.lower() or not re.search(r"\d", teks):
        return kosong
    pola = re.findall(r"(\d[\d.,]*)\s*(jt|juta|rb|ribu|k)?", teks.lower())
    if not pola:
        return kosong
    satuan_akhir = next((s for _, s in reversed(pola) if s), None)
    nilai = [_angka(n, s or satuan_akhir) for n, s in pola]
    nilai = [v for v in nilai if v]
    if not nilai:
        return kosong
    interval = "monthly"
    tl = teks.lower()
    if "tahun" in tl:
        interval = "yearly"
    elif "hari" in tl:
        interval = "daily"
    elif "jam" in tl:
        interval = "hourly"
    return {"min_amount": min(nilai), "max_amount": max(nilai),
            "currency": "IDR", "interval": interval}


def _urai_halaman(html: str) -> list[dict]:
    p = _payload(html)
    item_per_id = {}
    for jid, mentah in _ITEM.findall(p):
        try:
            item_per_id[jid] = json.loads(mentah)
        except ValueError:
            continue

    jobs = []
    for seg in _AWAL_KARTU.split(p):
        m = _KARTU.match(seg)
        if not m:
            continue
        jid, slug = m.groups()
        item = item_per_id.get(jid, {})
        judul = item.get("item_name") or _ambil(seg, "tl-item__title")
        if not judul:
            m_judul = re.search(r'"data-item-id":' + jid + r'[^}]*"children":"([^"]+)"', seg)
            judul = m_judul.group(1) if m_judul else None
        if not judul:
            continue
        logo = re.search(r'"src":"(https://[^"]+/perusahaan/[^"]+)"', seg)
        jobs.append({
            "id": jid,
            "slug": slug,
            "title": judul.strip(),
            "company": item.get("item_brand") or _ambil(seg, "tl-job__co"),
            "location": _rapikan_lokasi(item.get("item_variant")),
            "bidang": item.get("item_category"),
            "posisi": item.get("item_category2"),
            "job_type": item.get("item_category3"),
            "work_arrangement_raw": item.get("item_category4"),
            "salary_text": _ambil(seg, "tl-job__salary"),
            "date_text": _ambil(seg, "tl-job__time"),
            "logo": logo.group(1) if logo else None,
            "closed": '"closed":true' in seg,
        })
    return jobs


def search_toploker(query: str, limit: int = 100) -> list[dict]:
    from sites.base import http_get

    keyword = "" if _is_browse_all(query) else query.strip().lower()
    jobs: list[dict] = []
    seen: set[str] = set()

    for n in range(1, MAKS_HALAMAN + 1):
        if len(jobs) >= limit:
            break
        url = LIST_URL if n == 1 else f"{LIST_URL}?halaman={n}"
        try:
            html = http_get(url, retries=2, timeout=30).text
        except Exception as e:  # noqa: BLE001
            if n == 1:
                raise RuntimeError(f"halaman daftar gagal dibuka: {e}") from e
            break

        kartu = _urai_halaman(html)
        if n == 1 and not kartu:
            raise RuntimeError("halaman daftar terbuka tapi tidak ada kartu lowongan "
                               "(tampilan situs mungkin berubah lagi)")
        baru = 0
        for job in kartu:
            if job["id"] in seen or job["closed"]:
                continue
            seen.add(job["id"])
            baru += 1
            if keyword and keyword not in f"{job['title']} {job['company'] or ''}".lower():
                continue
            jobs.append(job)
            if len(jobs) >= limit:
                break
        # Halaman tanpa lowongan baru = sudah lewat halaman terakhir (yang
        # tersisa hanya kartu unggulan yang tampil di setiap halaman).
        if baru == 0:
            break
        time.sleep(JEDA)

    return jobs[:limit]


def toploker_to_records(
    jobs: list[dict],
    search_term: str,
    search_location: str | None,
    requested_by_chat_id: str,
) -> list[dict]:
    from categorize import classify_employment_type, classify_work_arrangement

    records = []
    for job in jobs:
        title = job.get("title")
        if not title or not job.get("id"):
            continue
        url = f"{BASE_URL}/loker/{job['slug']}"
        location = job.get("location") or "Indonesia"
        job_type = job.get("job_type")
        gaji = _gaji(job.get("salary_text"))

        bits = [b for b in (
            f"Bidang: {job['bidang']}" if job.get("bidang") else None,
            f"Posisi: {job['posisi']}" if job.get("posisi") else None,
            job.get("date_text"),
        ) if b]

        records.append({
            "job_id": f"tl-{job['id']}",
            "site": "toploker",
            "job_url": url,
            "job_url_direct": url,
            "title": title,
            "company": job.get("company") or "Tidak disebutkan",
            "location": location,
            "date_posted": _tanggal(job.get("date_text")),
            "job_type": job_type,
            "interval": gaji["interval"],
            "min_amount": gaji["min_amount"],
            "max_amount": gaji["max_amount"],
            "currency": gaji["currency"],
            "is_remote": (job.get("work_arrangement_raw") or "").lower() == "remote" or None,
            "job_function": job.get("bidang"),
            "description": " | ".join(bits) or None,
            "company_url": BASE_URL,
            "company_logo": job.get("logo"),
            "company_addresses": location,
            "raw_salary": job.get("salary_text"),
            "category": classify_job(title, search_term),
            "work_arrangement": classify_work_arrangement(
                job.get("work_arrangement_raw"), title, job_type, location),
            "employment_type": classify_employment_type(job_type, title),
            "search_term": search_term or "scrapeall",
            "search_location": search_location or location,
            "requested_by_chat_id": str(requested_by_chat_id),
        })
    return records


if __name__ == "__main__":
    import sys
    hasil = search_toploker("semua", limit=int(sys.argv[1]) if len(sys.argv) > 1 else 24)
    for r in toploker_to_records(hasil, "semua", None, "")[:10]:
        print(r["job_id"], "|", r["title"], "|", r["company"], "|", r["location"],
              "|", r["employment_type"], r["work_arrangement"], "|", r["date_posted"])
    print(len(hasil), "lowongan")
