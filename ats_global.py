from __future__ import annotations

"""
Lowongan dari ATS yang punya API lowongan PUBLIK RESMI, lintas banyak
perusahaan, disaring hanya yang bisa dilamar dari Indonesia:
berlokasi di Indonesia, atau remote tanpa batasan negara/region lain.

  Greenhouse  https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true
  Lever       https://api.lever.co/v0/postings/{token}?mode=json
  Ashby       https://api.ashbyhq.com/posting-api/job-board/{token}
  Workable    https://apply.workable.com/api/v1/widget/accounts/{token}?details=true

Keempatnya memang disediakan ATS-nya untuk dibaca program (dipakai widget
karir di situs perusahaan), tanpa login dan tanpa API key.

Daftar perusahaan ada di ats_perusahaan.json, hasil cek_ats.py (yang menguji
setiap kandidat ke keempat ATS dan menyimpan yang benar-benar ada).
Perusahaan yang sudah punya scraper sendiri di bot (mis. GoTo lewat Lever
`GoToGroup`) TIDAK dimasukkan supaya tidak dobel.

Memakai `requests` polos dengan User-Agent jujur, bukan sites.base.http_get
(header browser di fungsi itu tidak perlu untuk API resmi).
"""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests

UA = {"User-Agent": "JobFinderBot/1.0 (+lowongan untuk komunitas pencari kerja)",
      "Accept": "application/json"}
DAFTAR = Path(__file__).with_name("ats_perusahaan.json")
PARALEL = 6

# ------------------------------------------------------------------ lokasi --
_INDONESIA = re.compile(
    r"\b(indonesia|jakarta|bandung|surabaya|bali|denpasar|yogyakarta|jogja|"
    r"medan|semarang|tangerang|bekasi|depok|bogor|makassar|batam|malang|"
    r"palembang|balikpapan|jabodetabek)\b", re.I)
_REMOTE = re.compile(r"\b(remote|anywhere|worldwide|work from home|wfh|distributed|"
                     r"fully[- ]remote)\b", re.I)
# Remote yang jelas MENCAKUP Indonesia.
_REGION_OK = re.compile(
    r"\b(worldwide|anywhere|global|globally|apac|asia|asia[- ]pacific|sea|"
    r"south[- ]?east asia|southeast asia|gmt\s*\+\s*7|utc\s*\+\s*7|wib|"
    r"international)\b", re.I)
# Remote yang DIBATASI ke negara/region lain.
_REGION_TOLAK = re.compile(
    r"\b(us|u\.s\.|usa|united states|america|americas|north america|canada|"
    r"latam|latin america|mexico|brazil|europe|european|eu|emea|uk|"
    r"united kingdom|england|ireland|germany|france|spain|portugal|"
    r"netherlands|poland|italy|sweden|switzerland|india|australia|"
    r"new zealand|japan|korea|china|israel|africa|nigeria|kenya|"
    r"singapore|malaysia|philippines|vietnam|thailand|london|new york|nyc|"
    r"san francisco|sf|bay area|seattle|boston|austin|chicago|los angeles|"
    r"berlin|paris|amsterdam|toronto|vancouver|sydney|melbourne|bangalore|"
    r"bengaluru|tokyo|"
    r"est|pst|cst|cet|bst)\b", re.I)


def cocok_lokasi(lokasi: str | None, is_remote: bool | None = None) -> bool:
    teks = (lokasi or "").strip()
    if _INDONESIA.search(teks):
        return True
    kata_remote = bool(_REMOTE.search(teks))
    if not (kata_remote or is_remote):
        return False
    if _REGION_OK.search(teks):
        return True
    sisa = _REMOTE.sub(" ", teks).strip(" ,;-()/|")
    if not kata_remote and sisa:
        # Remote hanya dari flag, tapi lokasinya kota/negara tertentu
        # ("London" + telecommuting) -> biasanya remote di negara itu saja.
        return False
    return not _REGION_TOLAK.search(sisa)


# ------------------------------------------------------------------ util --
def _teks(html: str | None, maks: int = 8000) -> str | None:
    if not html:
        return None
    from bs4 import BeautifulSoup
    from html import unescape
    t = BeautifulSoup(unescape(html), "html.parser").get_text("\n", strip=True)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t[:maks] or None


def _get(url: str, params: dict | None = None):
    r = requests.get(url, params=params, headers=UA, timeout=25)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def _tgl_ms(ms) -> str | None:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date().isoformat()
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------ per ATS --
def ambil_greenhouse(token: str, nama: str) -> list[dict] | None:
    data = _get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs",
                {"content": "true"})
    if data is None:
        return None
    hasil = []
    for j in data.get("jobs") or []:
        lok = (j.get("location") or {}).get("name")
        hasil.append({
            "job_id": f"{token}-{j.get('id')}", "title": j.get("title"),
            "company": nama, "url": j.get("absolute_url"), "location": lok,
            "is_remote": None,
            "job_function": ", ".join(d.get("name", "") for d in j.get("departments") or []) or None,
            "description": _teks(j.get("content")),
            "date_posted": (j.get("first_published") or j.get("updated_at") or "")[:10] or None,
        })
    return hasil


def ambil_lever(token: str, nama: str) -> list[dict] | None:
    data = _get(f"https://api.lever.co/v0/postings/{token}", {"mode": "json"})
    if data is None or not isinstance(data, list):
        return None
    hasil = []
    for j in data:
        c = j.get("categories") or {}
        lok = ", ".join(c.get("allLocations") or []) or c.get("location")
        deskripsi = _teks(j.get("description")) or j.get("descriptionPlain")
        bagian = [deskripsi or ""]
        for daftar in j.get("lists") or []:
            bagian.append(f"\n{daftar.get('text', '')}\n" + (_teks(daftar.get("content")) or ""))
        hasil.append({
            "job_id": f"{token}-{j.get('id')}", "title": j.get("text"),
            "company": nama, "url": j.get("hostedUrl") or j.get("applyUrl"),
            "location": lok,
            "is_remote": (j.get("workplaceType") == "remote") or None,
            "job_function": c.get("team") or c.get("department"),
            "job_type": c.get("commitment"),
            "description": "\n".join(b for b in bagian if b).strip()[:8000] or None,
            "date_posted": _tgl_ms(j.get("createdAt")),
        })
    return hasil


def ambil_ashby(token: str, nama: str) -> list[dict] | None:
    data = _get(f"https://api.ashbyhq.com/posting-api/job-board/{token}",
                {"includeCompensation": "true"})
    if data is None:
        return None
    hasil = []
    for j in data.get("jobs") or []:
        if j.get("isListed") is False:
            continue
        lokasi = [j.get("location")] + [
            (s.get("location") if isinstance(s, dict) else s)
            for s in j.get("secondaryLocations") or []]
        hasil.append({
            "job_id": f"{token}-{j.get('id')}", "title": j.get("title"),
            "company": nama, "url": j.get("jobUrl") or j.get("applyUrl"),
            "location": "; ".join(x for x in lokasi if x) or None,
            "is_remote": j.get("isRemote"),
            "job_function": j.get("department") or j.get("team"),
            "job_type": j.get("employmentType"),
            "description": _teks(j.get("descriptionHtml")),
            "date_posted": (j.get("publishedAt") or "")[:10] or None,
        })
    return hasil


def ambil_workable(token: str, nama: str) -> list[dict] | None:
    data = _get(f"https://apply.workable.com/api/v1/widget/accounts/{token}",
                {"details": "true"})
    if data is None:
        return None
    hasil = []
    for j in data.get("jobs") or []:
        lok = ", ".join(x for x in (j.get("city"), j.get("state"), j.get("country")) if x)
        semua = [lok] + [", ".join(x for x in (l.get("city"), l.get("country")) if x)
                         for l in j.get("locations") or []]
        hasil.append({
            "job_id": f"{token}-{j.get('shortcode') or j.get('code')}",
            "title": j.get("title"), "company": data.get("name") or nama,
            "url": j.get("url") or j.get("shortlink") or j.get("application_url"),
            "location": "; ".join(dict.fromkeys(x for x in semua if x)) or None,
            "is_remote": j.get("telecommuting"),
            "job_function": j.get("department") or j.get("function"),
            "job_type": j.get("employment_type"),
            "description": _teks(j.get("description")),
            "date_posted": (j.get("published_on") or j.get("created_at") or "")[:10] or None,
        })
    return hasil


AMBIL = {"greenhouse": ambil_greenhouse, "lever": ambil_lever,
         "ashby": ambil_ashby, "workable": ambil_workable}


def daftar_perusahaan(ats: str) -> dict[str, str]:
    try:
        return json.loads(DAFTAR.read_text()).get(ats, {})
    except FileNotFoundError:
        return {}


def cari(ats: str, query: str | None = None, limit: int = 20000) -> list[dict]:
    """Semua lowongan Indonesia/remote dari perusahaan di daftar untuk ATS ini."""
    perusahaan = daftar_perusahaan(ats)
    if not perusahaan:
        raise RuntimeError(f"ats_perusahaan.json belum berisi perusahaan {ats} "
                           "(jalankan python cek_ats.py)")
    fungsi = AMBIL[ats]

    def satu(item):
        token, nama = item
        try:
            return fungsi(token, nama) or []
        except Exception:  # noqa: BLE001 -- satu perusahaan gagal, lanjut
            return []

    q = (query or "").strip().lower()
    q = "" if q in {"", "semua", "all", "*"} else q
    hasil = []
    with ThreadPoolExecutor(PARALEL) as ex:
        for jobs in ex.map(satu, perusahaan.items()):
            for j in jobs:
                if not j.get("title") or not j.get("url"):
                    continue
                if not cocok_lokasi(j.get("location"), j.get("is_remote")):
                    continue
                if q and q not in f"{j['title']} {j['company']}".lower():
                    continue
                lok = j.get("location") or ""
                if _INDONESIA.search(lok):
                    # "Singapore; Jakarta" -> "Jakarta", supaya kota/region
                    # di Jobly terbaca Indonesia.
                    indo = [b.strip() for b in re.split(r"[;|]", lok) if _INDONESIA.search(b)]
                    j["location"] = "; ".join(indo) or lok
                else:
                    j["is_remote"] = True
                    j["location"] = lok or "Remote"
                hasil.append(j)
    return hasil[:limit]
