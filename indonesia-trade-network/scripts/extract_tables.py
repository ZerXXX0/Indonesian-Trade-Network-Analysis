"""Extract logistics tables from official PDFs (pdfplumber), recording PDF page numbers.

Outputs (data/processed/interim/):
  ferry_crossings_2023.csv   PDDA 2023 T.6.15 (commercial) + T.6.16 (pioneer) production
                             per crossing, joined with distances from T.6.11 / T.6.13
  perintis_legs_2023.csv     Consecutive port-call legs of every pioneer sea route
                             (SK Dirjen Hubla, Jaringan Trayek Angkutan Laut Perintis TA 2023)
"""

import re
from pathlib import Path

import pandas as pd
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "processed" / "interim"
INTERIM.mkdir(parents=True, exist_ok=True)

PDDA23 = RAW / "S06_hubdat_pdda" / "PDDA2023.pdf"
PDDA23_URL = "https://hubdat.kemenhub.go.id/media/documents/Perhubungan_Darat_Dalam_Angka_PDDA_Tahun_2023_TJUIbJQ.pdf"
PERINTIS23 = RAW / "S09_perintis_trayek" / "SK_trayek_perintis_TA2023.pdf"
PERINTIS23_URL = "https://ppid.kemenhub.go.id/fileupload/informasi-berkala/20230512152206.SK_Jaringan_Trayek_Kapal_Perintis_Tahun_2023.pdf"

DASHES = r"\s*[\-–—�]\s*"


def num(s):
    if s is None:
        return None
    s = str(s).strip().replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def split_crossing(name):
    name = re.sub(r"\s+", " ", str(name).replace("\n", " ")).strip()
    parts = re.split(DASHES, name)
    parts = [p.strip() for p in parts if p.strip()]
    return parts


def clean_port(p):
    p = re.sub(r"\s+", " ", p.replace("\n", " ")).strip(" ,.;")
    return p


# --------------------------------------------------------------- ferry tables
def extract_ferry():
    pdf = pdfplumber.open(PDDA23)
    # distances: T.6.11 commercial (pp.154-156), T.6.13 pioneer (pp.157-167)
    dist = {}
    for pno in range(154, 168):
        for t in pdf.pages[pno - 1].extract_tables():
            for row in t:
                cells = [c for c in row if c not in (None, "")]
                if len(cells) < 3:
                    continue
                m = re.match(r"^(\d+)\s+(.*)$", str(cells[0]).replace("\n", " "))
                if m:
                    lint, rest = m.group(2), cells[1:]
                elif str(cells[0]).strip().isdigit() and len(cells) >= 3:
                    lint, rest = cells[1], cells[2:]
                else:
                    continue
                d = num(rest[0]) if rest else None
                cls = next((c for c in rest if "Provinsi" in str(c)), "")
                key = " - ".join(clean_port(x) for x in split_crossing(lint)).lower()
                dist.setdefault(key, (d, str(cls).replace("\n", " "), pno))
    rows = []
    for pno in range(169, 178 + 1):
        text = pdf.pages[pno - 1].extract_text() or ""
        if pno == 169 or pno == 170:
            table = "T.6.15 Produksi Angkutan Penyeberangan Komersial 2023"
            service = "Commercial ferry"
        else:
            table = "T.6.16 Produksi Angkutan Penyeberangan Perintis 2023"
            service = "Pioneer ferry"
        for t in pdf.pages[pno - 1].extract_tables():
            for row in t:
                if not row or row[0] is None:
                    continue
                no = str(row[0]).strip()
                if not no.isdigit():
                    # sometimes "10 Telaga Punggur - Tj. Uban" sits in col 0
                    m = re.match(r"^(\d+)\s+(.+)$", no.replace("\n", " "))
                    if not m:
                        continue
                    no, lint, vals = m.group(1), m.group(2), row[1:]
                else:
                    lint, vals = row[1], row[2:]
                vals = [v for v in vals if v is not None]
                if lint is None or len(vals) < 3:
                    continue
                ports = [clean_port(x) for x in split_crossing(lint)]
                if len(ports) != 2:
                    continue
                key = " - ".join(ports).lower()
                d, cls, dpage = dist.get(key, (None, "", None))
                rows.append(
                    {
                        "table": table,
                        "service": service,
                        "row_no": int(no),
                        "crossing_raw": re.sub(r"\s+", " ", str(lint)).strip(),
                        "port_a_raw": ports[0],
                        "port_b_raw": ports[1],
                        "trips": num(vals[0]),
                        "passengers": num(vals[1]),
                        "vehicles": num(vals[2]),
                        "distance_nm": d,
                        "classification": cls,
                        "distance_page": dpage,
                        "source_page": pno,
                        "year": 2023,
                        "source_url": PDDA23_URL,
                    }
                )
    df = pd.DataFrame(rows).drop_duplicates(subset=["table", "row_no"])
    df.to_csv(INTERIM / "ferry_crossings_2023.csv", index=False)
    print("ferry crossings:", len(df), "| with distance:", df.distance_nm.notna().sum())
    return df


# ------------------------------------------------------ pioneer sea routes
FIX = {
    "temate": "Ternate",
    "sarong": "Sorong",
    "sint ete": "Sintete",
    "dewa.kang lompo": "Dewakang Lompo",
    "p, tello": "P. Tello",
    "p, laut": "P. Laut",
    "saganjotaweri": "Sagan/Otaweri",
    "pamaka": "Pomaka",
    "teluk paptipi": "Teluk Patipi",
    "tapaktuan": "Tapak Tuan",
}


def norm_port(p):
    p = clean_port(p)
    p = re.sub(r"^(Rute [A-Z]:)\s*", "", p)
    p = re.sub(r"\((Pel[^)]*|Pelabuhan[^)]*)\)", "", p).strip(" ,")
    p = re.sub(r"\s+", " ", p)
    k = p.lower()
    return FIX.get(k, p)


def parse_route(s):
    s = s.replace("\n", " ")
    s = re.sub(r"(?<=[A-Za-z])-\s+(?=\d)", "-", s)  # "Tua Pejat- 72-" fixes
    s = re.sub(r"\s+", " ", s)
    # split "Rute A: ... Rute B: ..." into separate sub-routes
    subs = re.split(r"Rute [A-Z]\s*:", s)
    legs = []
    for sub in subs:
        sub = sub.strip(" ,")
        if not sub:
            continue
        toks = re.split(r"\s*-?\s*(\d+(?:[.,]\d+)?)\s*-\s*", sub)
        # toks = [port, dist, port, dist, port ...]
        ports = [norm_port(t) for t in toks[0::2]]
        dists = [num(t.replace(".", ",")) if "." in t else num(t) for t in toks[1::2]]
        for i in range(len(dists)):
            if i + 1 < len(ports) and ports[i] and ports[i + 1]:
                legs.append((ports[i], ports[i + 1], dists[i]))
    return legs


def extract_perintis():
    pdf = pdfplumber.open(PERINTIS23)
    rows = []
    prov = None
    base = None
    freq = rv_days = None
    for pno in range(7, len(pdf.pages) + 1):
        for t in pdf.pages[pno - 1].extract_tables():
            route_code = None
            for row in t:
                row = [(c or "") for c in row]
                if len(row) < 4 or row[0] == "No":
                    continue
                if row[1] and not row[2] and not row[3]:
                    prov = re.sub(r"\s+", " ", row[1]).strip()
                    continue
                if row[1]:
                    base = re.sub(r"\s+", " ", row[1]).strip()
                if row[2]:
                    route_code = row[2].strip()
                    freq = num(row[6]) if len(row) > 6 else None
                    rv_days = num(row[5]) if len(row) > 5 else None
                if not row[3]:
                    continue
                for seq, (a, b, d) in enumerate(parse_route(row[3]), start=1):
                    rows.append(
                        {
                            "route_code": route_code,
                            "province_section": prov,
                            "home_port": base,
                            "target_voyages_per_year": freq,
                            "round_voyage_days": rv_days,
                            "leg_seq": seq,
                            "port_a_raw": a,
                            "port_b_raw": b,
                            "distance_nm": d,
                            "source_page": pno,
                            "year": 2023,
                            "source_url": PERINTIS23_URL,
                            "route_text": re.sub(r"\s+", " ", row[3])[:600],
                        }
                    )
    df = pd.DataFrame(rows)
    df.to_csv(INTERIM / "perintis_legs_2023.csv", index=False)
    print(
        "perintis legs:",
        len(df),
        "| routes:",
        df.route_code.nunique(),
        "| unique ports:",
        pd.unique(df[["port_a_raw", "port_b_raw"]].values.ravel()).size,
    )
    return df


if __name__ == "__main__":
    extract_ferry()
    extract_perintis()
