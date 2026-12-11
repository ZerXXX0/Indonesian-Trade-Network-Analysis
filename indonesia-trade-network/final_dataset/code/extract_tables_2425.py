"""Extract additional logistics legs from two newer Dirjen Hubla decrees (added in the final stage to
widen the logistics layer).

  perintis_legs_2025.csv  KP-DJPL 693 Tahun 2024 - Jaringan Trayek Pelayaran Perintis TA 2025
  tollaut_legs_2024.csv   Kepdirjen Hubla - Jaringan Trayek Kewajiban Pelayanan Publik (KPP) Angkutan Barang
                          di Laut (tol laut) TA 2024
Both are public government decrees; files were saved manually from ppid.kemendagri.go.id
(the host's TLS chain is incomplete so the scraper could not fetch them).
"""

import re

import pandas as pd
import pdfplumber
from extract_tables import INTERIM, RAW, num, parse_route

P25 = RAW / "S09_perintis_trayek" / "KP_DJPL_693_2024_perintis_TA2025.pdf"
TL24 = RAW / "S08_tollaut_trayek" / "SK_trayek_tollaut_TA2024.pdf"
URL25 = "https://ppid.kemendagri.go.id/storage/dokumen/qhDRpPHGBemTunAVFAuX3rrlS8qMX2ko5YGFKNrQ.pdf"
URL24 = "https://ppid.kemendagri.go.id/storage/dokumen/9I7J7j271BCk2Bn3olm22IDwXTE6d30swLRlIx6h.pdf"


def clean(s):
    return re.sub(r"\s+", " ", (s or "").replace("\n", " ")).strip()


def extract_p25():
    pdf = pdfplumber.open(P25)
    rows, prov, nums = [], None, []
    for pno in range(8, len(pdf.pages) + 1):
        for t in pdf.pages[pno - 1].extract_tables():
            for r in t:
                c = [
                    clean(x) for x in r if x and clean(x)
                ]  # column layout varies per page: classify by content
                if not c or c[0] == "No":
                    continue
                code = next((x for x in c if re.fullmatch(r"R-\d+", x)), None)
                if code is None:
                    # province header (roman numeral + name) or wrapped name continuation
                    if re.fullmatch(r"[IVXL]+", c[0]):
                        prov = " ".join(c[1:]).title()
                    elif prov and len(c) == 1:
                        prov = f"{prov} {c[0].title()}"
                    continue
                i = c.index(code)
                no = c[0] if c[0].isdigit() else None
                base = c[i - 1]
                route = c[i + 1]
                tail = c[i + 2 :]
                nums.append(no)
                for seq, (a_, b_, d) in enumerate(parse_route(route), start=1):
                    rows.append(
                        {
                            "route_code": f"P25-{code}",
                            "province_section": prov,
                            "home_port": base,
                            "target_voyages_per_year": num(tail[-1]) if tail else None,
                            "round_voyage_days": num(tail[-2]) if len(tail) > 1 else None,
                            "leg_seq": seq,
                            "port_a_raw": a_,
                            "port_b_raw": b_,
                            "distance_nm": d,
                            "source_page": pno,
                            "year": 2025,
                            "source_url": URL25,
                            "route_text": route[:600],
                        }
                    )
    df = pd.DataFrame(rows)
    df.to_csv(INTERIM / "perintis_legs_2025.csv", index=False)
    print(
        "perintis 2025 legs:",
        len(df),
        "routes:",
        df.route_code.nunique(),
        "numbered rows:",
        len({n for n in nums if n}),
    )
    return df


def extract_tl24():
    """Toll-sea decree has no ruled table: rebuild each row from word positions (row-number anchors on the
    left, route text in the middle column, stated total distance next to it)."""
    pdf = pdfplumber.open(TL24)
    rows = []
    for pno in range(6, len(pdf.pages) + 1):
        pg = pdf.pages[pno - 1]
        W = pg.extract_words(use_text_flow=False)
        W = [dict(w, text=w["text"].replace("(cid:9)", "").strip()) for w in W]
        codes = sorted(
            [
                w
                for w in W
                if re.fullmatch(r"[A-Z]{1,2}-\d+[A-Z]?", w["text"]) and 120 < w["x0"] < 190
            ],
            key=lambda w: w["top"],
        )
        if not codes:
            continue
        # the route column spans from the end of the code column to the start of the total-distance column
        tot = [
            w for w in W if re.fullmatch(r"\d{3,5}(/\d{3,5})?", w["text"]) and 560 < w["x0"] < 700
        ]
        x_lo, x_hi = 183, min([w["x0"] for w in tot] or [575]) - 2
        hdr = [w["top"] for w in W if w["text"].startswith("MILE")]
        top0 = (max(hdr) + 5) if hdr else 0
        tops = [w["top"] for w in codes]
        for i, cw in enumerate(codes):
            lo = (tops[i - 1] + tops[i]) / 2 if i else top0
            hi = (tops[i] + tops[i + 1]) / 2 if i + 1 < len(tops) else pg.height
            hi_t = hi if i + 1 < len(tops) else pg.height
            ws = [w for w in W if lo <= w["top"] < hi_t and x_lo <= w["x0"] < x_hi and w["text"]]
            ws.sort(key=lambda w: (round(w["top"] / 6), w["x0"]))
            route = clean(" ".join(w["text"] for w in ws))
            base = clean(
                " ".join(
                    w["text"]
                    for w in sorted(
                        [w for w in W if abs(w["top"] - cw["top"]) < 6 and 45 <= w["x0"] < 125],
                        key=lambda w: w["x0"],
                    )
                )
            )
            total = next((w["text"] for w in tot if lo <= w["top"] < hi_t), None)
            for seq, (a_, b_, d) in enumerate(parse_route(route), start=1):
                rows.append(
                    {
                        "route_code": f"TL24-{cw['text']}",
                        "province_section": None,
                        "home_port": base,
                        "target_voyages_per_year": None,
                        "round_voyage_days": None,
                        "total_nm_stated": total,
                        "leg_seq": seq,
                        "port_a_raw": a_,
                        "port_b_raw": b_,
                        "distance_nm": d,
                        "source_page": pno,
                        "year": 2024,
                        "source_url": URL24,
                        "route_text": route[:600],
                    }
                )
    df = pd.DataFrame(rows)
    # OCR/layout clean-up: strip parenthetical qualifiers, leading dashes; drop legs polluted by the signature
    # block or by the alternative-distance notation of T-22 ("992 / 1018", "12 1/ 101")
    for col in ("port_a_raw", "port_b_raw"):
        df[col] = (
            df[col]
            .str.replace(r"\s*\([^)]*\)", "", regex=True)
            .str.replace(r"^[-\s]+", "", regex=True)
            .str.replace(r"\s*/\s*(?=[A-Z])", "/", regex=True)
            .str.strip()
        )
    bad = df.port_a_raw.str.contains(r"\d|DIREKTUR|Pit\.", regex=True) | df.port_b_raw.str.contains(
        r"\d|DIREKTUR|Pit\.", regex=True
    )
    print("dropped", int(bad.sum()), "polluted legs")
    df = df[~bad].copy()
    df.to_csv(INTERIM / "tollaut_legs_2024.csv", index=False)
    print("tol laut 2024 legs:", len(df), "routes:", df.route_code.nunique())
    return df


if __name__ == "__main__":
    extract_p25()
    extract_tl24()
