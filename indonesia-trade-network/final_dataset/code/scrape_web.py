"""Scrape web/API sources into data/raw (cached; never re-fetches an existing file).

Sources handled here:
  S01  Surabaya CKAN (DKPP) – origin->Surabaya food supply tables (datastore API)
  S11+ Government narrative pages (Bapanas, Kementan, Pemprov, Berita Jakarta …)
       listed in data/raw/narrative/urls.csv  -> saved as HTML + extracted text

Usage:
  python scripts/scrape_web.py surabaya
  python scripts/scrape_web.py narrative
"""

import csv
import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

try:
    import truststore

    truststore.inject_into_ssl()
except Exception:  # noqa: BLE001
    pass

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (academic research; interregional trade network dataset)"}
TODAY = dt.date.today().isoformat()


def get(url, **kw):
    for attempt in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=60, **kw)
            if r.status_code in (403, 401, 429):
                return r  # respect refusals; do not retry around access controls
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            print("  retry", attempt + 1, e)
            time.sleep(3 * (attempt + 1))
    return None


# ---------------------------------------------------------------- S01 Surabaya
SURABAYA = {
    "1300-6161-234": "57cf3e02-59e8-4cff-8f7b-c2397c649f9f",  # Jumlah komoditas bahan pangan yang diperoleh OD
    "1300-6162-234": "541ff55c-65fd-4a7c-ad03-90c143222c8e",  # ... yang harus dicari OD-nya
}


def scrape_surabaya():
    d = RAW / "S01_surabaya_ckan"
    d.mkdir(parents=True, exist_ok=True)
    base = "https://ckan.surabaya.go.id/api/3/action/"
    for pkg, rid in SURABAYA.items():
        out = d / f"{pkg}.json"
        if out.exists():
            print("skip", out.name)
            continue
        meta = get(base + "package_show", params={"id": pkg}).json()["result"]
        data = get(base + "datastore_search", params={"resource_id": rid, "limit": 1000}).json()[
            "result"
        ]
        out.write_text(
            json.dumps(
                {
                    "retrieval_date": TODAY,
                    "package_url": f"https://opendata.surabaya.go.id/dataset/{pkg}",
                    "api_url": f"{base}datastore_search?resource_id={rid}",
                    "package": meta,
                    "datastore": data,
                },
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
        print("saved", out.name, data["total"], "records")
        time.sleep(1)


# ------------------------------------------------------- narrative web pages
def page_text(html):
    s = BeautifulSoup(html, "lxml")
    for t in s(["script", "style", "nav", "footer", "header", "noscript"]):
        t.decompose()
    title = s.title.get_text(strip=True) if s.title else ""
    art = s.find("article") or s
    text = art.get_text(" ", strip=True)
    return title, text


def scrape_narrative():
    d = RAW / "narrative"
    d.mkdir(parents=True, exist_ok=True)
    urls = list(csv.DictReader(open(d / "urls.csv", encoding="utf-8")))
    log = d / "fetch_log.csv"
    have = set()
    if log.exists():
        have = {
            r["url"] for r in csv.DictReader(open(log, encoding="utf-8")) if r["status"] == "200"
        }
    new = not log.exists()
    with open(log, "a", newline="", encoding="utf-8") as lf:
        w = csv.writer(lf)
        if new:
            w.writerow(["doc_id", "url", "status", "title", "retrieval_date", "sha256"])
        for row in urls:
            u = row["url"]
            if u in have:
                continue
            doc_id = hashlib.sha1(u.encode()).hexdigest()[:10]
            r = get(u)
            if r is None or r.status_code != 200:
                w.writerow([doc_id, u, getattr(r, "status_code", "ERR"), "", TODAY, ""])
                print("FAIL", getattr(r, "status_code", "ERR"), u)
                continue
            title, text = page_text(r.text)
            if "under maintenance" in title.lower() or len(text) < 400:
                w.writerow([doc_id, u, "maintenance_or_empty", title, TODAY, ""])
                print("UNUSABLE", title[:60], u)
                continue
            (d / f"{doc_id}.html").write_bytes(r.content)
            (d / f"{doc_id}.txt").write_text(text, encoding="utf-8")
            w.writerow([doc_id, u, 200, title, TODAY, hashlib.sha256(r.content).hexdigest()])
            print("ok", doc_id, title[:80])
            time.sleep(1.5)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "surabaya"
    {"surabaya": scrape_surabaya, "narrative": scrape_narrative}[what]()
