"""Render the province map pages of BPS *Perdagangan Antarwilayah Indonesia 2024* for visual (VLM) reading.

The PDF's text layer uses a custom font encoding (extracts as garbage), and the key facts are in images and
rotated text boxes. For every province chapter this script crops (a) the page title and (b) the rotated
text box that names the top-3 partner provinces, on both the PETA PEMBELIAN and PETA PENJUALAN pages,
and stacks several crops into one PNG for transcription.

  python scripts/render_paw_pages.py <path-to-pdf>

Output: data/raw/S21_bps_paw2024/crops/sheet_XX.png and sheets.csv (which pdf page is in which sheet).
Transcriptions are stored by hand in data/raw/S21_bps_paw2024/paw_top3.json and turned into a dataset
by extract_paw_province.py.
"""

import csv
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "S21_bps_paw2024" / "crops"
OUT.mkdir(parents=True, exist_ok=True)

PROVINCES = [  # (province_code, name, first book page of the chapter, from DAFTAR ISI)
    ("11", "Aceh", 19),
    ("12", "Sumatera Utara", 25),
    ("13", "Sumatera Barat", 31),
    ("14", "Riau", 37),
    ("15", "Jambi", 43),
    ("16", "Sumatera Selatan", 49),
    ("17", "Bengkulu", 55),
    ("18", "Lampung", 61),
    ("19", "Kepulauan Bangka Belitung", 67),
    ("21", "Kepulauan Riau", 73),
    ("31", "DKI Jakarta", 79),
    ("32", "Jawa Barat", 85),
    ("33", "Jawa Tengah", 91),
    ("34", "DI Yogyakarta", 97),
    ("35", "Jawa Timur", 103),
    ("36", "Banten", 109),
    ("51", "Bali", 115),
    ("52", "Nusa Tenggara Barat", 121),
    ("53", "Nusa Tenggara Timur", 127),
    ("61", "Kalimantan Barat", 133),
    ("62", "Kalimantan Tengah", 139),
    ("63", "Kalimantan Selatan", 145),
    ("64", "Kalimantan Timur", 151),
    ("65", "Kalimantan Utara", 157),
    ("71", "Sulawesi Utara", 163),
    ("72", "Sulawesi Tengah", 169),
    ("73", "Sulawesi Selatan", 175),
    ("74", "Sulawesi Tenggara", 181),
    ("75", "Gorontalo", 187),
    ("76", "Sulawesi Barat", 193),
    ("81", "Maluku", 199),
    ("82", "Maluku Utara", 205),
    ("92", "Papua Barat", 211),
    ("96", "Papua Barat Daya", 217),
    ("91", "Papua", 223),
    ("93", "Papua Selatan", 229),
    ("94", "Papua Tengah", 235),
    ("95", "Papua Pegunungan", 241),
]
BOOK_TO_PDF = 14  # pdf page number (1-based) = book page + 14 (verified: book 106 = pdf 120)
MAP_OFFSETS = {
    "pembelian": 3,
    "penjualan": 5,
}  # map pages relative to chapter start (verified on Jawa Timur)
HEADER = pymupdf.Rect(0, 15, 595, 95)  # page title strip (points)
TEXTBOX = pymupdf.Rect(436, 140, 566, 800)  # rotated text box with the top-3 partners (points)
PER_SHEET = 6


def main(pdf):
    src = pymupdf.open(pdf)
    jobs = [
        (code, name, kind, start + off + BOOK_TO_PDF)
        for code, name, start in PROVINCES
        for kind, off in MAP_OFFSETS.items()
    ]
    rows = []
    for s in range(0, len(jobs), PER_SHEET):
        chunk = jobs[s : s + PER_SHEET]
        doc = pymupdf.open()
        bh, bw = 190, 760
        page = doc.new_page(width=bw, height=bh * len(chunk))
        for i, (code, name, kind, pno) in enumerate(chunk):
            y = i * bh
            page.insert_text(
                (6, y + 14), f"pdf p.{pno}  [{code} {name} / {kind}]", fontsize=10, color=(1, 0, 0)
            )
            page.show_pdf_page(pymupdf.Rect(6, y + 18, 306, y + 58), src, pno - 1, clip=HEADER)
            page.show_pdf_page(
                pymupdf.Rect(6, y + 60, bw - 6, y + bh - 4), src, pno - 1, clip=TEXTBOX, rotate=-90
            )
            page.draw_line((0, y + bh - 1), (bw, y + bh - 1), color=(0.6, 0.6, 0.6))
            rows.append(
                {
                    "sheet": s // PER_SHEET + 1,
                    "pdf_page": pno,
                    "book_page": pno - BOOK_TO_PDF,
                    "province_code": code,
                    "province": name,
                    "map": kind,
                }
            )
        doc[0].get_pixmap(dpi=130).save(OUT / f"sheet_{s // PER_SHEET + 1:02d}.png")
    with open(OUT / "sheets.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("sheets:", (len(jobs) + PER_SHEET - 1) // PER_SHEET, "maps:", len(jobs))


if __name__ == "__main__":
    main(sys.argv[1])
