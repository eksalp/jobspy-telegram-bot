from __future__ import annotations

"""
Uji daftar kandidat perusahaan ke Greenhouse, Lever, Ashby, dan Workable,
lalu simpan yang benar-benar ada ke ats_perusahaan.json (dipakai ats_global.py).

    python cek_ats.py

Setiap kandidat dicoba ke keempat ATS (satu request GET ke API publik
masing-masing). Yang menjawab 404 dibuang. Tampil juga berapa lowongan yang
lolos saringan Indonesia/remote, supaya kelihatan perusahaan mana yang berguna.

Mau menambah perusahaan? Tambahkan ke KANDIDAT di bawah (slug = nama yang
muncul di URL halaman karirnya, mis. jobs.lever.co/xendit -> "xendit"),
lalu jalankan lagi. Perusahaan yang SUDAH punya scraper sendiri di bot
(GoTo/Gojek lewat Lever GoToGroup, dll) jangan dimasukkan supaya tidak dobel.
"""

import json
from concurrent.futures import ThreadPoolExecutor

from ats_global import AMBIL, DAFTAR, cocok_lokasi

# slug -> nama tampilan
KANDIDAT = {
    # --- Indonesia & Asia Tenggara ---
    "xendit": "Xendit", "traveloka": "Traveloka", "bukalapak": "Bukalapak",
    "blibli": "Blibli", "ruangguru": "Ruangguru", "halodoc": "Halodoc",
    "alodokter": "Alodokter", "mekari": "Mekari", "fliptech": "Flip",
    "ajaib": "Ajaib", "pintu": "Pintu", "stockbit": "Stockbit", "bibit": "Bibit",
    "kredivo": "Kredivo", "kredivogroup": "Kredivo Group", "akulaku": "Akulaku",
    "amartha": "Amartha", "koinworks": "KoinWorks", "investree": "Investree",
    "efishery": "eFishery", "sayurbox": "Sayurbox",     "astronauts": "Astro", "kopikenangan": "Kopi Kenangan",     "warungpintar": "Warung Pintar", "fazz": "Fazz", "payfazz": "Fazz",
    "dkatalis": "DKatalis", "superbank": "Superbank",
    "glints": "Glints", "kargo": "Kargo Technologies", "waresix": "Waresix",
    "shipper": "Shipper", "deliveree": "Deliveree", "lalamove": "Lalamove",
    "ninjavan": "Ninja Van", "carousell": "Carousell", "shopback": "ShopBack",
    "aspire": "Aspire", "nium": "Nium", "thunes": "Thunes", "2c2p": "2C2P",
    "airwallex": "Airwallex", "propertyguru": "PropertyGuru", "99co": "99.co",
    "pluang": "Pluang", "tanihub": "TaniHub", "qoala": "Qoala",
    "pasarpolis": "PasarPolis", "lifepal": "Lifepal", "zenius": "Zenius",
    "pahamify": "Pahamify", "cakap": "Cakap", "skilvul": "Skilvul",
    "hacktiv8": "Hacktiv8", "dicoding": "Dicoding", "mamikos": "Mamikos",
    "rukita": "Rukita", "tiketcom": "tiket.com", "pegipegi": "Pegipegi",
    "evermos": "Evermos", "oyindonesia": "OY! Indonesia",
    "durianpay": "Durianpay", "nodeflux": "Nodeflux",
    "kitabisa": "Kitabisa", "jojonomic": "Jojonomic",
    "gajihub": "GajiHub", "qasir": "Qasir", "majoo": "majoo",
    "xurya": "Xurya", "sirclo": "SIRCLO",
    "advanceai": "ADVANCE.AI", "atome": "Atome",
    "seamoney": "SeaMoney", "foodpanda": "foodpanda",
        # --- Crypto / web3 (banyak remote global & APAC) ---
    "coinbase": "Coinbase", "kraken": "Kraken", "krakendigitalassetexchange": "Kraken",
    "okx": "OKX", "bybit": "Bybit", "kucoin": "KuCoin", "cryptocom": "Crypto.com",
    "ledger": "Ledger", "consensys": "Consensys",
    "chainlinklabs": "Chainlink Labs", "chainalysis": "Chainalysis",
    "ripple": "Ripple", "fireblocks": "Fireblocks",
    "alchemy": "Alchemy", "opensea": "OpenSea", "uniswaplabs": "Uniswap Labs",
    "aave": "Aave", "polygon": "Polygon", "polygonlabs": "Polygon Labs",
    "solanafoundation": "Solana Foundation", "animocabrands": "Animoca Brands",
    "bitgo": "BitGo",
    # --- Remote-first / remote-friendly global ---
    "gitlab": "GitLab", "automattic": "Automattic", "zapier": "Zapier",
    "doist": "Doist", "toggl": "Toggl", "hotjar": "Hotjar", "buffer": "Buffer",
    "wikimedia": "Wikimedia Foundation", "mozilla": "Mozilla",
    "canonical": "Canonical", "grafanalabs": "Grafana Labs",
    "sourcegraph": "Sourcegraph", "sourcegraph91": "Sourcegraph",
    "posthog": "PostHog", "supabase": "Supabase", "vercel": "Vercel",
    "netlify": "Netlify", "deel": "Deel", "remotecom": "Remote",
    "oysterhr": "Oyster", "andela": "Andela", "turing": "Turing",
    "hubstaff": "Hubstaff", "clickhouse": "ClickHouse", "airbyte": "Airbyte",
    "dbtlabsinc": "dbt Labs", "fivetran": "Fivetran", "cockroachlabs": "Cockroach Labs",
    "pingcap": "PingCAP", "redpanda": "Redpanda", "redpandadata": "Redpanda",
    "planetscale": "PlanetScale", "sentry": "Sentry", "mattermost": "Mattermost",
    "sonarsource": "SonarSource", "elastic": "Elastic", "hashicorp": "HashiCorp",
    "cloudflare": "Cloudflare", "datadog": "Datadog", "mongodb": "MongoDB",
    "stripe": "Stripe", "figma": "Figma", "linear": "Linear", "notion": "Notion",
    "duckduckgo": "DuckDuckGo", "protonag": "Proton",
    "kinsta": "Kinsta", "wpengine": "WP Engine", "articulate": "Articulate",
    "invisionapp": "InVision", "loom": "Loom", "miro": "Miro", "canva": "Canva",
    "atlassian": "Atlassian", "shopify": "Shopify", "wise": "Wise",
    "revolut": "Revolut", "github": "GitHub", "discord": "Discord", "reddit": "Reddit",
    "dropbox": "Dropbox", "twilio": "Twilio", "okta": "Okta", "auth0": "Auth0",
    "docker": "Docker", "jetbrains": "JetBrains", "replit": "Replit",
    "huggingface": "Hugging Face", "anyscale": "Anyscale", "weightsandbiases": "Weights & Biases",
    "cohere": "Cohere", "mistral": "Mistral AI", "perplexity": "Perplexity",
    "elevenlabs": "ElevenLabs", "n8n": "n8n", "appwrite": "Appwrite",
    "strapi": "Strapi", "directus": "Directus", "discourse": "Discourse",
    "toptal": "Toptal", "crossover": "Crossover", "proxify": "Proxify",
    "lemonio": "Lemon.io", "scaleai": "Scale AI",
    "dataannotation": "DataAnnotation", "appen": "Appen", }


def _nama_greenhouse(slug: str) -> str | None:
    import requests
    from ats_global import UA
    try:
        r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}",
                         headers=UA, timeout=20)
        return r.json().get("name") if r.ok else None
    except Exception:  # noqa: BLE001
        return None


def _uji(slug: str, nama: str) -> list[tuple]:
    hasil = []
    for ats, fungsi in AMBIL.items():
        try:
            jobs = fungsi(slug, nama)
        except Exception:  # noqa: BLE001
            jobs = None
        if jobs is None:
            continue
        lolos = sum(1 for j in jobs if cocok_lokasi(j.get("location"), j.get("is_remote")))
        nama_asli = nama
        if ats == "greenhouse":
            nama_asli = _nama_greenhouse(slug) or nama
        elif ats == "workable" and jobs:
            nama_asli = jobs[0].get("company") or nama
        hasil.append((ats, slug, nama_asli, len(jobs), lolos))
    return hasil


def main() -> None:
    daftar: dict[str, dict[str, str]] = {ats: {} for ats in AMBIL}
    total_lolos = 0
    with ThreadPoolExecutor(8) as ex:
        for hasil in ex.map(lambda kv: _uji(*kv), KANDIDAT.items()):
            for ats, slug, nama, semua, lolos in hasil:
                if semua == 0:
                    continue  # papan ada tapi kosong / akun lama
                daftar[ats][slug] = nama
                total_lolos += lolos
                print(f"✅ {ats:10} {slug:26} {nama[:28]:28} {semua:5} lowongan, "
                      f"{lolos:4} Indonesia/remote")
    DAFTAR.write_text(json.dumps(daftar, indent=2, ensure_ascii=False, sort_keys=True))
    print()
    for ats, isi in daftar.items():
        print(f"{ats}: {len(isi)} perusahaan")
    print(f"Total lolos saringan Indonesia/remote: {total_lolos} lowongan")
    print(f"Disimpan ke {DAFTAR.name}")


if __name__ == "__main__":
    main()
