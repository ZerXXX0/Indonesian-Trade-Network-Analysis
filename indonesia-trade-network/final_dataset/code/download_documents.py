"""Download raw source documents (PDF/CSV/JSON) into data/raw/<source_id>/.

Polite: one request at a time, retry with backoff, skip files that already exist
(never downloads the same source twice). Writes data/raw/download_log.csv.
"""

import csv
import datetime as dt
import hashlib
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
UA = {"User-Agent": "Mozilla/5.0 (academic research; interregional trade network dataset)"}

# (source_id, filename, url)
DOCUMENTS = [
    (
        "S06_hubdat_pdda",
        "PDDA2016.pdf",
        "https://hubdat.kemenhub.go.id/media/documents/PDDA2016.pdf",
    ),
    (
        "S06_hubdat_pdda",
        "PDDA2017.pdf",
        "https://hubdat.kemenhub.go.id/media/documents/PDDA2017.pdf",
    ),
    (
        "S06_hubdat_pdda",
        "PDDA2022.pdf",
        "https://hubdat.kemenhub.go.id/media/documents/Perhubungan_Darat_Dalam_Angka_PDDA_Tahun_2022.pdf",
    ),
    (
        "S06_hubdat_pdda",
        "PDDA2023.pdf",
        "https://hubdat.kemenhub.go.id/media/documents/Perhubungan_Darat_Dalam_Angka_PDDA_Tahun_2023_TJUIbJQ.pdf",
    ),
    (
        "S07_permenhub_tollaut",
        "permenhub-no-pm-5-tahun-2024.pdf",
        "https://peraturan.go.id/files/permenhub-no-pm-5-tahun-2024.pdf",
    ),
    (
        "S08_tollaut_trayek",
        "SK_trayek_tollaut_TA2024.pdf",
        "https://ppid.kemendagri.go.id/storage/dokumen/9I7J7j271BCk2Bn3olm22IDwXTE6d30swLRlIx6h.pdf",
    ),
    (
        "S09_perintis_trayek",
        "SK_trayek_perintis_TA2023.pdf",
        "https://ppid.kemenhub.go.id/fileupload/informasi-berkala/20230512152206.SK_Jaringan_Trayek_Kapal_Perintis_Tahun_2023.pdf",
    ),
    (
        "S09_perintis_trayek",
        "KP_DJPL_693_2024_perintis_TA2025.pdf",
        "https://ppid.kemendagri.go.id/storage/dokumen/qhDRpPHGBemTunAVFAuX3rrlS8qMX2ko5YGFKNrQ.pdf",
    ),
    # image-only scan (no text layer), toll-sea TA2025; downloaded but not transcribed
    (
        "S08_tollaut_trayek",
        "KP_DJPL_702_2024_tollaut_TA2025_scan.pdf",
        "https://ppid.kemendagri.go.id/storage/dokumen/9Wi9OZXIJ1mzvL61FGwmtFSVZddnHjhbvDLeIe6A.pdf",
    ),
    (
        "S10_barantin_pintu",
        "24KepDepKI6.pdf",
        "https://jdih.karantinaindonesia.go.id/storage/common/dokumen/24KepDepKI6.pdf",
    ),
    (
        "S00_kode_wilayah",
        "wilayah_kepmendagri_2025.sql",
        "https://raw.githubusercontent.com/cahyadsn/wilayah/master/db/wilayah.sql",
    ),
]


def fetch(url, dest, retries=3):
    for attempt in range(1, retries + 1):
        try:
            with requests.get(url, headers=UA, timeout=120, stream=True) as r:
                r.raise_for_status()
                tmp = dest.with_suffix(dest.suffix + ".part")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 16):
                        f.write(chunk)
                tmp.replace(dest)
                return r.status_code
        except Exception as e:  # noqa: BLE001
            print(f"  attempt {attempt} failed: {e}")
            time.sleep(3 * attempt)
    return None


def main(extra=None):
    docs = DOCUMENTS + (extra or [])
    log_path = RAW / "download_log.csv"
    new_log = not log_path.exists()
    with open(log_path, "a", newline="", encoding="utf-8") as lf:
        w = csv.writer(lf)
        if new_log:
            w.writerow(["source_id", "file", "url", "status", "sha256", "bytes", "retrieval_date"])
        for sid, fname, url in docs:
            d = RAW / sid
            d.mkdir(parents=True, exist_ok=True)
            dest = d / fname
            if dest.exists() and dest.stat().st_size > 0:
                print("skip (exists)", dest.name)
                continue
            print("GET", url)
            st = fetch(url, dest)
            time.sleep(1.5)
            if st and dest.exists():
                h = hashlib.sha256(dest.read_bytes()).hexdigest()
                w.writerow(
                    [
                        sid,
                        f"{sid}/{fname}",
                        url,
                        st,
                        h,
                        dest.stat().st_size,
                        dt.date.today().isoformat(),
                    ]
                )
            else:
                w.writerow(
                    [sid, f"{sid}/{fname}", url, "FAILED", "", 0, dt.date.today().isoformat()]
                )


if __name__ == "__main__":
    extra = []
    # usage: download_documents.py SOURCE_ID FILENAME URL  (optional ad-hoc additions)
    if len(sys.argv) == 4:
        extra = [tuple(sys.argv[1:4])]
    main(extra)
