from __future__ import annotations

"""
Lowongan dari thread bulanan "Ask HN: Who is hiring?" di Hacker News (milik
Y Combinator), lewat API resmi HN yang gratis dan tanpa login:

    https://hacker-news.firebaseio.com/v0/user/whoishiring.json   -> daftar thread
    https://hacker-news.firebaseio.com/v0/item/{id}.json          -> thread / komentar

Setiap komentar tingkat atas di thread itu = satu lowongan, dengan baris
pertama biasanya "Perusahaan | Posisi | Lokasi | REMOTE | ...". Hanya yang
bisa dilamar dari Indonesia yang diambil (lokasi Indonesia, atau remote tanpa
batasan negara/region lain) -- aturan yang sama dengan ats_global.py.

Formatnya bebas (ditulis manusia), jadi judul dan perusahaan diambil sebaik
mungkin dari baris pertama; teks lengkap komentar masuk ke deskripsi.
"""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape

import requests

from ats_global import cocok_lokasi

API = "https://hacker-news.firebaseio.com/v0"
UA = {"User-Agent": "JobFinderBot/1.0 (+lowongan untuk komunitas pencari kerja)"}
PARALEL = 12

_KATA_POSISI = re.compile(
    r"\b(engineer|developer|designer|manager|scientist|analyst|lead|head|"
    r"director|architect|devops|sre|researcher|marketing|sales|product|"
    r"writer|recruiter|support|intern|full[- ]?stack|front[- ]?end|"
    r"back[- ]?end|mobile|ios|android|data|ml|ai|security|qa|ops)\b", re.I)
_LOKASI = re.compile(r"\b(remote|onsite|on-site|hybrid|anywhere|worldwide|"
                     r"global|asia|apac|indonesia|jakarta|bali)\b", re.I)


def _get(path: str):
    r = requests.get(f"{API}/{path}.json", headers=UA, timeout=20)
    r.raise_for_status()
    return r.json()


def _thread_terbaru() -> dict | None:
    for sid in (_get("user/whoishiring") or {}).get("submitted", [])[:12]:
        item = _get(f"item/{sid}") or {}
        if (item.get("title") or "").lower().startswith("ask hn: who is hiring"):
            return item
    return None


def _bersih(html: str) -> str:
    teks = unescape(re.sub(r"<p>", "\n\n", html or ""))
    teks = re.sub(r"<a [^>]*href=\"([^\"]+)\"[^>]*>.*?</a>", r"\1", teks)
    teks = re.sub(r"<[^>]+>", "", teks)
    return re.sub(r"\n{3,}", "\n\n", teks).strip()


_URL = re.compile(r"^(https?://|www\.)|\.(com|io|ai|tech|dev|co|org|net|app|xyz)(/|$)", re.I)


def _urai(teks: str) -> dict:
    baris1 = teks.split("\n", 1)[0].strip()
    # Pemisah yang dipakai orang: | – — atau " - ".
    bagian = [b.strip(" []") for b in re.split(r"\s*[|–—]\s*|\s+-\s+", baris1) if b.strip(" []")]
    perusahaan = bagian[0] if bagian else None
    if perusahaan:
        perusahaan = re.sub(r"\s*\(.*?\)\s*$", "", perusahaan)[:120] or None
    sisa = [b for b in bagian[1:] if not _URL.search(b)]
    posisi = next((b for b in sisa if _KATA_POSISI.search(b) and not _LOKASI.search(b)), None)
    lokasi = "; ".join(b for b in sisa if _LOKASI.search(b) and b != posisi) or None
    if not posisi:
        # Baris pertama tidak menyebut posisi (mis. "FUTO | futo.tech | REMOTE"):
        # cari di baris-baris berikutnya, kalau tidak ada pakai judul umum.
        for baris in teks.split("\n")[1:8]:
            b = baris.strip(" -•*")
            if 3 < len(b) < 90 and _KATA_POSISI.search(b) and not _URL.search(b):
                posisi = b
                break
    judul = posisi or f"Lowongan di {perusahaan or 'startup'}"
    return {"company": perusahaan, "title": judul[:200], "location": lokasi,
            "first_line": baris1}


def search_hackernews(query: str | None = None, limit: int = 2000) -> list[dict]:
    thread = _thread_terbaru()
    if not thread:
        raise RuntimeError("thread 'Who is hiring?' terbaru tidak ditemukan")

    def ambil(kid):
        try:
            return _get(f"item/{kid}")
        except Exception:  # noqa: BLE001
            return None

    with ThreadPoolExecutor(PARALEL) as ex:
        komentar = list(ex.map(ambil, thread.get("kids") or []))

    q = (query or "").strip().lower()
    q = "" if q in {"", "semua", "all", "*"} else q
    hasil = []
    for c in komentar:
        if not c or c.get("deleted") or c.get("dead") or not c.get("text"):
            continue
        teks = _bersih(c["text"])
        info = _urai(teks)
        # Lokasi dicek dari baris pertama (tempat orang menulis REMOTE/ONSITE).
        if not cocok_lokasi(info["first_line"]):
            continue
        if q and q not in teks.lower():
            continue
        hasil.append({
            "job_id": str(c["id"]),
            "title": info["title"],
            "company": info["company"] or "Tidak disebutkan",
            "url": f"https://news.ycombinator.com/item?id={c['id']}",
            "location": info["location"] or "Remote",
            "is_remote": True,
            "description": ("Sumber: Hacker News \"" + (thread.get("title") or "Who is hiring?")
                            + "\"\n\n" + teks)[:8000],
            "date_posted": datetime.fromtimestamp(c.get("time", 0), tz=timezone.utc)
                                   .date().isoformat() if c.get("time") else None,
        })
        if len(hasil) >= limit:
            break
    return hasil


if __name__ == "__main__":
    jobs = search_hackernews()
    for j in jobs[:15]:
        print(j["company"], "|", j["title"], "|", j["location"])
    print(len(jobs), "lowongan remote/Indonesia")
