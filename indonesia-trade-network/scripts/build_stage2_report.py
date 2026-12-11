"""Build docs/Laporan_Progres_Tahap2.pdf (A4, Times New Roman 12pt, single spacing) from reports/stage2/results.json.

Run after scripts/stage2_analysis.py:  python scripts/build_stage2_report.py
"""

import html
import json
import shutil
import tempfile
from pathlib import Path

import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
S2 = ROOT / "reports" / "stage2"
OUT = ROOT.parent / "docs" / "Laporan_Progres_Tahap2.pdf"
FONTS = Path("C:/Windows/Fonts")
R = json.loads((S2 / "results.json").read_text(encoding="utf-8"))
E = html.escape


def n(x, d=0):
    """Indonesian number format: 1.234,56"""
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def table(header, rows, widths=None, cls="t", align=None):
    align = align or ["left"] * len(header)
    th = "".join(
        f'<th width="{widths[i]}%" style="width:{widths[i]}%;text-align:{align[i]}">{E(h)}</th>'
        if widths
        else f"<th>{E(h)}</th>"
        for i, h in enumerate(header)
    )
    body = "".join(
        "<tr>"
        + "".join(
            (
                f'<td width="{widths[i]}%" style="width:{widths[i]}%;text-align:{align[i]}">{c}</td>'
                if widths
                else f'<td style="text-align:{align[i]}">{c}</td>'
            )
            for i, c in enumerate(r)
        )
        + "</tr>"
        for r in rows
    )
    return f'<table class="{cls}"><tr>{th}</tr>{body}</table>'


def top_table(layer, labelmap=None, metrics=("degree", "closeness", "betweenness", "eigenvector")):
    c = R[layer]["centrality"]
    rows = []
    for i in range(10):
        row = [str(i + 1)]
        for m in metrics:
            nm, v = c[m][i]
            row.append(f"{E(nm)} ({n(v, 3)})")
        rows.append(row)
    names = {
        "degree": "Degree",
        "closeness": "Closeness",
        "betweenness": "Betweenness",
        "eigenvector": "Eigenvector",
    }
    return table(["#"] + [names[m] for m in metrics], rows, widths=[5] + [23.75] * 4)


# ---------- facts from raw logs ----------
dl = pd.read_csv(RAW / "download_log.csv", dtype=str)
fl = pd.read_csv(RAW / "narrative" / "fetch_log.csv", dtype=str)
dl_ok = int((dl.status == "200").sum())
dl_mb = pd.to_numeric(dl[dl.status == "200"].bytes, errors="coerce").sum() / 1e6
rev = pd.read_csv(PROC / "extraction_review.csv", dtype=str)
a, b, c, d_ = R["A"], R["B"], R["C"], R["D"]
sa, sb, sc = a["stats"], b["stats"], c["stats"]

# ---------- HTML ----------
CSS = """
@font-face{font-family:'TNR';src:url(times.ttf)}
@font-face{font-family:'TNR';font-weight:bold;src:url(timesbd.ttf)}
@font-face{font-family:'TNR';font-style:italic;src:url(timesi.ttf)}
@font-face{font-family:'TNR';font-weight:bold;font-style:italic;src:url(timesbi.ttf)}
body{font-family:'TNR';font-size:12pt;line-height:1.0;text-align:justify}
h1{font-size:12pt;font-weight:bold;margin-top:14pt;margin-bottom:4pt;text-align:left}
h2{font-size:12pt;font-weight:bold;font-style:italic;margin-top:8pt;margin-bottom:3pt;text-align:left}
p{margin-top:0;margin-bottom:6pt}
li{margin-bottom:2pt}
table.t{border-collapse:collapse;width:100%;margin-top:3pt;margin-bottom:3pt}
table.t th{border:0.5pt solid #444;font-weight:bold;font-size:9pt;padding:2pt;text-align:left}
table.t td{border:0.5pt solid #444;font-size:9pt;padding:2pt;text-align:left}
.cap{font-size:10pt;text-align:center;margin-top:2pt;margin-bottom:8pt}
.tcap{font-size:10pt;font-weight:bold;text-align:left;margin-bottom:2pt;margin-top:6pt;page-break-after:avoid}
.note{font-size:10pt;font-style:italic}
.cover{text-align:center}
.small{font-size:10pt}
img{display:block}
"""


def H(id_, text):
    return f'<h1 id="{id_}">{E(text)}</h1>'


def fig(name, w, caption):
    return f'<p style="text-align:center;margin-bottom:0"><img src="{name}" width="{w}"/></p><p class="cap">{caption}</p>'


def body(toc_pages):
    toc_items = [
        ("s1", "1. Pendahuluan"),
        ("s2", "2. Dataset mentah dan catatan proses pengumpulan"),
        ("s3", "3. Implementasi dan prapemrosesan data"),
        ("s4", "4. Deskripsi awal struktur jaringan"),
        ("s5", "5. Perhitungan metrik awal"),
        ("s6", "6. Visualisasi awal"),
        ("s7", "7. Draf datasheet"),
        ("s8", "8. Temuan awal dan catatan perbaikan"),
        ("s9", "9. Daftar pustaka"),
        ("s10", "Lampiran. Bukti pelaksanaan responsi dengan AsDos"),
    ]
    toc = "".join(
        f'<tr><td style="border:0;font-size:12pt">{E(t)}</td><td style="border:0;text-align:right;font-size:12pt;width:8%">{toc_pages.get(i, "")}</td></tr>'
        for i, t in toc_items
    )

    parts = []
    # ---- cover ----
    parts.append(f"""
<div class="cover">
<p style="margin-top:40pt"><b>LAPORAN PROGRES PROYEK (TAHAP 2)</b></p>
<p><b>Mata Kuliah Analisis Jejaring Sosial, Semester 2026-1</b><br/>S1 Informatika dan S1 Data Science</p>
<p style="margin-top:60pt;font-size:16pt"><b>Jaringan Perdagangan dan Logistik Antarwilayah Indonesia</b></p>
<p style="font-size:12pt">Domain 9: Perdagangan dan logistik antarwilayah<br/>Dataset berarah dan berbobot: kabupaten/kota dan provinsi, dibangun dari sumber resmi</p>
<p style="margin-top:80pt">Kelompok [__]</p>
<p>[Nama 1] · [NIM]<br/>[Nama 2] · [NIM]<br/>[Nama 3] · [NIM]</p>
<p style="margin-top:80pt">[Nama Perguruan Tinggi / Program Studi]<br/>30 November 2026</p>
</div>
<h1 style="page-break-before:always;margin-top:0">DAFTAR ISI</h1>
<table style="width:100%;border-collapse:collapse">{toc}</table>
<p class="note" style="margin-top:14pt">Catatan: sistematika mengikuti ketentuan laporan (cover, daftar isi, pendahuluan, metodologi, hasil dan pembahasan, kesimpulan dan saran, daftar pustaka), disesuaikan dengan butir isi draf Tahap 2.</p>
""")

    # ---- 1 pendahuluan ----
    parts.append("""
<h1 id="s1" style="page-break-before:always;margin-top:0">1. Pendahuluan</h1>
<p>Laporan ini memenuhi butir isi draf Tahap 2: dataset mentah beserta catatan proses, hasil prapemrosesan, deskripsi struktur jaringan, metrik awal, visualisasi awal, draf datasheet, serta temuan awal dan catatan perbaikan. Proyek membangun jaringan perdagangan dan logistik antarwilayah Indonesia dari dokumen dan data terbuka yang belum berbentuk jaringan. Simpul adalah kabupaten/kota (atau provinsi pada lapisan agregat) menurut kode Kemendagri, dan sisi adalah arus barang atau jalur angkutan berarah yang dapat ditelusuri ke sumbernya (URL, halaman, dan kutipan).</p>
<p>Data dibagi menjadi tiga lapisan yang disimpan terpisah karena sumber, satuan bobot, dan tingkat wilayahnya berbeda: <b>A</b> perdagangan komoditas kabupaten/kota (27 simpul, 57 sisi komoditas), <b>B</b> konektivitas logistik (137 simpul, 233 catatan jalur), dan <b>C</b> perdagangan antarprovinsi 2024 (38 simpul, 183 sisi), ditambah graf dua tingkat <b>D</b> yang menggabungkan A dan C (65 simpul, 267 sisi). Semua angka dalam laporan ini dihitung ulang oleh <i>script</i> <font face="Courier">scripts/stage2_analysis.py</font> dari berkas di <font face="Courier">data/processed/</font>.</p>
<p><b>Ringkasan status.</b> Seluruh butir Tahap 2 telah dikerjakan. Lapisan inti A masih di bawah ukuran minimum 200 simpul dan 500 sisi (27 dan 57) karena tidak ada sumber publik asal–tujuan kabupaten/kota berskala nasional; hal ini disampaikan terbuka pada proposal dan diusulkan untuk disetujui dosen. Lapisan B (137 simpul, 233 catatan jalur) memenuhi ukuran sendiri, tetapi bukan jaringan perdagangan. Temuan terpenting pada metrik awal: hub di lapisan A sangat dipengaruhi cara pengumpulan data (lihat Bagian 8).</p>
""")

    # ---- 2 raw ----
    inv = pd.read_csv(PROC / "source_inventory.csv", dtype=str)
    raw_rows = [
        ["S00", "Kode wilayah Kemendagri 2025 (514 kab/kota)", "CSV, 1 berkas", "Acuan simpul"],
        [
            "S01",
            "Open Data Surabaya (API CKAN): asal komoditas pangan",
            "JSON, 2 berkas",
            "Sisi lapisan A (tabel)",
        ],
        [
            "S11",
            "Berita resmi Bapanas, Karantina, Kementan, Pemda",
            f"HTML+teks, {len(list((RAW / 'narrative').glob('*.html')))} halaman tersimpan",
            "Sisi lapisan A (naratif)",
        ],
        [
            "S06",
            "<i>Perhubungan Darat Dalam Angka</i> (PDDA, 4 edisi)",
            "PDF, 4 berkas (±30 MB)",
            "Lapisan B (penyeberangan)",
        ],
        ["S09", "SK Dirjen Hubla trayek perintis TA 2023", "PDF, 1 berkas", "Lapisan B (perintis)"],
        [
            "S12",
            "OpenStreetMap Nominatim (geocoding pelabuhan)",
            "JSON <i>cache</i> (±1.700 kueri)",
            "Pemetaan pelabuhan",
        ],
        [
            "S21",
            "BPS <i>Perdagangan Antarwilayah Indonesia 2024</i>",
            "PDF 24 MB; 76 halaman peta dirender",
            "Lapisan C",
        ],
    ]
    cons = [
        [
            "Portal ATTN Barang Kemenhub tidak aktif",
            "Tidak ada matriks asal–tujuan kab/kota nasional",
            "Direkomendasikan permohonan PPID",
        ],
        [
            "Data sertifikat karantina tidak publik",
            "Tidak dapat dipakai",
            "Dicatat di <i>source inventory</i>",
        ],
        [
            "Situs BPS provinsi dan BPS SIG: tantangan anti-bot",
            "Tidak diakses otomatis",
            "Memakai PDF nasional dari salinan manual",
        ],
        [
            "JDIH Barantin HTTP 403; PPID Kemendagri TLS bermasalah",
            "Sumber dilewati",
            "Pembatasan dihormati, tidak dibobol",
        ],
        [
            "Lapisan teks PDF BPS tidak terbaca",
            "Nilai mitra dagang tidak dapat diekstrak otomatis",
            "Halaman dirender, ditranskripsi visual (VLM), validasi silang dua sisi",
        ],
        [
            "Kesalahan dalam publikasi BPS (kotak Sulawesi Tengah identik dengan Kalimantan Utara; kolom Lampiran 3 teracak)",
            "Lima catatan dikeluarkan",
            'Dipindahkan ke <font face="Courier">province_review.csv</font>',
        ],
        [
            "Pembatasan laju Nominatim (HTTP 503)",
            "Kueri tertunda",
            "Jeda 60 detik, <i>cache</i>, ≤ 1 permintaan/detik",
        ],
    ]
    parts.append(f"""
{H("s2", "2. Dataset mentah dan catatan proses pengumpulan")}
<p>Pengumpulan dilakukan pada 12–15 November 2026 dengan <i>pipeline</i> Python yang dapat dijalankan ulang (<font face="Courier">scripts/run_all.py</font>). Seluruh berkas mentah disimpan di <font face="Courier">data/raw/</font> dan tidak diubah setelah diunduh. Setiap pengambilan tercatat dalam log mesin: <font face="Courier">data/raw/download_log.csv</font> ({len(dl)} percobaan unduh dokumen, {dl_ok} berhasil dengan status HTTP 200, total ±{n(dl_mb)} MB, dengan SHA-256) dan <font face="Courier">data/raw/narrative/fetch_log.csv</font> ({len(fl)} percobaan pengambilan halaman berita). Penemuan sumber dilakukan lewat pencarian web dan penyisiran 51 portal CKAN dengan 13 kata kunci (1.313 hasil), menghasilkan inventaris 24 sumber (<font face="Courier">source_inventory.csv</font>).</p>
<p class="tcap">Tabel 1. Dataset mentah yang digunakan</p>
{table(["ID", "Sumber", "Bentuk di data/raw", "Peran"], raw_rows, widths=[7, 43, 28, 22])}
<p class="tcap">Tabel 2. Kendala pengumpulan dan penanganannya</p>
{table(["Kendala", "Dampak", "Penanganan"], cons, widths=[40, 28, 32])}
<p>Etika pengambilan data: hanya informasi publik yang diambil, laju permintaan dibatasi, hasil di-<i>cache</i> agar situs yang sama tidak diakses berulang, dan tidak ada CAPTCHA, autentikasi, atau pembatasan yang dilewati. Data bersifat wilayah administratif, sehingga tidak memuat data pribadi.</p>
""")

    # ---- 3 preprocessing ----
    parts.append(f"""
{H("s3", "3. Implementasi dan prapemrosesan data")}
<p>Prapemrosesan dilakukan oleh skrip pada <font face="Courier">scripts/</font> dan dijalankan berurutan oleh <font face="Courier">run_all.py</font>. Tabel 3 meringkas tahapan, sedangkan butir-butir di bawahnya menjelaskan tiga hal yang diminta: pembersihan, penyatuan entitas, dan pembentukan <i>edge list</i>.</p>
<p class="tcap">Tabel 3. Tahapan prapemrosesan</p>
{
        table(
            ["Tahap", "Skrip", "Hasil"],
            [
                [
                    "Ekstraksi tabel dan teks",
                    '<font face="Courier">extract_tables.py</font>, <font face="Courier">scrape_web.py</font>',
                    "Baris asal–tujuan Surabaya; ruas penyeberangan dan perintis; teks berita",
                ],
                [
                    "Ekstraksi klaim naratif",
                    '<font face="Courier">extract_trade_flows.py</font>',
                    "Klaim diekstrak dengan bantuan LLM, diterima hanya jika kutipan ditemukan kata per kata pada halaman tersimpan",
                ],
                [
                    "Ekstraksi visual peta BPS",
                    '<font face="Courier">render_paw_pages.py</font>, <font face="Courier">extract_paw_province.py</font>',
                    "227 nilai mitra dari 76 halaman peta",
                ],
                [
                    "Penyatuan entitas wilayah",
                    '<font face="Courier">normalize_regions.py</font>',
                    "Nama wilayah → kode Kemendagri 4 digit; pelabuhan → kab/kota",
                ],
                [
                    "Normalisasi komoditas",
                    '<font face="Courier">normalize_commodities.py</font>',
                    "Nama komoditas → kode HS 2022 (14 kode di lapisan A)",
                ],
                [
                    "Deduplikasi",
                    '<font face="Courier">deduplicate.py</font>',
                    "Laporan ganda untuk (asal, tujuan, komoditas, tahun) yang sama digabung",
                ],
                [
                    "Validasi dan ekspor",
                    '<font face="Courier">validate.py</font>, <font face="Courier">export_dataset.py</font>',
                    "172 pemeriksaan lulus; CSV, GEXF, GraphML",
                ],
            ],
            widths=[24, 33, 43],
        )
    }
<h2>3.1 Pembersihan</h2>
<ul>
<li>Data produksi, konsumsi, stok, dan rencana pengiriman ("akan didistribusikan") tidak diubah menjadi aliran perdagangan.</li>
<li>Volume tidak dijumlahkan antarlaporan dan tidak dibagi rata antarasal. Jika sumber hanya memberi volume gabungan semua asal, volume dikosongkan dan angka gabungan dicatat di <font face="Courier">edges_supplementary.csv</font>. Akibatnya hanya 7 dari 57 sisi lapisan A yang berbobot volume (ton).</li>
<li>Kesalahan ketik tidak ditebak: "Bitar" pada tabel Surabaya mungkin "Blitar", tetapi karena Blitar adalah nama kabupaten sekaligus kota, catatan itu dikirim ke berkas tinjauan.</li>
<li>Kesalahan dalam publikasi BPS ditandai dan dipisahkan ke <font face="Courier">province_review.csv</font> (5 catatan).</li>
</ul>
<h2>3.2 Penyatuan entitas (<i>entity resolution</i>)</h2>
<ul>
<li>Simpul diidentifikasi dengan kode Kemendagri empat digit (misalnya 3578 untuk Kota Surabaya) terhadap kerangka acuan 514 kabupaten/kota (416 kabupaten, 98 kota).</li>
<li>Nama dinormalisasi (singkatan "Kab.", "Kep.", "Adm.", ejaan lama) dan dicocokkan dengan daftar alias. Nama yang dipakai kabupaten sekaligus kota (Malang, Kediri, Blitar, Probolinggo, Magelang, Mojokerto, Cirebon) tidak ditebak.</li>
<li>Nama tempat di bawah kabupaten dipetakan ke kabupaten/kota induknya dengan alasan tertulis, misalnya Pasar Induk Kramat Jati → Kota Adm. Jakarta Timur, dan Batulicin → Kabupaten Tanah Bumbu.</li>
<li>Pelabuhan dipetakan ke kab/kota lewat Nominatim, dan hasilnya diterima hanya jika jarak garis lurus konsisten dengan jarak pelayaran resmi (≤ 1,15 × jarak resmi + 15 mil laut). Dari 1.155 nama pelabuhan, 587 teridentifikasi dengan yakin.</li>
</ul>
<h2>3.3 Pembentukan <i>edge list</i></h2>
<p>Hasilnya berupa daftar sisi (<i>edge list</i>) per lapisan, bukan matriks ketetanggaan (matriks dapat diturunkan dengan NetworkX). Seluruh sisi memiliki bukti pada <font face="Courier">edge_evidence.csv</font> (URL, penerbit, kutipan, tanggal akses). Tabel 4 menunjukkan jumlah catatan pada setiap tahap penyaringan.</p>
<p class="tcap">Tabel 4. Arus data dari kandidat ke sisi akhir</p>
{
        table(
            ["Lapisan", "Dikeluarkan ke berkas tinjauan", "Sisi akhir"],
            [
                [
                    "A: perdagangan kab/kota",
                    "64 catatan (nama ambigu, rencana pengiriman, asal impor, dan lain-lain)",
                    "57",
                ],
                [
                    "B: logistik",
                    "2.029 ruas (pelabuhan belum teridentifikasi atau jarak tidak konsisten)",
                    "233 (80 penyeberangan, 153 ruas perintis berarah)",
                ],
                [
                    "C: antarprovinsi",
                    "5 catatan (dugaan kesalahan publikasi, konflik cermin) dari 227 nilai mitra tercetak",
                    "183",
                ],
            ],
            widths=[24, 50, 26],
        )
    }
<p class="note">Total catatan pada <font face="Courier">extraction_review.csv</font> = 2.093 (64 perdagangan + 2.029 logistik); catatan lapisan C ada pada <font face="Courier">province_review.csv</font>.</p>
<p><b>Keputusan pemodelan lapisan A.</b> Satu sisi lapisan A adalah satu pasangan asal–tujuan untuk satu komoditas dan satu tahun, sehingga lapisan ini adalah <i>multigraph</i>: 57 sisi, tetapi hanya 25 pasangan asal–tujuan berbeda. Untuk metrik struktural (<i>degree</i>, sentralitas, komunitas), sisi paralel diringkas menjadi satu sisi per pasangan dengan bobot jumlah komoditas. Pada lapisan B, ruas penyeberangan (tak berarah) diperlakukan sebagai dua busur berlawanan sehingga 233 catatan menjadi 269 busur; proyeksi tak berarah memiliki 143 pasangan simpul. Pada lapisan C, 183 busur berarah berbobot nilai transaksi (Rp miliar).</p>
""")

    # ---- 4 structure ----
    def fm(x, d=4):
        return n(x, d)

    rowsS = [
        ["Jumlah simpul", n(sa["nodes"]), n(sb["nodes"]), n(sc["nodes"]), n(d_["nodes"])],
        [
            "Jumlah sisi (catatan asli)",
            f"{sa['multigraph_edges']} (komoditas)",
            f"{sb['edge_records']} (jalur)",
            "183",
            f"{d_['edges_records']}",
        ],
        [
            "Pasangan simpul berarah / tak berarah",
            f"{sa['edges_directed_pairs']} / {sa['edges_undirected_pairs']}",
            f"{sb['edges_directed_pairs']} / {sb['edges_undirected_pairs']}",
            f"{sc['edges_directed_pairs']} / {sc['edges_undirected_pairs']}",
            "–",
        ],
        [
            "<i>Density</i> (berarah)",
            fm(sa["density_directed"]),
            fm(sb["density_directed"]),
            fm(sc["density_directed"]),
            "–",
        ],
        [
            "<i>Density</i> (tak berarah)",
            fm(sa["density_undirected"]),
            fm(sb["density_undirected"]),
            fm(sc["density_undirected"]),
            "–",
        ],
        [
            "Komponen terhubung (lemah)",
            str(sa["components"]),
            str(sb["components"]),
            str(sc["components"]),
            str(d_["components"]),
        ],
        [
            "Ukuran komponen terbesar",
            f"{sa['giant_nodes']} ({n(100 * sa['giant_share'], 1)}%)",
            f"{sb['giant_nodes']} ({n(100 * sb['giant_share'], 1)}%)",
            f"{sc['giant_nodes']} (100%)",
            "65 (100%)",
        ],
        [
            "Diameter (komponen terbesar)",
            str(sa["diameter_giant"]),
            str(sb["diameter_giant"]),
            str(sc["diameter_giant"]),
            str(d_["diameter"]),
        ],
        [
            "Rata-rata panjang jalur (komp. terbesar)",
            n(sa["avg_path_giant"], 2),
            n(sb["avg_path_giant"], 2),
            n(sc["avg_path_giant"], 2),
            "–",
        ],
        [
            "Rata-rata <i>clustering coefficient</i>",
            n(sa["avg_clustering"], 3),
            n(sb["avg_clustering"], 3),
            n(sc["avg_clustering"], 3),
            "–",
        ],
        [
            "<i>Transitivity</i>",
            n(sa["transitivity"], 3),
            n(sb["transitivity"], 3),
            n(sc["transitivity"], 3),
            "–",
        ],
        [
            "Resiprositas",
            n(sa["reciprocity"], 3),
            n(sb["reciprocity"], 3),
            n(sc["reciprocity"], 3),
            "–",
        ],
        ["Periode data", "2016–2026 (campuran)", "2023", "2024", "campuran"],
    ]
    parts.append(f"""
{H("s4", "4. Deskripsi awal struktur jaringan")}
<p>Statistik dasar pada Tabel 5 dihitung dengan NetworkX {R["meta"]["networkx"]}. Diameter dan rata-rata panjang jalur dihitung pada komponen terbesar proyeksi tak berarah (tanpa bobot), karena ketiga lapisan tidak terhubung secara penuh kecuali C dan D.</p>
<p class="tcap">Tabel 5. Statistik dasar jaringan</p>
{table(["Ukuran", "A: perdagangan kab/kota", "B: logistik", "C: antarprovinsi", "D: dua tingkat"], rowsS, widths=[32, 20, 16, 16, 16], align=["left", "right", "right", "right", "right"])}
<p><b>Interpretasi.</b></p>
<ul>
<li><b>A</b> adalah kumpulan tiga komponen berbentuk bintang (<i>hub-and-spoke</i>): pemasok ke Jakarta Timur dan Surabaya (kedua hub tersambung lewat Lumajang dan Banyuwangi, sehingga satu komponen berisi 21 simpul), Manado ke tiga kepulauan Sulawesi Utara, dan Makassar ke Tanah Bumbu. <i>Clustering</i> bernilai 0 karena tidak ada segitiga: pemasok tidak saling berdagang dalam data. Resiprositas 0 karena setiap arus tercatat satu arah.</li>
<li><b>B</b> jarang (<i>density</i> 0,015) dan hampir berbentuk pohon: 16 komponen, komponen terbesar hanya 64 dari 137 simpul, diameter 18, serta {R["B"]["cut_vertices"]} titik artikulasi dan {R["B"]["bridges"]} jembatan dari 143 pasangan simpul. Resiprositas tinggi (0,937) wajar, karena penyeberangan dua arah dan hampir semua trayek perintis memiliki pasangan balik.</li>
<li><b>C</b> padat dan kecil-dunia: terhubung penuh, diameter 3, rata-rata jalur 1,89, <i>clustering</i> 0,521, resiprositas 0,557. Kepadatan ini sebagian dibentuk oleh desain data: setiap provinsi hanya melaporkan tiga mitra penjualan dan tiga mitra pembelian terbesar.</li>
<li><b>D</b> terhubung penuh (satu komponen) karena sisi <font face="Courier">part_of</font> menyambungkan tiga komponen kab/kota ke provinsi masing-masing; diameter 4.</li>
</ul>
""")

    # ---- 5 metrics ----
    def lv(L):
        x = R[L]["louvain"]
        return x

    com_rows = []
    for L, nm in (
        ("A", "A: perdagangan kab/kota"),
        ("B", "B: logistik"),
        ("C", "C: antarprovinsi"),
    ):
        x = R[L]["louvain"]
        g = R[L].get("girvan_newman")
        com_rows.append(
            [
                nm,
                str(x["n"]),
                n(x["modularity"], 3),
                f"{n(x['modularity_seed_mean'], 3)} ± {n(x['modularity_seed_sd'], 3)}",
                (f"{g['n']} / {n(g['modularity'], 3)}" if g else "–"),
                ", ".join(str(s) for s in x["sizes"][:6]) + (" ..." if len(x["sizes"]) > 6 else ""),
            ]
        )
    pr_rows = []
    for L in "ABC":
        pr = R[L]["centrality"]["pagerank"][:5]
        pr_rows.append([L, "; ".join(f"{E(nm)} ({n(v, 3)})" for nm, v in pr)])
    pl_rows = []
    for L, nm in (("B", "B: logistik"), ("C", "C: antarprovinsi")):
        pl = R[L]["powerlaw"]
        dmax = max(int(k) for k in R[L]["degree_hist"].keys())
        pl_rows.append([nm, str(dmax), n(pl[0], 2), str(pl[1]), str(pl[2]), n(pl[3], 3)])
    parts.append(f"""
{H("s5", "5. Perhitungan metrik awal")}
<p><b>Cara menghitung.</b> <i>Degree</i> adalah <i>degree centrality</i> pada proyeksi tak berarah (pasangan simpul, bobot diabaikan). <i>Closeness</i> memakai bentuk Wasserman–Faust yang aman untuk graf tidak terhubung. <i>Betweenness</i> dinormalisasi. <i>Eigenvector</i> dihitung pada proyeksi tak berarah. <i>PageRank</i> dihitung pada graf berarah berbobot (faktor redaman 0,85, implementasi iterasi pangkat sendiri karena SciPy tidak dipasang). Komunitas dideteksi dengan Louvain (<i>seed</i> 42, resolusi 1,0, bobot bila ada) pada proyeksi tak berarah; Girvan–Newman dipakai sebagai pembanding dengan pencarian hingga 20 komunitas.</p>
<h2>5.1 Sepuluh simpul teratas</h2>
<p class="tcap">Tabel 6. Lapisan A: perdagangan komoditas kabupaten/kota (27 simpul)</p>
{top_table("A")}
<p class="tcap">Tabel 7. Lapisan B: konektivitas logistik (137 simpul)</p>
{top_table("B")}
<p class="tcap">Tabel 8. Lapisan C: perdagangan antarprovinsi 2024 (38 simpul)</p>
{top_table("C")}
<p class="tcap">Tabel 9. PageRank (lima teratas, graf berarah berbobot)</p>
{table(["Lapisan", "Simpul teratas (nilai PageRank)"], pr_rows, widths=[10, 90])}
<p>Daftar lengkap sepuluh simpul teratas untuk <i>degree</i> masuk dan keluar, serta <i>strength</i> (lapisan A dan C), tersimpan di <font face="Courier">reports/stage2/layer_[A|B|C]_top10.csv</font>.</p>
<p><b>Interpretasi.</b></p>
<ul>
<li><b>A:</b> Jakarta Timur (Pasar Induk Kramat Jati) dan Surabaya memimpin semua ukuran. Ini sebagian besar cerminan cara data dikumpulkan: tabel Surabaya dan berita pasokan Jakarta adalah sumber terbuka yang tersedia, sehingga kedua kota tampak sebagai hub. Lumajang dan Banyuwangi memiliki <i>betweenness</i> tinggi hanya karena menjadi penyambung dua hub (pemasok keduanya).</li>
<li><b>B:</b> Titik <i>degree</i> tertinggi hanya 6 (Bintan dan Kepulauan Selayar), jauh dari sifat hub besar. <i>Betweenness</i> tertinggi (Banggai Laut, Muna, Kepulauan Sula, Selayar, Bau-Bau) menunjukkan koridor laut Sulawesi–Maluku Utara sebagai penyambung wilayah. <i>Eigenvector</i> memuncak di gugus Kepulauan Riau (Bintan, Tanjung Pinang, Natuna), karena pada graf tidak terhubung vektor eigen terkonsentrasi pada gugus yang paling padat, sehingga ukuran ini kurang informatif untuk B.</li>
<li><b>C:</b> DKI Jakarta (<i>degree</i> 0,865, <i>betweenness</i> 0,461) dan Jawa Timur adalah hub utama. Berdasarkan bobot, penerima terbesar adalah Jawa Barat (Rp248,0 triliun), DKI Jakarta (Rp235,9 triliun), dan Jawa Timur (Rp211,3 triliun). Pengirim terbesar adalah DKI Jakarta (Rp422,5 triliun), Sumatera Utara (Rp205,5 triliun), dan Banten (Rp132,9 triliun). Tiga penerima teratas menyerap {n(100 * R["C"]["top3_in_share"], 1)}% dari total nilai sisi, dan koefisien Gini <i>in-strength</i> {n(R["C"]["gini_in_strength"], 2)} menunjukkan konsentrasi tinggi. Total Rp{n(R["C"]["total_value_idr_bn"] / 1000, 0)} triliun adalah jumlah sisi yang tercetak (tiga mitra teratas), bukan total perdagangan nasional.</li>
</ul>
<h2>5.2 Deteksi komunitas</h2>
<p class="tcap">Tabel 10. Louvain dan Girvan–Newman</p>
{table(["Lapisan", "Komunitas Louvain", "Modularity", "Rerata ± SD, 20 seed", "GN: komunitas / modularity", "Ukuran komunitas (terbesar)"], com_rows, widths=[19, 11, 11, 20, 18, 21])}
<ul>
<li><b>A:</b> modularity 0,674 dengan empat komunitas. Girvan–Newman memberi partisi identik. Komunitas ini pada dasarnya mengikuti struktur komponen dan pemisahan dua lingkungan pasok (Jakarta Timur: 11 simpul; Surabaya: 10 simpul), sehingga bukan temuan struktur yang kuat.</li>
<li><b>B:</b> 20 komunitas, modularity 0,869 (stabil, SD 0,002); Girvan–Newman dengan batas 20 komunitas memberi nilai hampir sama (0,869). Kemurnian pulau 76,6%: sebagian besar komunitas berada di satu kelompok pulau, tetapi pemisahan mengikuti koridor pelayaran, bukan batas pulau semata.</li>
<li><b>C:</b> Louvain memberi empat komunitas dengan modularity 0,336, sedangkan Girvan–Newman hanya 0,105. Selisih besar ini menandakan struktur komunitas yang lemah dan sensitif pada algoritma. Komunitas Louvain tidak sejalan dengan pulau (kemurnian pulau 50%); misalnya DKI Jakarta, Jawa Barat, Banten, dan Sumatera bagian selatan berada dalam satu komunitas. Karena data hanya memuat tiga mitra teratas, hasil ini perlu dibaca hati-hati.</li>
</ul>
<h2>5.3 Distribusi derajat dan pola <i>scale-free</i></h2>
<p>Gambar 1 menampilkan distribusi derajat kumulatif komplementer (CCDF) pada skala log–log. Tabel 11 memuat penyesuaian hukum pangkat (estimasi kemungkinan maksimum diskret dengan pemilihan <i>x</i><sub>min</sub> berdasarkan jarak Kolmogorov–Smirnov).</p>
{fig("fig_degree.png", 420, "Gambar 1. Distribusi derajat (CCDF, skala log–log) pada lapisan A, B, dan C.")}
<p class="tcap">Tabel 11. Penyesuaian hukum pangkat (proyeksi tak berarah)</p>
{table(["Lapisan", "Derajat maksimum", "Eksponen α", "x_min", "Simpul pada ekor", "Jarak KS"], pl_rows, widths=[22, 16, 14, 12, 20, 16], align=["left", "right", "right", "right", "right", "right"])}
<p><b>Kesimpulan awal: ketiga jaringan tidak dapat disebut <i>scale-free</i>.</b> Lapisan A hanya memiliki 27 simpul dan dua hub dominan sehingga bentuk distribusinya ditentukan oleh desain pengumpulan; penyesuaian tidak dilakukan karena data terlalu sedikit. Lapisan B memiliki derajat maksimum 6 sehingga jangkauan nilainya terlalu sempit untuk klaim hukum pangkat, dan batas fisik pelabuhan membatasi derajat. Lapisan C memiliki ekor yang berat (DKI Jakarta dan Jawa Timur), tetapi hanya 28 simpul pada ekor dan batas "tiga mitra teratas" mengubah bentuk distribusi. Penyesuaian dilakukan tanpa uji perbandingan dengan distribusi alternatif (misalnya lognormal), sehingga ini hanya indikasi awal; uji lengkap akan dilakukan pada laporan akhir.</p>
""")

    # ---- 6 visualization ----
    parts.append(f"""
{H("s6", "6. Visualisasi awal")}
<p>Visualisasi dibuat dengan NetworkX dan Matplotlib (<font face="Courier">scripts/stage2_analysis.py</font>). Warna simpul menunjukkan komunitas Louvain dan ukuran simpul menunjukkan <i>degree</i>. Berkas GEXF/GraphML untuk Gephi telah tersedia di <font face="Courier">data/processed/graphs/</font>; peta interaktif dua tingkat tersedia pada <font face="Courier">reports/province_network.html</font>. Visualisasi final dengan Gephi dijadwalkan untuk laporan akhir.</p>
{fig("fig_network_C.png", 438, "Gambar 2. Lapisan C (antarprovinsi 2024), posisi simpul = koordinat ibu kota provinsi; ketebalan sisi = log nilai transaksi.")}
{fig("fig_network_A.png", 438, "Gambar 3. Lapisan A (perdagangan komoditas kab/kota), tata letak <i>spring</i> per komponen; ketebalan sisi = jumlah komoditas.")}
{fig("fig_network_B.png", 438, "Gambar 4. Lapisan B (konektivitas logistik 2023), tata letak <i>spring</i>; sisi tak berarah untuk kejelasan.")}
<p><b>Interpretasi.</b> Gambar 2 memperlihatkan pusat Jawa (DKI Jakarta, Jawa Barat, Jawa Timur) sebagai simpul terbesar dengan sisi dari seluruh nusantara, sesuai dengan pola yang dikenal pada perdagangan antarwilayah Indonesia. Gambar 3 memperlihatkan jelas bahwa lapisan A berupa bintang yang berpusat pada tempat dengan data terbuka (artefak pengumpulan). Gambar 4 menunjukkan struktur logistik berupa rantai dan gugus yang terpisah, dengan sedikit penghubung antar pulau.</p>
""")

    # ---- 7 datasheet ----
    parts.append(f"""
{H("s7", "7. Draf datasheet")}
<p>Draf berikut mengikuti butir datasheet yang disyaratkan. Butir motivasi, komposisi, dan proses pengumpulan telah terisi; prapemrosesan dan penggunaan telah terisi sebagian; distribusi dan pemeliharaan masih berupa rencana. Versi lengkap dalam format PDF (<font face="Courier">reports/datasheet.pdf</font>) akan dimutakhirkan pada Tahap 3.</p>
<h2>7.1 Motivasi</h2>
<p>Dataset dibuat untuk menjawab: wilayah mana yang menjadi hub distribusi, apakah wilayah membentuk komunitas dagang, simpul dan jalur mana yang rentan, dan apakah konektivitas logistik sejalan dengan arus dagang. Jaringan ini belum tersedia karena data resmi tersebar di dokumen yang tidak berbentuk jaringan (peta pada PDF BPS yang tidak dapat dibaca mesin, tabel PDF Kemenhub, berita instansi), dan satu-satunya matriks asal–tujuan nasional (ATTN Barang Kemenhub) tidak dapat diakses publik.</p>
<h2>7.2 Komposisi</h2>
<ul>
<li><b>Simpul:</b> satu kabupaten/kota (kode Kemendagri 4 digit; kerangka acuan 514 wilayah); pada lapisan C satu provinsi (38). Atribut: <font face="Courier">id, region_name, region_code, region_type, island_group</font>; pada graf dua tingkat ditambah <font face="Courier">level, parent_province, lon, lat</font>.</li>
<li><b>Sisi:</b> hubungan berarah asal → tujuan untuk satu komoditas dan satu tahun (A, 57 sisi, 25 pasangan), jalur angkutan (B, 233 catatan), atau nilai transaksi antarprovinsi (C, 183 sisi). Atribut A dan C: 14 kolom (komoditas HS 2022, volume, nilai, tahun, halaman sumber, jenis sumber, tingkat keyakinan); atribut B: frekuensi layanan, penumpang, kendaraan, jarak resmi.</li>
<li><b>Data hilang:</b> volume hanya ada pada 7 dari 57 sisi lapisan A (sisanya hanya memiliki volume gabungan yang sengaja tidak dibagi); lapisan A tidak memiliki nilai (rupiah); lapisan C hanya memuat tiga mitra terbesar per provinsi sehingga bukan matriks lengkap.</li>
<li><b>Rentang waktu:</b> A: 2016–2026 (2016: 6; 2021: 18; 2023: 1; 2025: 25; 2026: 7 sisi); B: 2023; C: 2024.</li>
</ul>
<h2>7.3 Proses pengumpulan</h2>
<p>Sumber: Open Data Surabaya (API CKAN), berita resmi instansi pemerintah, PDF Kemenhub (PDDA 2023, SK trayek perintis TA 2023), PDF BPS <i>Perdagangan Antarwilayah Indonesia 2024</i>, OpenStreetMap Nominatim, dan kode wilayah Kemendagri. Waktu pengambilan: 12–15 November 2026. Alat: Python (<font face="Courier">requests</font>, BeautifulSoup, pdfplumber, PyMuPDF, NetworkX, pandas), bantuan LLM untuk ekstraksi klaim naratif dan transkripsi visual halaman peta (diverifikasi otomatis dan lintas dua sumber). Seluruh kegagalan akses tercatat pada log.</p>
<h2>7.4 Prapemrosesan (draf)</h2>
<p>Pembersihan, penyatuan entitas, deduplikasi, dan pembobotan dijelaskan pada Bagian 3. Seluruh catatan yang dikeluarkan (2.093 + 5) tersimpan pada berkas tinjauan, tidak dihapus.</p>
<h2>7.5 Penggunaan, distribusi, dan pemeliharaan (rencana)</h2>
<p>Penggunaan yang sesuai: analisis struktur jaringan, hub dan kerentanan antarwilayah. Penggunaan yang tidak sesuai: menganggap lapisan A sebagai cerminan perdagangan nasional atau satu tahun tertentu, atau menjumlahkan bobot antarlapisan. Lisensi yang direncanakan: CC BY 4.0 untuk dataset, dengan koordinat dari OpenStreetMap tetap berlisensi ODbL. Deposit ke Zenodo atau Mendeley Data direncanakan setelah laporan akhir. Keterbatasan dan bias dibahas pada Bagian 8.</p>
""")

    # ---- 8 findings ----
    parts.append(f"""
{H("s8", "8. Temuan awal dan catatan perbaikan")}
<h2>8.1 Temuan awal</h2>
<ol>
<li><b>Hub lapisan A adalah artefak pengumpulan.</b> Jakarta Timur dan Surabaya menjadi hub karena data tentang keduanya paling tersedia, bukan karena bukti bahwa merekalah satu-satunya hub nasional. Analisis sentralitas pada A hanya valid sebagai deskripsi sampel, bukan struktur nasional.</li>
<li><b>Konsentrasi tinggi di tingkat provinsi.</b> Pada lapisan C, DKI Jakarta dan Jawa Timur mendominasi (degree 0,865 dan 0,649; tiga penerima teratas menyerap 46,8% nilai sisi), dan jaringan sangat dekat (diameter 3). Rantai pasok antarprovinsi bergantung pada Jawa.</li>
<li><b>Logistik rapuh secara struktural.</b> Lapisan B hampir berbentuk pohon: 55 titik artikulasi dan 80 jembatan, dan hanya 46,7% simpul berada dalam komponen terbesar. Koridor Sulawesi–Maluku Utara (Banggai Laut, Muna, Kepulauan Sula, Selayar, Bau-Bau) memiliki <i>betweenness</i> tertinggi.</li>
<li><b>Komunitas dagang antarprovinsi tidak mengikuti pulau.</b> Kemurnian pulau 50% dan modularity Louvain hanya 0,336 (Girvan–Newman 0,105): struktur komunitas lemah dan bergantung pada algoritma.</li>
<li><b>Tidak ada bukti <i>scale-free</i></b> pada ketiga lapisan (Bagian 5.3).</li>
<li><b>Kecocokan lintas sumber.</b> Dari lima pasangan provinsi yang tersirat dari sisi kab/kota yang melintasi batas provinsi, empat juga tercatat pada publikasi BPS; pasangan kelima tidak bertentangan, hanya bukan tiga mitra teratas.</li>
</ol>
<h2>8.2 Keterbatasan dan potensi bias</h2>
<ul>
<li><b>Ukuran A di bawah minimum</b> (27/57 dari 200/500); diajukan untuk persetujuan dosen sesuai ketentuan umum nomor 4.</li>
<li><b>Bias liputan:</b> A terkonsentrasi pada pemasok Jakarta dan Surabaya serta Sulawesi Utara; tidak ada simpul di Sumatra, Bali–Nusa Tenggara, Maluku, dan Papua. Daerah dengan portal data terbuka dan humas aktif lebih sering muncul.</li>
<li><b>Tahun campuran pada A</b> (2016–2026), sehingga A bukan <i>snapshot</i>. Lapisan B (2023) dan C (2024) juga berbeda tahun.</li>
<li><b>Pemangkasan "tiga teratas" pada C</b> membuat <i>degree</i> dan kepadatan sebagian merupakan artefak desain; nilai rupiah (Rp) pada C bukan total perdagangan.</li>
<li><b>Transkripsi visual</b> peta BPS dapat salah; 37 sisi dikonfirmasi oleh dua provinsi (<i>High</i>), 146 hanya satu sisi (<i>Medium</i>).</li>
<li><b>Bobot tidak sebanding</b> antarlapisan (ton, perjalanan per tahun, Rp miliar); metrik dihitung per lapisan.</li>
<li><b>Girvan–Newman dibatasi</b> hingga 20 komunitas, sehingga pada B nilai optimal sebenarnya mungkin sedikit berbeda.</li>
</ul>
<h2>8.3 Catatan perbaikan dan rencana Tahap 3</h2>
<table class="t"><tr><th width="4%" style="width:4%">#</th><th width="46%" style="width:46%">Perbaikan</th><th width="50%" style="width:50%">Rencana</th></tr>
<tr><td style="width:4%">1</td><td style="width:46%">Perluas lapisan A agar mendekati 200/500 dan kurangi bias hub</td><td>Ajukan permohonan PPID untuk matriks ATTN Barang atau data sertifikat karantina domestik; telusuri portal data terbuka pemda lain; pulihkan sebagian dari 64 catatan tinjauan A dengan verifikasi manual.</td></tr>
<tr><td>2</td><td>Pulihkan jalur logistik yang gagal teridentifikasi</td><td>Perbaiki lokasi pelabuhan secara manual untuk sebagian dari 2.029 ruas pada <font face="Courier">extraction_review.csv</font>.</td></tr>
<tr><td>3</td><td>Tahun campuran pada lapisan A</td><td>Sediakan analisis per periode (2021, 2025–2026) dan tandai kolom <font face="Courier">year</font> sebagai <i>timestamp</i> pada <font face="Courier">edges.csv</font>.</td></tr>
<tr><td>4</td><td>Dampak pemangkasan "tiga teratas" pada C</td><td>Lakukan analisis sensitivitas (hapus simpul teratas, bandingkan metrik berbobot dengan tak berbobot) dan laporkan sebagai batasan.</td></tr>
<tr><td>5</td><td>Analisis lebih dalam sesuai rumusan masalah</td><td>Titik artikulasi dan simulasi penghapusan simpul (kerentanan), asortativitas menurut kelompok pulau, tumpang tindih lapisan B dengan A dan C, serta perbandingan Louvain dengan Leiden.</td></tr>
<tr><td>6</td><td>Reproduksibilitas</td><td>Ubah <font face="Courier">stage2_analysis.py</font> menjadi <i>notebook</i> .ipynb dengan versi pustaka tercatat; visualisasi final dengan Gephi (<i>layout</i> peta).</td></tr>
<tr><td>7</td><td>Dokumentasi</td><td>Lengkapi datasheet (prapemrosesan, penggunaan, distribusi, pemeliharaan), README dwibahasa, dan <font face="Courier">metadata.json</font> sesuai struktur berkas standar; tentukan lapisan yang diserahkan sebagai <font face="Courier">edges.csv</font> utama.</td></tr>
</table>
<p style="margin-top:8pt">Seluruh <i>script</i> dan hasil Tahap 2 dapat dijalankan ulang: <font face="Courier">python scripts/stage2_analysis.py</font>, lalu <font face="Courier">python scripts/build_stage2_report.py</font>.</p>
""")

    # ---- 9 references + lampiran ----
    parts.append(f"""
{H("s9", "9. Daftar pustaka")}
<ol class="small">
<li>Badan Pusat Statistik. (2024). <i>Perdagangan Antarwilayah Indonesia 2024</i>. Jakarta: BPS.</li>
<li>Broido, A. D., dan Clauset, A. (2019). Scale-free networks are rare. <i>Nature Communications</i>, 10, 1017.</li>
<li>Gebru, T., Morgenstern, J., Vecchione, B., Vaughan, J. W., Wallach, H., Daumé III, H., dan Crawford, K. (2021). Datasheets for datasets. <i>Communications of the ACM</i>, 64(12), 86–92.</li>
<li>Traag, V. A., Waltman, L., dan van Eck, N. J. (2019). From Louvain to Leiden: guaranteeing well-connected communities. <i>Scientific Reports</i>, 9, 5233.</li>
<li>Kementerian Perhubungan, Ditjen Perhubungan Darat. (2023). <i>Perhubungan Darat Dalam Angka 2023</i>. Jakarta: Kemenhub.</li>
</ol>
<p class="note">Catatan: ketentuan mengharuskan minimal 5 pustaka buku/jurnal/prosiding yang terbit setelah 2018. Daftar ini baru memuat tiga rujukan ilmiah (butir 2–4) ditambah dua dokumen resmi; pustaka tambahan (misalnya tentang rantai pasok dan jaringan perdagangan) akan dilengkapi pada laporan akhir.</p>
{H("s10", "Lampiran. Bukti pelaksanaan responsi dengan AsDos")}
<p>[Tempelkan bukti responsi dengan AsDos di sini: tanggal responsi, nama AsDos, dan tangkapan layar atau catatan hasil responsi.]</p>
""")
    return "".join(parts)


def build(path, toc_pages):
    tmp = Path(tempfile.mkdtemp())
    for f in ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"):
        shutil.copy(FONTS / f, tmp / f)
    for f in S2.glob("*.png"):
        shutil.copy(f, tmp / f.name)
    arc = pymupdf.Archive(str(tmp))
    story = pymupdf.Story(html=body(toc_pages), user_css=CSS, archive=arc)
    mb = pymupdf.paper_rect("a4")
    where = mb + (85, 72, -72, -64)
    pos = {}

    def rectfn(rect_num, filled):
        return mb, where, None

    def recorder(elpos):
        if elpos.open_close & 1 and elpos.id:
            pos[elpos.id] = elpos.page_num

    writer = pymupdf.DocumentWriter(str(path))
    story.write(writer, rectfn, recorder)
    writer.close()
    return pos


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmpout = OUT.with_suffix(".tmp.pdf")
    pos = build(tmpout, {})
    toc = {k: str(v) for k, v in pos.items()}
    pos2 = build(tmpout, toc)
    if {k: str(v) for k, v in pos2.items()} != toc:
        build(tmpout, {k: str(v) for k, v in pos2.items()})
    # page numbers (cover has none)
    doc = pymupdf.open(str(tmpout))
    for i, page in enumerate(doc):
        if i == 0:
            continue
        page.insert_text(
            (pymupdf.paper_rect("a4").width / 2 - 4, pymupdf.paper_rect("a4").height - 40),
            str(i + 1),
            fontsize=11,
            fontfile=str(FONTS / "times.ttf"),
            fontname="tnr",
        )
    doc.save(str(OUT), garbage=3, deflate=True)
    doc.close()
    tmpout.unlink()
    print("pages:", len(pymupdf.open(str(OUT))), "->", OUT)


if __name__ == "__main__":
    main()
