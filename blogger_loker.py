from __future__ import annotations

"""
Blog lowongan berbasis Blogger (lokerbumn45.com, lokerpusat.com), lewat
feed JSON resmi Blogger -- jalur sindikasi yang memang disediakan Blogger
untuk dibaca program (sama seperti RSS):

    https://{blog}/feeds/posts/default?alt=json&max-results=150&start-index=1

Satu postingan = satu pengumuman lowongan (biasanya satu perusahaan, bisa
beberapa posisi). Judul postingan dipakai apa adanya ("PT Perkebunan
Nusantara IV November 2026"), perusahaan diambil dari judul tanpa bulan/tahun,
isi postingan masuk ke deskripsi, dan link selalu ke postingan aslinya.

Hanya postingan BATAS_HARI terakhir yang diambil, karena pengumuman lama
biasanya sudah tutup.
"""

import re
from datetime import date, datetime, timedelta
from html import unescape

import requests

UA = {"User-Agent": "JobFinderBot/1.0 (+lowongan untuk komunitas pencari kerja)"}
BATAS_HARI = 45
_BULAN = (r"(januari|februari|maret|april|mei|juni|juli|agustus|september|"
          r"oktober|november|desember|january|february|march|may|june|july|"
          r"august|october|december)")


def _teks(html: str | None, maks: int = 8000) -> str | None:
    if not html:
        return None
    from bs4 import BeautifulSoup
    t = BeautifulSoup(unescape(html), "html.parser").get_text("\n", strip=True)
    return re.sub(r"\n{3,}", "\n\n", t).strip()[:maks] or None


def _perusahaan(judul: str) -> str:
    nama = re.sub(r"\s*(lowongan( kerja)?|loker|rekrutmen)\s+", " ", judul, flags=re.I)
    nama = re.sub(r"\s+" + _BULAN + r"(\s+\d{4})?\s*$", "", nama.strip(), flags=re.I)
    nama = re.sub(r"\s+\d{4}\s*$", "", nama)
    return nama.strip(" -–|") or judul


def _lokasi(isi: str | None) -> str | None:
    m = re.search(r"(penempatan|lokasi( kerja)?|domisili)\s*:?\s*([^\n]{3,60})", isi or "", re.I)
    return m.group(3).strip(" .:-") if m else None


def ambil_feed(host: str, limit: int = 2000) -> list[dict]:
    batas = date.today() - timedelta(days=BATAS_HARI)
    hasil, mulai = [], 1
    while len(hasil) < limit:
        r = requests.get(f"https://{host}/feeds/posts/default",
                         params={"alt": "json", "max-results": 150, "start-index": mulai},
                         headers=UA, timeout=30)
        r.raise_for_status()
        entri = (r.json().get("feed") or {}).get("entry") or []
        if not entri:
            break
        terlalu_lama = False
        for e in entri:
            terbit = ((e.get("published") or {}).get("$t") or "")[:10]
            try:
                if terbit and datetime.fromisoformat(terbit).date() < batas:
                    terlalu_lama = True
                    continue
            except ValueError:
                pass
            link = next((l.get("href") for l in e.get("link") or []
                         if l.get("rel") == "alternate"), None)
            judul = unescape((e.get("title") or {}).get("$t") or "").strip()
            if not link or not judul:
                continue
            label = [c.get("term") for c in e.get("category") or [] if c.get("term")]
            isi = _teks((e.get("content") or e.get("summary") or {}).get("$t"))
            hasil.append({
                "job_id": (e.get("id") or {}).get("$t", link).rsplit("-", 1)[-1],
                "title": judul,
                "company": _perusahaan(judul),
                "url": link,
                "location": _lokasi(isi),
                "description": (f"Label: {', '.join(label)}\n\n" if label else "")
                               + (isi or "") or None,
                "job_function": ", ".join(label) or None,
                "date_posted": terbit or None,
                "company_logo": (e.get("media$thumbnail") or {}).get("url"),
            })
        # Feed urut terbaru dulu: kalau sudah ketemu yang terlalu lama, berhenti.
        if terlalu_lama or len(entri) < 150:
            break
        mulai += len(entri)
    return hasil[:limit]


if __name__ == "__main__":
    import sys
    for host in sys.argv[1:] or ["www.lokerbumn45.com", "www.lokerpusat.com"]:
        jobs = ambil_feed(host)
        print(f"\n{host}: {len(jobs)} postingan {BATAS_HARI} hari terakhir")
        for j in jobs[:8]:
            print(" ", j["date_posted"], "|", j["company"], "|", j["title"], "|", j["url"])
