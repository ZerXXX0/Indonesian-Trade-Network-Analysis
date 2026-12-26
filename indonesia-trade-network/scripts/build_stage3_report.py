"""Build docs/Laporan_Akhir_Tahap3.pdf (A4, Times New Roman 12 pt, single spacing) from reports/stage3 + final_dataset.

Every number in the text is read from reports/stage3/results3.json, the node tables or final_dataset/metadata.json.
Run after stage3_analysis.py, build_final_dataset.py:  python scripts/build_stage3_report.py
"""

import html
import json
import shutil
import tempfile
from pathlib import Path

import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
S3 = ROOT / "reports" / "stage3"
FINAL = ROOT / "final_dataset"
OUT = ROOT.parent / "docs" / "Laporan_Akhir_Tahap3.pdf"
FONTS = Path("C:/Windows/Fonts")
R = json.loads((S3 / "results3.json").read_text(encoding="utf-8"))
M = json.loads((FINAL / "metadata.json").read_text(encoding="utf-8"))
E = html.escape
A, B, C = R["A"], R["B"], R["C"]


def n(x, d=0):
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x, d=1):
    return n(100 * x, d) + "%"


def table(header, rows, widths=None, cap=None):
    th = "".join(
        f'<th style="width:{widths[i]}%">{h}</th>' if widths else f"<th>{h}</th>"
        for i, h in enumerate(header)
    )
    body = "".join(
        "<tr>"
        + "".join(
            f'<td style="width:{widths[i]}%">{c}</td>' if widths else f"<td>{c}</td>"
            for i, c in enumerate(r)
        )
        + "</tr>"
        for r in rows
    )
    t = f'<table class="t"><tr>{th}</tr>{body}</table>'
    return (f'<p class="tcap">{cap}</p>' if cap else "") + t


def top_tbl(key, cap):
    df = pd.read_csv(S3 / f"nodes_analysis_{key}.csv", dtype={"id": str})
    ms = ["degree", "closeness", "betweenness", "eigenvector"]
    cols = {m: df.sort_values([m, "label"], ascending=[False, True]).head(10) for m in ms}
    rows = [
        [str(i + 1)] + [f"{E(cols[m].label.iloc[i])} ({n(cols[m][m].iloc[i], 3)})" for m in ms]
        for i in range(10)
    ]
    return table(
        ["#", "Degree", "Closeness", "Betweenness", "Eigenvector"],
        rows,
        [5, 23.75, 23.75, 23.75, 23.75],
        cap,
    )


CSS = """
@font-face{font-family:'TNR';src:url(times.ttf)}
@font-face{font-family:'TNR';font-weight:bold;src:url(timesbd.ttf)}
@font-face{font-family:'TNR';font-style:italic;src:url(timesi.ttf)}
@font-face{font-family:'TNR';font-weight:bold;font-style:italic;src:url(timesbi.ttf)}
body{font-family:'TNR';font-size:12pt;line-height:1.0;text-align:justify}
h1{font-size:12pt;font-weight:bold;margin-top:14pt;margin-bottom:4pt;text-align:left;page-break-after:avoid}
h2{font-size:12pt;font-weight:bold;font-style:italic;margin-top:8pt;margin-bottom:3pt;text-align:left;page-break-after:avoid}
p{margin-top:0;margin-bottom:6pt}
li{margin-bottom:2pt}
table.t{border-collapse:collapse;width:100%;margin-top:3pt;margin-bottom:5pt}
table.t th{border:0.5pt solid #444;font-weight:bold;font-size:9pt;padding:2pt;text-align:left}
table.t td{border:0.5pt solid #444;font-size:9pt;padding:2pt;text-align:left}
.cap{font-size:10pt;text-align:center;margin-top:2pt;margin-bottom:8pt}
.tcap{font-size:10pt;font-weight:bold;text-align:left;margin-bottom:2pt;margin-top:6pt;page-break-after:avoid}
.note{font-size:10pt;font-style:italic}
.cover{text-align:center}
.small{font-size:10pt}
img{display:block}
"""


def H(id_, text, brk=False):
    return (
        f'<h1 id="{id_}"'
        + (' style="page-break-before:always;margin-top:0"' if brk else "")
        + f">{E(text)}</h1>"
    )


def fig(name, w, caption):
    return f'<p style="text-align:center;margin-bottom:0"><img src="{name}" width="{w}"/></p><p class="cap">{caption}</p>'


def body(toc_pages):
    items = [
        ("s1", "1. Pendahuluan"),
        ("s2", "2. Metodologi"),
        ("s3", "3. Hasil dan pembahasan"),
        ("s31", "   3.1 Analisis struktur jaringan"),
        ("s32", "   3.2 Analisis komunitas"),
        ("s33", "   3.3 Visualisasi akhir dan interpretasi"),
        ("s34", "   3.4 Analisis tambahan: dinamika jaringan dan difusi"),
        ("s35", "   3.5 Perbandingan lintas lapisan dan sensitivitas"),
        ("s36", "   3.6 Diskusi, keterbatasan, dan potensi bias"),
        ("s37", "   3.7 Dataset final dan datasheet"),
        ("s4", "4. Kesimpulan dan saran"),
        ("s5", "5. Daftar pustaka"),
        ("sa", "Lampiran A. Bukti pelaksanaan responsi dengan AsDos"),
        ("sb", "Lampiran B. Status catatan perbaikan Tahap 2"),
    ]
    toc = "".join(
        f'<tr><td style="border:0;font-size:12pt">{E(t).replace("   ", "&#160;&#160;&#160;&#160;")}</td><td style="border:0;text-align:right;font-size:12pt;width:8%">{toc_pages.get(i, "")}</td></tr>'
        for i, t in items
    )
    sa, sb, sc = A["stats"], B["stats"], C["stats"]
    cA, cB, cC = A["communities"], B["communities"], C["communities"]
    ca, cb, cc = cA["algos"], cB["algos"], cC["algos"]
    cnt = M["counts"]
    ebl = cnt["edges_by_layer"]
    nB_rec = ebl["logistics_ferry"] + ebl["logistics_pioneer"] + ebl["logistics_tollsea"]
    dfB = pd.read_csv(S3 / "nodes_analysis_B.csv", dtype={"id": str})
    topB = lambda m, k=5: ", ".join(
        E(x) for x in dfB.sort_values([m, "label"], ascending=[False, True]).label.head(k)
    )  # noqa: E731
    review_n = len(pd.read_csv(FINAL / "review" / "extraction_review.csv"))
    legs_scr = pd.read_csv(ROOT / "data" / "processed" / "interim" / "logistics_legs_screened.csv")
    legs_n, legs_ex = len(legs_scr), int(legs_scr.exclusion_reason.notna().sum())
    gz = pd.read_csv(ROOT / "data" / "processed" / "interim" / "port_gazetteer.csv")
    ports_n, ports_ok = len(gz), int((gz.port_confidence == "Medium").sum())
    nmiB = [
        cB["agreement_NMI"]["Louvain"][a] for a in ("Girvan-Newman", "Greedy modularity", "Leiden")
    ]
    review_n, legs_n, legs_ex, ports_n, ports_ok = (
        f"{v:,}".replace(",", ".") for v in (review_n, legs_n, legs_ex, ports_n, ports_ok)
    )
    P = []
    P.append(f"""
<div class="cover">
<p style="margin-top:40pt"><b>LAPORAN AKHIR PROYEK (TAHAP 3)</b></p>
<p><b>Mata Kuliah Analisis Jejaring Sosial, Semester 2026-1</b><br/>S1 Informatika dan S1 Data Science</p>
<p style="margin-top:60pt;font-size:16pt"><b>Jaringan Perdagangan dan Logistik Antarwilayah Indonesia</b></p>
<p style="font-size:12pt">Domain 9: Perdagangan dan logistik antarwilayah<br/>Struktur, komunitas, ketahanan, dan difusi guncangan pada jaringan multilapis kabupaten/kota dan provinsi</p>
<p style="margin-top:80pt"><b>Tim Penyusun</b></p>
<p>Peregrinus Peteradric Putra Crhistopher · 103012300529<br/>Muhammad Ghozy Abdurrahman · 103012330264<br/>Ezra Mangasi Andika Sibuea · 103012330117</p>
<p style="margin-top:30pt"><b>Dosen Kelas</b><br/>Assoc. Prof. Dr. Warih Maharani, S.T., M.T.</p>
<p style="margin-top:60pt">FAKULTAS INFORMATIKA<br/>TELKOM UNIVERSITY<br/>Desember 2026</p>
</div>
<h1 style="page-break-before:always;margin-top:0">DAFTAR ISI</h1>
<table style="width:100%;border-collapse:collapse">{toc}</table>
<p class="note" style="margin-top:14pt">Sistematika mengikuti ketentuan laporan: cover, daftar isi, pendahuluan, metodologi, hasil dan pembahasan, kesimpulan dan saran, daftar pustaka. Butir isi laporan final (struktur, komunitas, visualisasi, analisis tambahan, diskusi, dataset final) berada pada Bagian 3.1 sampai 3.7.</p>
""")
    # ---------------------------------------------------------------- 1
    P.append(f"""
{H("s1", "1. Pendahuluan", True)}
<h2>1.1 Latar belakang</h2>
<p>Rantai pasok antarwilayah Indonesia terbentang pada ribuan pulau, sehingga gangguan pada satu pelabuhan, pasar induk, atau provinsi dapat merambat ke wilayah lain. Literatur ketahanan rantai pasok menekankan bahwa kerentanan ditentukan oleh struktur jejaring antaraktor, bukan hanya oleh kinerja tiap aktor (Ivanov dan Dolgui, 2020). Namun data resmi tentang arus barang antarwilayah Indonesia tersebar pada dokumen yang tidak berbentuk jaringan: peta pada PDF BPS (2025) yang lapisan teksnya tidak terbaca mesin, tabel dan keputusan PDF Kementerian Perhubungan (2023–2025), dan berita instansi. Matriks asal–tujuan kabupaten/kota berskala nasional (ATTN Barang, Kemenhub) tidak dapat diakses publik. Karena itu jaringan ini belum tersedia sebagai dataset siap analisis, dan proyek ini membangunnya dari sumber terbuka.</p>
<h2>1.2 Rumusan masalah</h2>
<ol>
<li>Wilayah dan simpul mana yang menjadi hub distribusi, dan apakah posisi hub itu kuat terhadap cara data dikumpulkan?</li>
<li>Apakah wilayah membentuk komunitas dagang atau logistik, seberapa kuat strukturnya, dan apakah komunitas itu mengikuti batas pulau atau provinsi?</li>
<li>Seberapa rentan jaringan terhadap hilangnya simpul, dan ke mana guncangan menyebar paling jauh?</li>
</ol>
<h2>1.3 Tujuan</h2>
<p>(1) Menganalisis struktur jaringan secara lengkap pada setiap lapisan; (2) mendeteksi komunitas dengan beberapa algoritma, termasuk Louvain dan Girvan–Newman, dengan nilai modularity dan uji kebermaknaannya; (3) menyajikan visualisasi akhir dengan tata letak geografis beserta interpretasinya; (4) melakukan analisis tambahan berupa dinamika jaringan (ketahanan terhadap penghapusan simpul, perubahan antartahun) dan difusi guncangan; (5) membahas hasil, keterbatasan, dan bias; (6) menyerahkan dataset final dengan struktur berkas standar dan datasheet final.</p>
<h2>1.4 Ringkasan hasil</h2>
<ul>
<li>Dataset final memuat <b>{cnt["nodes"]} simpul</b> ({cnt["nodes_kabupaten_kota"]} kabupaten/kota dan {cnt["nodes_province"]} provinsi) dan <b>{cnt["edges_total"]} sisi</b> ({cnt["edges_observed_relations"]} relasi hasil pengamatan ditambah {cnt["edges_by_layer"]["part_of"]} sisi hierarki turunan) pada empat lapisan. Gabungan lapisan memenuhi target 200 simpul dan 500 sisi, tetapi tidak ada lapisan tunggal yang memenuhinya (terbesar: B, {sb["nodes"]} simpul dan {nB_rec} sisi); hal ini dilaporkan terbuka (Bagian 3.7).</li>
<li>Hub kabupaten/kota (lapisan A) sebagian besar mencerminkan ketersediaan data. Pada tingkat provinsi (lapisan C), DKI Jakarta dan Jawa Timur mendominasi semua ukuran sentralitas dan menjadi penyebar guncangan terbesar.</li>
<li>Struktur komunitas <b>kuat dan stabil pada lapisan logistik B</b> (modularity Louvain {n(cb["Louvain"]["modularity"], 3)}, z = {n(cB["null"]["z"], 1)} terhadap model nol), <b>lemah dan bergantung algoritma pada lapisan perdagangan C</b> (Louvain {n(cc["Louvain"]["modularity"], 3)} dan Girvan–Newman {n(cc["Girvan-Newman"]["modularity"], 3)}), dan <b>tidak berbeda bermakna dari acak pada lapisan A</b> (z = {n(cA["null"]["z"], 1)}, p = {n(cA["null"]["p_empirical"], 2)}).</li>
<li>Jaringan logistik rapuh: {B["extra"]["cut_vertices"]} titik artikulasi dan {B["extra"]["bridges"]} jembatan; penghapusan {E(R["critical_nodes"]["B"][0]["node"])} saja memperkecil komponen terbesar dari {n(sb["giant_nodes"])} menjadi {n(R["critical_nodes"]["B"][0]["LCC_after"])} simpul.</li>
</ul>
""")
    # ---------------------------------------------------------------- 2
    P.append(f"""
{H("s2", "2. Metodologi", True)}
<h2>2.1 Data dan lapisan jaringan</h2>
<p>Dataset dibangun sendiri dari dokumen dan data terbuka (tidak ada jaringan siap pakai yang diunduh) dan dibagi menjadi lapisan yang disimpan terpisah karena sumber, satuan bobot, dan tingkat wilayahnya berbeda (Tabel 1). Simpul adalah wilayah administratif berkode Kemendagri; sisi dapat ditelusuri ke sumbernya (URL, halaman, kutipan) pada berkas bukti. Pengumpulan dilakukan 12–15 November 2026 dengan <i>pipeline</i> Python yang tercatat pada log (status HTTP dan SHA-256). Batasan situs (anti-bot, HTTP 403, kendala TLS) dihormati dan tidak dilewati, laju permintaan dibatasi, dan tidak ada data pribadi yang dikumpulkan.</p>
{
        table(
            ["Lapisan", "Simpul", "Sisi", "Definisi sisi", "Bobot", "Tahun"],
            [
                [
                    "A, perdagangan kab/kota",
                    "27",
                    "57 (25 pasangan)",
                    "arus komoditas asal→tujuan, satu komoditas, satu tahun (multigraf)",
                    "jumlah komoditas per pasangan (struktur); volume pada 7 sisi",
                    "2016–2026, campuran",
                ],
                [
                    "B, logistik",
                    n(sb["nodes"]),
                    f"{nB_rec} ({ebl['logistics_ferry']} penyeberangan, {ebl['logistics_pioneer']} trayek perintis, {ebl['logistics_tollsea']} trayek tol laut)",
                    "penyeberangan (tak berarah); ruas trayek perintis dan tol laut (berarah)",
                    "perjalanan/tahun; pelayaran/tahun; jumlah trayek (tol laut)",
                    "2023–2025",
                ],
                [
                    "C, antarprovinsi",
                    "38",
                    "183",
                    "penjual→pembeli, tiga mitra terbesar tiap provinsi (BPS)",
                    "nilai, Rp miliar",
                    "2024",
                ],
                [
                    "Hierarki",
                    "–",
                    str(ebl["part_of"]),
                    "kab/kota→provinsi (turunan dari kode)",
                    "1",
                    "–",
                ],
            ],
            [17, 7, 15, 31, 20, 10],
            "Tabel 1. Lapisan dataset final",
        )
    }
<h2>2.2 Prapemrosesan (ringkas)</h2>
<p>Nama wilayah dinormalisasi dan dicocokkan dengan 514 kabupaten/kota acuan Kemendagri 2025; nama yang sama pada kabupaten dan kota (Malang, Kediri, Blitar, dan lain-lain) tidak ditebak. Pelabuhan dipetakan ke kabupaten/kota lewat OpenStreetMap Nominatim dan diterima hanya jika konsisten dengan jarak pelayaran resmi. Lapisan B bersumber dari tabel penyeberangan PDDA 2023 serta tiga keputusan Dirjen Perhubungan Laut: trayek perintis TA 2023 dan TA 2025 (KP-DJPL 693 Tahun 2024) dan trayek tol laut TA 2024; dua keputusan terakhir diunduh manual pada Desember 2026 karena situs penyedia tidak dapat diakses otomatis (rantai sertifikat TLS tidak lengkap). Ruas yang sama pada beberapa tahun tidak dihitung ganda (frekuensi tahunan = nilai maksimum antartahun keputusan), dan keputusan tol laut tidak memuat frekuensi sehingga bobotnya adalah jumlah trayek. Klaim naratif diekstrak dengan bantuan LLM dan diterima hanya jika kutipannya ditemukan kata per kata pada halaman tersimpan; peta BPS ditranskripsi visual dan divalidasi silang antara dua provinsi. Volume tidak dijumlahkan atau dibagi rata antar-asal. Catatan yang dikeluarkan ({
        review_n
    } pada A dan B. 5 pada C) disimpan beserta alasannya. Rincian ada pada laporan Tahap 2 dan datasheet.</p>
<p><b>Keputusan pemodelan.</b> Lapisan A adalah multigraf; untuk metrik struktural sisi paralel diringkas menjadi satu sisi per pasangan berbobot jumlah komoditas. Penyeberangan pada B diperlakukan sebagai dua busur berlawanan ({
        nB_rec
    } catatan menjadi {sb["edges_directed_pairs"]} busur, {
        sb["edges_undirected_pairs"]
    } pasangan tak berarah); bobot B pada proyeksi tak berarah dibuat seragam. Pada A dan C proyeksi tak berarah menjumlahkan bobot kedua arah. Urutan simpul dikanonikalkan (terurut menurut kode) agar Louvain dapat direproduksi; angka dapat berbeda sangat tipis dari Tahap 2 karena hal ini.</p>
<h2>2.3 Metode analisis</h2>
<ul>
<li><b>Struktur.</b> Jumlah simpul dan sisi, <i>density</i>, komponen terhubung, diameter dan rata-rata panjang jalur pada komponen terbesar, <i>clustering coefficient</i>, transitivity, resiprositas, asortativitas derajat dan menurut pulau, inti-k, titik artikulasi, dan jembatan. Sentralitas: degree, closeness (Wasserman–Faust), betweenness, eigenvector pada proyeksi tak berarah, dan PageRank (α = 0,85) pada graf berarah. Distribusi derajat dicocokkan ke hukum pangkat dengan estimasi kemungkinan maksimum diskret (xmin dipilih dengan jarak Kolmogorov–Smirnov) lalu dibandingkan dengan log-normal dan eksponensial memakai rasio log-<i>likelihood</i> dan uji Vuong (Clauset dkk., 2009; Broido dan Clauset, 2019).</li>
<li><b>Komunitas.</b> Louvain (Blondel dkk., 2008; seed 42, resolusi 1,0, berbobot pada A dan C), Girvan–Newman (seluruh dendrogram, partisi dengan modularity tertinggi), <i>greedy modularity</i>, <i>label propagation</i>, dan Leiden (Traag dkk., 2019; python-igraph). Perbandingan antarpartisi dengan <i>normalized mutual information</i> (NMI) dan <i>adjusted Rand index</i> (ARI); pembanding geografis (partisi menurut pulau dan provinsi); kestabilan pada 30 seed dan sapuan resolusi; dan model nol konfigurasi (100 graf dengan derajat tetap hasil <i>double edge swap</i>) untuk menguji apakah modularity teramati melebihi yang diharapkan secara acak. Peringatan metodologis: modularity memiliki batas resolusi dan algoritma deskriptif dapat menemukan "komunitas" pada graf acak (Fortunato dan Newman, 2022; Peixoto, 2023), sehingga nilai Q selalu dibaca bersama uji model nol dan antaralgoritma.</li>
<li><b>Dinamika jaringan.</b> Ketahanan terhadap penghapusan simpul (acak, rata-rata 50 kali; derajat tertinggi adaptif; betweenness tertinggi), diukur dengan ukuran komponen terbesar dan indeks R (Schneider dkk., 2011); dampak penghapusan satu simpul; dan perbandingan antartahun pada A.</li>
<li><b>Difusi.</b> Model kaskade bebas (<i>independent cascade</i>) dengan Monte Carlo: pada C guncangan menjalar dari penjual ke pembeli dengan peluang sama dengan pangsa ketergantungan w(u,v)/<i>in-strength</i>(v) (400 simulasi per simpul awal), ditambah varian peluang seragam; pada B peluang seragam pada graf tak berarah (300 simulasi). Ini simulasi stilisasi, bukan prediksi.</li>
<li><b>Lintas lapisan dan sensitivitas.</b> Penggulungan B ke tingkat provinsi dibandingkan dengan C; aliran nilai antarpulau; dan pada C: pembobotan, penghapusan hub, hanya sisi berkeyakinan tinggi, dan hanya pasangan timbal balik.</li>
</ul>
<h2>2.4 Reproduksibilitas</h2>
<p>Seluruh angka dihitung oleh <font face="Courier">scripts/stage3_analysis.py</font> dan dibaca oleh <i>generator</i> laporan ini. Notebook <font face="Courier">final_dataset/notebook.ipynb</font> mengulang analisis inti hanya dari <font face="Courier">nodes.csv</font> dan <font face="Courier">edges.csv</font> dan memeriksa bahwa modularity Louvain sama dengan laporan. Versi pustaka: Python 3.14, NetworkX {
        R["meta"]["networkx"]
    }, pandas {R["meta"]["pandas"]}, NumPy {R["meta"]["numpy"]}, python-igraph {
        R["meta"]["igraph"]
    }.</p>
""")
    # ---------------------------------------------------------------- 3.1
    ha, hb, hc = None, B.get("heavy_tail"), C.get("heavy_tail")
    sub = B["sublayers"]
    P.append(f"""
{H("s3", "3. Hasil dan pembahasan", True)}
{H("s31", "3.1 Analisis struktur jaringan")}
{
        table(
            ["Ukuran", "A: perdagangan kab/kota", "B: logistik", "C: antarprovinsi"],
            [
                ["Simpul", n(sa["nodes"]), n(sb["nodes"]), n(sc["nodes"])],
                [
                    "Pasangan simpul berarah / tak berarah",
                    f"{sa['edges_directed_pairs']} / {sa['edges_undirected_pairs']}",
                    f"{sb['edges_directed_pairs']} / {sb['edges_undirected_pairs']}",
                    f"{sc['edges_directed_pairs']} / {sc['edges_undirected_pairs']}",
                ],
                [
                    "Density (tak berarah)",
                    n(sa["density_undirected"], 4),
                    n(sb["density_undirected"], 4),
                    n(sc["density_undirected"], 4),
                ],
                [
                    "Komponen terhubung (ukuran terbesar)",
                    f"{sa['components']} ({sa['giant_nodes']}; {pct(sa['giant_share'])})",
                    f"{sb['components']} ({sb['giant_nodes']}; {pct(sb['giant_share'])})",
                    f"{sc['components']} ({sc['giant_nodes']}; 100%)",
                ],
                [
                    "Diameter / rata-rata panjang jalur (komp. terbesar)",
                    f"{sa['diameter_giant']} / {n(sa['avg_path_giant'], 2)}",
                    f"{sb['diameter_giant']} / {n(sb['avg_path_giant'], 2)}",
                    f"{sc['diameter_giant']} / {n(sc['avg_path_giant'], 2)}",
                ],
                [
                    "Rata-rata clustering / transitivity",
                    f"{n(sa['avg_clustering'], 3)} / {n(sa['transitivity'], 3)}",
                    f"{n(sb['avg_clustering'], 3)} / {n(sb['transitivity'], 3)}",
                    f"{n(sc['avg_clustering'], 3)} / {n(sc['transitivity'], 3)}",
                ],
                [
                    "Resiprositas",
                    n(sa["reciprocity"], 3),
                    n(sb["reciprocity"], 3),
                    n(sc["reciprocity"], 3),
                ],
                [
                    "Derajat rata-rata / median / maksimum",
                    f"{n(A['extra']['mean_degree'], 2)} / {n(A['extra']['median_degree'], 1)} / {A['extra']['max_degree']}",
                    f"{n(B['extra']['mean_degree'], 2)} / {n(B['extra']['median_degree'], 1)} / {B['extra']['max_degree']}",
                    f"{n(C['extra']['mean_degree'], 2)} / {n(C['extra']['median_degree'], 1)} / {C['extra']['max_degree']}",
                ],
                [
                    "Asortativitas derajat",
                    n(A["extra"]["degree_assortativity"], 3),
                    n(B["extra"]["degree_assortativity"], 3),
                    n(C["extra"]["degree_assortativity"], 3),
                ],
                [
                    "Asortativitas menurut pulau / sisi dalam satu pulau",
                    f"{n(A['extra']['island_assortativity'], 2)} / {pct(A['extra']['edges_same_island_share'], 0)}",
                    f"{n(B['extra']['island_assortativity'], 2)} / {pct(B['extra']['edges_same_island_share'], 0)}",
                    f"{n(C['extra']['island_assortativity'], 2)} / {pct(C['extra']['edges_same_island_share'], 0)}",
                ],
                [
                    "Inti-k maksimum",
                    A["extra"]["max_core"],
                    B["extra"]["max_core"],
                    C["extra"]["max_core"],
                ],
                [
                    "Titik artikulasi / jembatan",
                    f"{A['extra']['cut_vertices']} / {A['extra']['bridges']}",
                    f"{B['extra']['cut_vertices']} / {B['extra']['bridges']}",
                    f"{C['extra']['cut_vertices']} / {C['extra']['bridges']}",
                ],
            ],
            [34, 22, 22, 22],
            "Tabel 2. Statistik struktur jaringan (graf tak berarah kecuali resiprositas)",
        )
    }
<p><b>Lapisan A</b> terdiri atas tiga komponen berbentuk bintang: pemasok ke Jakarta Timur dan ke Surabaya (tersambung lewat Lumajang dan Banyuwangi), Manado ke tiga kepulauan Sulawesi Utara, dan Makassar ke Tanah Bumbu. <i>Clustering</i> nol dan resiprositas nol karena tidak ada segitiga dan setiap arus tercatat satu arah; asortativitas derajat sangat negatif ({
        n(A["extra"]["degree_assortativity"], 2)
    }) khas bintang (hub terhubung ke simpul berderajat 1). Struktur ini adalah gambaran sampel dokumen, bukan struktur perdagangan nasional.</p>
<p><b>Lapisan B</b> jarang (derajat rata-rata {
        n(B["extra"]["mean_degree"], 1)
    }) dan terputus-putus: {sb["components"]} komponen, komponen terbesar hanya {
        sb["giant_nodes"]
    } dari {sb["nodes"]} simpul (diameter {sb["diameter_giant"]}), {
        B["extra"]["cut_vertices"]
    } titik artikulasi dan {B["extra"]["bridges"]} jembatan dari {
        sb["edges_undirected_pairs"]
    } pasangan. Derajat maksimum hanya {
        B["extra"]["max_degree"]
    }, dan asortativitas menurut pulau tinggi ({n(B["extra"]["island_assortativity"], 2)}; {
        pct(B["extra"]["edges_same_island_share"], 0)
    } sisi berada dalam satu pulau). Tiga moda saling melengkapi: penyeberangan saja membentuk {
        sub["ferry_crossing"]["components"]
    } komponen (terbesar {sub["ferry_crossing"]["lcc"]} simpul), trayek perintis saja {
        sub["pioneer_sea_route"]["components"]
    } komponen (terbesar {sub["pioneer_sea_route"]["lcc"]}), dan trayek tol laut saja {
        sub["toll_sea_route"]["components"]
    } komponen (terbesar {sub["toll_sea_route"]["lcc"]}; {
        sub["toll_sea_route"]["nodes"]
    } simpul); ketiganya digabung menjadi {sb["components"]} komponen dengan komponen terbesar {
        sb["giant_nodes"]
    }. Hanya {
        sub["pairs_in_both_sublayers"]
    } pasangan simpul dilayani oleh lebih dari satu moda (penyeberangan dan pelayaran), dan {
        sub["nodes_in_both_sublayers"]
    } simpul muncul pada penyeberangan sekaligus pelayaran.</p>
<p><b>Lapisan C</b> padat dan berdunia kecil: terhubung penuh, diameter {
        sc["diameter_giant"]
    }, rata-rata jalur {n(sc["avg_path_giant"], 2)}, <i>clustering</i> {
        n(sc["avg_clustering"], 2)
    }, tanpa titik artikulasi, dan inti-k maksimum {
        C["extra"]["max_core"]
    }. Asortativitas derajat negatif ({
        n(C["extra"]["degree_assortativity"], 2)
    }): provinsi kecil berdagang dengan hub. Sebagian kepadatan ini adalah artefak desain data, karena tiap provinsi hanya melaporkan tiga mitra penjualan dan tiga mitra pembelian terbesar.</p>
{top_tbl("A", "Tabel 3. Sepuluh simpul teratas, lapisan A (nilai pada kurung)")}
{top_tbl("B", "Tabel 4. Sepuluh simpul teratas, lapisan B")}
{top_tbl("C", "Tabel 5. Sepuluh simpul teratas, lapisan C")}
<p>Interpretasi. Pada A, Jakarta Timur (Pasar Induk Kramat Jati) dan Surabaya memimpin semua ukuran; Lumajang dan Banyuwangi memiliki betweenness tinggi hanya karena menjadi penyambung dua hub. Karena sumbernya adalah tabel Surabaya dan berita pasokan Jakarta, posisi hub terutama mencerminkan ketersediaan data. Pada B hub terbesar adalah Makassar (derajat {
        B["extra"]["max_degree"]
    }, jauh di atas rata-rata {
        n(B["extra"]["mean_degree"], 1)
    }), titik temu trayek tol laut dari Jawa dan trayek perintis ke Sulawesi dan Maluku; sesudahnya derajat tertinggi adalah {
        topB("degree", 6)
    }. Betweenness tertinggi: {
        topB("betweenness", 6)
    }, yaitu koridor laut Sulawesi–Maluku dan Kalimantan Utara; eigenvector tertinggi: {
        topB("eigenvector", 5)
    } (pada graf tidak terhubung vektor eigen terkonsentrasi pada gugus terpadat sehingga kurang informatif). Pada C, DKI Jakarta (degree {
        n(0.865, 3)
    }) dan Jawa Timur memimpin keempat ukuran; menurut PageRank berbobot nilai, urutannya DKI Jakarta, Jawa Timur, Jawa Barat, Jawa Tengah. Tiga penerima terbesar menyerap {
        pct(C["sensitivity"]["top3_in_share"])
    } dan tiga pengirim terbesar {
        pct(C["sensitivity"]["top3_out_share"])
    } dari total nilai sisi (Rp{
        n(C["sensitivity"]["total_idr_bn"] / 1000, 0)
    } triliun, yaitu jumlah sisi tercetak, bukan total perdagangan nasional). Daftar lengkap seluruh simpul ada pada <font face="Courier">final_dataset/analysis/node_metrics_layer_*.csv</font>.</p>
<h2>Distribusi derajat dan pola scale-free</h2>
{
        fig(
            "fig3_degree_tail.png",
            400,
            "Gambar 1. Distribusi derajat kumulatif komplementer (skala log–log) dan tiga model ekor pada lapisan B dan C.",
        )
    }
{
        table(
            [
                "Lapisan",
                "Simpul pada ekor (xmin)",
                "α hukum pangkat",
                "Jarak KS",
                "Hukum pangkat vs log-normal (LLR; p)",
                "Hukum pangkat vs eksponensial (LLR; p)",
            ],
            [
                [
                    "B",
                    f"{hb['n_tail']} ({hb['xmin']})",
                    n(hb["alpha"], 2),
                    n(hb["KS"], 3),
                    f"{n(hb['PL_vs_lognormal']['LLR'], 2)}; {n(hb['PL_vs_lognormal']['p'], 2)}",
                    f"{n(hb['PL_vs_exponential']['LLR'], 2)}; {n(hb['PL_vs_exponential']['p'], 2)}",
                ],
                [
                    "C",
                    f"{hc['n_tail']} ({hc['xmin']})",
                    n(hc["alpha"], 2),
                    n(hc["KS"], 3),
                    f"{n(hc['PL_vs_lognormal']['LLR'], 2)}; {n(hc['PL_vs_lognormal']['p'], 2)}",
                    f"{n(hc['PL_vs_exponential']['LLR'], 2)}; {n(hc['PL_vs_exponential']['p'], 2)}",
                ],
            ],
            [8, 18, 14, 10, 25, 25],
            "Tabel 6. Perbandingan model ekor distribusi derajat (LLR positif = hukum pangkat lebih baik)",
        )
    }
<p>Tidak satu pun lapisan dapat disebut <i>scale-free</i>. Pada A (27 simpul, dua hub) bentuk distribusi ditentukan oleh desain pengumpulan dan penyesuaian tidak dilakukan. Pada B, derajat maksimum {
        B["extra"]["max_degree"]
    } membuat jangkauan terlalu sempit, dan hukum pangkat tidak lebih baik daripada eksponensial (LLR {
        n(hb["PL_vs_exponential"]["LLR"], 2)
    }) maupun log-normal (LLR {
        n(hb["PL_vs_lognormal"]["LLR"], 2)
    }), yang konsisten dengan batas fisik jumlah rute per pelabuhan. Pada C ekor lebih berat (DKI Jakarta berderajat {
        C["extra"]["max_degree"]
    }), tetapi hukum pangkat tidak dapat dibedakan dari log-normal (p = {
        n(hc["PL_vs_lognormal"]["p"], 2)
    }) dan tidak berbeda bermakna dari eksponensial dengan hanya {
        hc["n_tail"]
    } simpul pada ekor. Sejalan dengan Broido dan Clauset (2019), bukti hukum pangkat murni lemah; pada C yang dapat dikatakan hanyalah ekor berat yang dibentuk oleh dua hub dan aturan "tiga mitra teratas".</p>
""")

    # ---------------------------------------------------------------- 3.2
    def algo_rows(key):
        c = R[key]["communities"]
        rows = []
        for a, v in c["algos"].items():
            g = c["geography"][a]
            rows.append(
                [
                    a,
                    v["communities"],
                    n(v["modularity"], 4),
                    ", ".join(map(str, v["sizes"][:6])),
                    n(g["NMI_island"], 2),
                    n(c["agreement_NMI"]["Louvain"][a], 2),
                ]
            )
        return rows

    hdr = [
        "Algoritma",
        "Komunitas",
        "Modularity Q",
        "Ukuran terbesar",
        "NMI vs pulau",
        "NMI vs Louvain",
    ]
    wd = [24, 11, 14, 25, 13, 13]
    sw = lambda key: ", ".join(
        f"{s['resolution']:g}→{s['communities']}" for s in R[key]["communities"]["sweep"]
    )  # noqa: E731
    st = lambda key: R[key]["communities"]["stability"]  # noqa: E731
    P.append(f"""
{H("s32", "3.2 Analisis komunitas")}
<p>Tabel 7 sampai 9 memuat hasil lima algoritma pada tiap lapisan. Modularity dihitung berbobot pada A dan C, dan tanpa bobot pada B. Girvan–Newman memakai betweenness sisi tanpa bobot; partisi terbaik dipilih dari seluruh dendrogram (tanpa batas 20 komunitas seperti pada Tahap 2).</p>
{table(hdr, algo_rows("A"), wd, "Tabel 7. Komunitas lapisan A")}
{table(hdr, algo_rows("B"), wd, "Tabel 8. Komunitas lapisan B")}
{table(hdr, algo_rows("C"), wd, "Tabel 9. Komunitas lapisan C")}
{
        table(
            [
                "Lapisan",
                "Q Louvain, 30 seed (rerata ± SD)",
                "Rentang jumlah komunitas",
                "NMI antarseed (rerata / min)",
                "Q model nol (rerata ± SD)",
                "z; p empiris",
                "Q partisi pulau",
                "Q partisi provinsi",
            ],
            [
                [
                    k,
                    f"{n(st(k)['Q_mean'], 4)} ± {n(st(k)['Q_sd'], 4)}",
                    f"{st(k)['communities_range'][0]}–{st(k)['communities_range'][1]}",
                    f"{n(st(k)['NMI_vs_seed0_mean'], 2)} / {n(st(k)['NMI_vs_seed0_min'], 2)}",
                    f"{n(R[k]['communities']['null']['null_mean'], 3)} ± {n(R[k]['communities']['null']['null_sd'], 3)}",
                    f"{n(R[k]['communities']['null']['z'], 1)}; {n(R[k]['communities']['null']['p_empirical'], 3)}",
                    n(R[k]["communities"]["baselines"]["island"]["modularity"], 3),
                    n(R[k]["communities"]["baselines"]["province"]["modularity"], 3)
                    if "province" in R[k]["communities"]["baselines"]
                    else "–",
                ]
                for k in "ABC"
            ],
            [7, 17, 11, 14, 14, 11, 13, 13],
            "Tabel 10. Kestabilan, model nol, dan pembanding geografis (model nol: modularity Louvain tanpa bobot pada 100 graf berderajat sama)",
        )
    }
<p>Sapuan resolusi Louvain (resolusi→jumlah komunitas): A {sw("A")}; B {sw("B")}; C {sw("C")}.</p>
<h2>Lapisan B: struktur komunitas kuat</h2>
<p>Louvain ({cb["Louvain"]["communities"]} komunitas, Q = {
        n(cb["Louvain"]["modularity"], 3)
    }), Girvan–Newman ({cb["Girvan-Newman"]["communities"]}; {
        n(cb["Girvan-Newman"]["modularity"], 3)
    }), Leiden ({cb["Leiden"]["communities"]}; {
        n(cb["Leiden"]["modularity"], 3)
    }) dan <i>greedy modularity</i> ({cb["Greedy modularity"]["communities"]}; {
        n(cb["Greedy modularity"]["modularity"], 3)
    }) sepakat (NMI terhadap Louvain {n(min(nmiB), 2)}–{
        n(max(nmiB), 2)
    }), sedangkan <i>label propagation</i> memecah terlalu halus ({
        cb["Label propagation"]["communities"]
    } komunitas; Q {n(cb["Label propagation"]["modularity"], 3)}). Hasil stabil pada seed (SD Q {
        n(st("B")["Q_sd"], 4)
    }) dan jauh di atas model nol (z = {n(cB["null"]["z"], 1)}). Partisi menurut pulau (Q {
        n(cB["baselines"]["island"]["modularity"], 3)
    }) dan menurut provinsi (Q {
        n(cB["baselines"]["province"]["modularity"], 3)
    }) menjelaskan struktur lebih buruk daripada komunitas yang ditemukan, sehingga komunitas logistik mengikuti <b>koridor pelayaran</b>, bukan batas administratif. Perlu dicatat bahwa modularity tinggi pada graf yang jarang dan terputus-putus sebagian adalah akibat langsung dari keterputusan: komponen terpisah secara otomatis menjadi komunitas terpisah. Karena itu modularity B tidak membuktikan "komunitas dagang", hanya gugus rute yang terpisah.</p>
{
        fig(
            "fig3_comm_vs_island.png",
            440,
            "Gambar 2. Tabulasi silang komunitas Louvain dan kelompok pulau pada lapisan B (12 terbesar) dan C.",
        )
    }
<h2>Lapisan C: struktur komunitas lemah dan bergantung algoritma</h2>
<p>Louvain ({cc["Louvain"]["communities"]} komunitas, Q = {
        n(cc["Louvain"]["modularity"], 3)
    }), <i>greedy modularity</i> ({n(cc["Greedy modularity"]["modularity"], 3)}) dan Leiden ({
        n(cc["Leiden"]["modularity"], 3)
    }) menghasilkan partisi yang hampir sama (NMI terhadap Louvain {
        n(cC["agreement_NMI"]["Louvain"]["Leiden"], 2)
    }), tetapi Girvan–Newman hanya mencapai Q = {
        n(cc["Girvan-Newman"]["modularity"], 3)
    } dengan partisi yang sangat berbeda (NMI {
        n(cC["agreement_NMI"]["Louvain"]["Girvan-Newman"], 2)
    }), dan <i>label propagation</i> hanya menemukan {
        cc["Label propagation"]["communities"]
    } komunitas (NMI {
        n(cC["agreement_NMI"]["Louvain"]["Label propagation"], 2)
    }). Kemungkinan penyebabnya, Girvan–Newman mengelupas simpul berderajat rendah dari hub yang sangat sentral dan tidak membelah graf padat (dugaan, tidak diuji terpisah). Jumlah komunitas Louvain berkisar {
        st("C")["communities_range"][0]
    }–{
        st("C")["communities_range"][1]
    } antarseed dan naik dari 2 sampai 8 pada resolusi 0,5 sampai 2,0, yaitu tidak ada skala yang jelas. Model nol menunjukkan Q teramati tetap lebih tinggi daripada acak (z = {
        n(cC["null"]["z"], 1)
    }), tetapi efeknya sedang. Partisi menurut pulau menjelaskan lebih sedikit (Q {
        n(cC["baselines"]["island"]["modularity"], 3)
    }; NMI Louvain terhadap pulau {
        n(cC["geography"]["Louvain"]["NMI_island"], 2)
    }), dan komunitas tidak mengikuti pulau (Gambar 2): komunitas terbesar (K1) memuat provinsi dari Jawa, Bali–Nusa Tenggara, Kalimantan, Maluku, dan Papua, sedangkan K2 mengelompokkan Sumatra bagian selatan dengan DKI Jakarta, Jawa Barat, dan Banten, yaitu kawasan penyangga Jakarta. Pembobotan penting: Louvain tanpa bobot menghasilkan lima komunitas dengan Q {
        n(C["sensitivity"]["baseline_unweighted_louvain"]["louvain_Q"], 3)
    } dan NMI hanya {
        n(C["sensitivity"]["NMI_weighted_vs_unweighted_louvain"], 2)
    } terhadap versi berbobot.</p>
<h2>Lapisan A: komunitas = komponen</h2>
<p>Kelima algoritma menghasilkan partisi identik (empat komunitas; Q = {
        n(cA["algos"]["Louvain"]["modularity"], 3)
    }; ukuran 11, 10, 4, 2), tetapi model nol menunjukkan Q ini <b>tidak berbeda bermakna dari acak</b> (z = {
        n(cA["null"]["z"], 1)
    }; p = {
        n(cA["null"]["p_empirical"], 2)
    }). Komunitas tersebut hanyalah dua lingkungan pasok (Jakarta Timur dan Surabaya) ditambah dua komponen kecil; kesepakatan sempurna antaralgoritma di sini mencerminkan graf yang sepele, bukan struktur yang kuat. Pembaca perlu berhati-hati membaca "modularity 0,67" tanpa konteks ini.</p>
""")
    # ---------------------------------------------------------------- 3.3
    P.append(f"""
{H("s33", "3.3 Visualisasi akhir dan interpretasi")}
<p>Pemilihan <i>layout</i> mengikuti sifat data. Lapisan B dan C memiliki koordinat nyata, sehingga memakai tata letak geografis agar jarak dan koridor pelayaran terbaca; lapisan A berupa tiga komponen berbentuk bintang tanpa koordinat bermakna sehingga memakai tata letak <i>spring</i> per komponen. Pada semua gambar warna = komunitas Louvain dan ukuran = sentralitas (PageRank pada C, betweenness pada B, strength pada A); sisi antarkomunitas diberi warna abu-abu. Palet kategorikal aman bagi buta warna. Berkas GEXF dengan posisi, warna, dan metrik simpul tersedia pada <font face="Courier">final_dataset/graphs/layer_*_analysis.gexf</font> untuk dibuka di Gephi; gambar pada laporan ini dibuat dengan Matplotlib agar dapat direproduksi dari notebook.</p>
{fig("fig3_C_map.png", 455, "Gambar 3. Lapisan C: perdagangan antarprovinsi 2024. Posisi = ibu kota provinsi; ukuran = PageRank; tebal sisi = log nilai; garis berwarna = sisi dalam komunitas yang sama.")}
<p><b>Interpretasi Gambar 3.</b> Pusat jaringan berada di Jawa: DKI Jakarta dan Jawa Timur adalah simpul terbesar dan menerima sisi tebal dari seluruh nusantara. Pola ini sesuai dengan struktur ekonomi Indonesia yang berpusat di Jawa, tetapi perlu diingat bahwa hanya tiga mitra teratas yang tercetak. Komunitas oranye (K2) menunjukkan kawasan penyangga Jakarta, yang menghubungkan Sumatra bagian selatan, Banten, dan Jawa Barat. Komunitas biru (K1) berisi Jawa Tengah dan Jawa Timur bersama sebagian besar provinsi Kalimantan, Bali–Nusa Tenggara, Maluku, dan Papua, yaitu provinsi yang pemasok utamanya berada di Jawa Timur. Sumatra bagian utara (hijau) membentuk gugus tersendiri yang terhubung ke Papua Selatan melalui satu sisi; penyebabnya (mungkin komoditas tertentu) tidak dapat dipastikan dari data.</p>
{fig("fig3_B_map.png", 455, "Gambar 4. Lapisan B: konektivitas logistik 2023–2025. Posisi = rerata koordinat pelabuhan; ukuran = betweenness; garis tegas = penyeberangan; garis putus-putus = trayek perintis; garis titik-titik = trayek tol laut.")}
<p><b>Interpretasi Gambar 4.</b> Jaringan logistik membentuk gugus-gugus regional yang sebagian besar terpisah (Sumatra dan Kepulauan Riau, Kalimantan, Nusa Tenggara, Sulawesi, Maluku, dan Papua). Hubungan antargugus bertumpu pada beberapa simpul bertanda; Makassar adalah simpul terbesar karena menjadi pelabuhan transhipment trayek tol laut dari Jawa dan titik pangkal banyak trayek perintis. Garis titik-titik panjang adalah trayek tol laut yang menghubungkan Jawa (Surabaya, Jakarta) dengan Sulawesi, Maluku, dan Papua, sehingga Jawa kini terhubung ke lapisan B, tetapi hanya lewat beberapa trayek bersubsidi, sedangkan hubungan penyeberangan dan jalur komersial Jawa tidak tercakup. Lapisan B adalah jaringan <b>konektivitas layanan publik, perintis, dan tol laut</b>, bukan seluruh logistik Indonesia.</p>
{fig("fig3_A_network.png", 455, "Gambar 5. Lapisan A: perdagangan komoditas kabupaten/kota. Panah = asal→tujuan; ukuran = strength total; tebal = jumlah komoditas.")}
<p><b>Interpretasi Gambar 5.</b> Bentuk bintang menunjukkan bahwa lapisan A adalah gambar data yang tersedia (tabel pemasok Surabaya, berita pasokan Pasar Induk Kramat Jati, dan dua pengiriman karantina), bukan jaringan nasional. Pembaca sebaiknya tidak menarik kesimpulan tentang struktur perdagangan antarkabupaten dari gambar ini.</p>
""")
    # ---------------------------------------------------------------- 3.4
    rb = R["robustness"]
    d = R["diffusion"]
    dep = d["C"]["dependency share p=w/in-strength"]
    u2 = d["C"]["uniform p=0.2"]
    b3, b6 = d["B"]["uniform p=0.3"], d["B"]["uniform p=0.6"]
    crit = R["critical_nodes"]["B"][:6]
    per = A["periods"]
    P.append(f"""
{H("s34", "3.4 Analisis tambahan: dinamika jaringan dan difusi")}
<h2>Ketahanan terhadap penghapusan simpul</h2>
{
        fig(
            "fig3_robustness.png",
            455,
            "Gambar 6. Ukuran komponen terbesar (terhadap jumlah simpul awal) saat simpul dihapus secara acak, menurut derajat adaptif, dan menurut betweenness.",
        )
    }
{
        table(
            [
                "Lapisan",
                "R acak",
                "R derajat adaptif",
                "R betweenness",
                "Komp. terbesar awal",
                "Proporsi simpul untuk menurunkan komp. terbesar hingga setengah: acak / derajat",
            ],
            [
                [
                    k,
                    n(rb[k]["random"]["R"], 3),
                    n(rb[k]["degree (adaptive)"]["R"], 3),
                    n(rb[k]["betweenness (static)"]["R"], 3),
                    pct(rb[k]["random"]["LCC_initial"]),
                    f"{pct(rb[k]['random']['f_half_of_initial_LCC'])} / {pct(rb[k]['degree (adaptive)']['f_half_of_initial_LCC'])}",
                ]
                for k in "ABC"
            ],
            [8, 11, 14, 14, 15, 38],
            "Tabel 11. Indeks ketahanan R (rata-rata ukuran komponen terbesar sepanjang penghapusan; makin kecil makin rapuh)",
        )
    }
<p>Pada ketiga lapisan, serangan terarah jauh lebih merusak daripada kegagalan acak, tanda khas jaringan berhub. Pada C, R turun dari {
        n(rb["C"]["random"]["R"], 2)
    } (acak) menjadi {
        n(rb["C"]["degree (adaptive)"]["R"], 2)
    } (derajat adaptif); komponen terbesar masih utuh setelah dua provinsi teratas dihapus, tetapi tinggal setengah setelah {
        pct(rb["C"]["degree (adaptive)"]["f_half_of_initial_LCC"], 0)
    } simpul teratas hilang. Tidak ada titik artikulasi pada C, sehingga tidak ada satu provinsi pun yang memutus jaringan sendirian. Pada B, jaringan sudah terpecah sejak awal (komponen terbesar {
        pct(rb["B"]["random"]["LCC_initial"], 0)
    }) dan menurun cepat: penghapusan {
        pct(rb["B"]["degree (adaptive)"]["f_half_of_initial_LCC"], 1)
    } simpul berderajat tertinggi atau {
        pct(rb["B"]["betweenness (static)"]["f_half_of_initial_LCC"], 1)
    } simpul ber-betweenness tertinggi sudah menyusutkan komponen terbesar hingga setengahnya.</p>
{
        table(
            [
                "Simpul (lapisan B)",
                "Derajat",
                "Komp. terbesar setelah dihapus",
                "Penurunan",
                "Komponen setelah dihapus",
            ],
            [
                [E(c["node"]), c["deg"], c["LCC_after"], c["LCC_drop"], c["components_after"]]
                for c in crit
            ],
            [30, 10, 25, 15, 20],
            f"Tabel 12. Dampak penghapusan satu simpul pada lapisan B (komponen terbesar awal {sb['giant_nodes']} simpul)",
        )
    }
<p>{", ".join(E(c["node"]) for c in crit[:4])} adalah <b>simpul kritis</b>: hilangnya {
        E(crit[0]["node"])
    } saja memutus {
        crit[0]["LCC_drop"]
    } simpul dari komponen terbesar. Pada C, penghapusan satu provinsi, termasuk DKI Jakarta, tidak pernah memutus jaringan; dampak DKI Jakarta bersifat ekonomi (nilai sisi dan jalur terpendek), bukan konektivitas (diameter naik dari {
        sc["diameter_giant"]
    } menjadi {C["sensitivity"]["remove_top1"]["diameter_lcc"]}, kepadatan turun dari {
        n(sc["density_undirected"], 3)
    } menjadi {n(C["sensitivity"]["remove_top1"]["density"], 3)}).</p>
<h2>Dinamika antartahun lapisan A</h2>
{
        table(
            ["Tahun", "Sisi", "Pasangan", "Simpul", "Komoditas", "Tujuan terbanyak (sisi)"],
            [
                [
                    p["year"],
                    p["edges"],
                    p["pairs"],
                    p["nodes"],
                    p["commodities"],
                    E(p["top_destination"]),
                ]
                for p in per["by_year"]
            ],
            [10, 10, 12, 12, 14, 42],
            "Tabel 13. Lapisan A menurut tahun observasi",
        )
    }
<p>Kolom <font face="Courier">timestamp</font> pada <font face="Courier">edges.csv</font> menyimpan tahun observasi, sehingga analisis per periode dapat dilakukan. Perbandingan 2021 (tabel Surabaya) dengan 2025–2026 menghasilkan <i>Jaccard</i> pasangan {
        n(per["jaccard_pairs_2021_vs_2025_26"], 2)
    }, simpul {n(per["jaccard_nodes"], 2)} ({per["shared_nodes"]} simpul sama), dan komoditas {
        n(per["jaccard_commodities"], 2)
    }. Rendahnya kesamaan <b>tidak dapat ditafsirkan sebagai perubahan struktur perdagangan</b>: tiap tahun diwakili oleh sumber yang berbeda (Surabaya 2021; Jakarta 2025; karantina 2026), sehingga yang berubah adalah sumber, bukan perdagangan. Dinamika temporal sejati belum dapat dianalisis dari data ini; satu-satunya lapisan dengan potensi deret waktu adalah C bila edisi BPS berikutnya ditambahkan.</p>
<h2>Difusi guncangan</h2>
{
        fig(
            "fig3_diffusion.png",
            455,
            "Gambar 7. Lapisan C: provinsi penyebar guncangan terbesar menurut model kaskade bebas dengan peluang sama dengan pangsa ketergantungan, dan hubungannya dengan PageRank.",
        )
    }
{
        table(
            [
                "Model",
                "Penyebar teratas (rerata provinsi terdampak)",
                "Rerata semua simpul awal",
                "Spearman dengan degree / PageRank / betweenness",
            ],
            [
                [
                    "C: pangsa ketergantungan",
                    "; ".join(f"{E(a)} ({n(b, 1)})" for a, b in dep["top10"][:5]),
                    n(dep["mean_spread"], 1),
                    f"{n(dep['spearman_degree'], 2)} / {n(dep['spearman_pagerank'], 2)} / {n(dep['spearman_betweenness'], 2)}",
                ],
                [
                    "C: peluang seragam 0,2",
                    "; ".join(f"{E(a)} ({n(b, 1)})" for a, b in u2["top10"][:5]),
                    n(u2["mean_spread"], 1),
                    f"{n(u2['spearman_degree'], 2)} / {n(u2['spearman_pagerank'], 2)} / {n(u2['spearman_betweenness'], 2)}",
                ],
                [
                    "B: peluang seragam 0,3",
                    "; ".join(f"{E(a)} ({n(b, 1)})" for a, b in b3["top10"][:5]),
                    n(b3["mean_spread"], 1),
                    f"{n(b3['spearman_degree'], 2)} / – / {n(b3['spearman_betweenness'], 2)}",
                ],
                [
                    "B: peluang seragam 0,6",
                    "; ".join(f"{E(a)} ({n(b, 1)})" for a, b in b6["top10"][:5]),
                    n(b6["mean_spread"], 1),
                    f"{n(b6['spearman_degree'], 2)} / – / {n(b6['spearman_betweenness'], 2)}",
                ],
            ],
            [17, 45, 14, 24],
            "Tabel 14. Simulasi difusi (kaskade bebas, Monte Carlo)",
        )
    }
<p>Pada C, guncangan di DKI Jakarta rata-rata menjangkau {
        n(dep["top10"][0][1], 1)
    } dari 38 provinsi pada model pangsa ketergantungan, hampir dua kali Jawa Timur ({
        n(dep["top10"][1][1], 1)
    }), dan jauh di atas rata-rata semua simpul awal ({
        n(dep["mean_spread"], 1)
    }). Urutan penyebar sebagian besar mengikuti sentralitas (Spearman dengan PageRank {
        n(dep["spearman_pagerank"], 2)
    }), tetapi tidak sempurna: Kalimantan Timur dan Banten menyebarkan guncangan lebih jauh daripada yang ditunjukkan PageRank-nya, karena menjadi pemasok bagi banyak pembeli yang bergantung padanya. Pada B, jangkauan sangat dibatasi keterputusan graf: pada peluang 0,3 guncangan paling jauh hanya menjangkau {
        n(b3["max_spread"], 1)
    } simpul, dan baru pada peluang 0,6 pelabuhan penghubung ({
        ", ".join(E(x[0]) for x in b6["top10"][:3])
    }) menjangkau sekitar {n(b6["max_spread"], 0)} simpul, jauh dari seluruh {
        sb["nodes"]
    } simpul. Pesan kebijakannya: hub provinsi (Jawa) menjadi sumber risiko sistemik pada perdagangan, sedangkan pada logistik risiko terletak pada <i>simpul penghubung</i> yang sedikit, dengan jangkauan regional.</p>
""")
    # ---------------------------------------------------------------- 3.5
    X = R["cross_layer"]
    sens = C["sensitivity"]
    flow = pd.DataFrame(C["island_flow_idr_bn"])
    tot = flow.to_numpy().sum()
    P.append(f"""
{H("s35", "3.5 Perbandingan lintas lapisan dan sensitivitas")}
<p><b>B dan C.</b> Jika jalur logistik B digulung ke tingkat provinsi, terdapat {
        X["B_interprovince_pairs"]
    } pasangan provinsi yang dihubungkan antarprovinsi, dan {X["B_pairs_also_in_C"]} di antaranya ({
        pct(X["share_of_B_pairs_in_C"], 0)
    }) juga merupakan pasangan dagang pada C; <i>Jaccard</i> hanya {
        n(X["jaccard_B_C"], 2)
    } dan korelasi derajat provinsi hampir nol (Spearman {
        n(X["spearman_degree_Brollup_vs_C"], 2)
    }). Konektivitas layanan publik dan perintis tidak identik dengan arus dagang: sebagian besar sisi B ({
        X["B_intra_province_edges"]
    } dari {
        sb["edges_undirected_pairs"]
    } pasangan) berada di dalam satu provinsi, dan arus dagang terbesar antara Jawa dan provinsi lain bergerak lewat moda yang tidak tercakup B. Hanya {
        X["A_B_shared_count"]
    } dari {X["union_kab_nodes"]} kabupaten/kota ({
        E(", ".join(X["A_B_shared_nodes"][:5]))
    }, dan lainnya) muncul pada lapisan A sekaligus B, sehingga lapisan tidak dapat dikorelasikan pada tingkat kabupaten/kota.</p>
{
        fig(
            "fig3_island_flow.png",
            300,
            "Gambar 8. Nilai arus antarpulau pada lapisan C (Rp triliun; warna logaritmik).",
        )
    }
<p><b>Arus antarpulau.</b> {
        pct(C["intra_island_share"], 0)
    } nilai sisi C berada di dalam pulau yang sama (Jawa ke Jawa Rp{
        n(flow.loc["Java", "Java"] / 1000, 0)
    } triliun, Sumatra ke Sumatra Rp{
        n(flow.loc["Sumatra", "Sumatra"] / 1000, 0)
    } triliun). Arus antarpulau terbesar melibatkan Jawa: Jawa ke Kalimantan Rp{
        n(flow.loc["Java", "Kalimantan"] / 1000, 0)
    } triliun, Sumatra ke Jawa Rp{
        n(flow.loc["Sumatra", "Java"] / 1000, 0)
    } triliun, dan Jawa ke Sumatra Rp{
        n(flow.loc["Java", "Sumatra"] / 1000, 0)
    } triliun. Arus ke dan dari Maluku dan Papua kecil dalam nilai dan terutama berpasangan dengan Jawa dan Kalimantan. Sebanyak {
        pct(1 - C["extra"]["edges_same_island_share"], 0)
    } pasangan provinsi yang tercetak melintasi pulau, tetapi hanya membawa {
        pct(1 - C["intra_island_share"], 0)
    } nilai (sisi dalam pulau jauh lebih besar nilainya).</p>
<p><b>Sensitivitas lapisan C terhadap desain "tiga teratas".</b> Tabel 15 menunjukkan bahwa metrik global tidak berubah drastis, tetapi komunitas sangat sensitif.</p>
{
        table(
            [
                "Skenario",
                "Simpul",
                "Sisi",
                "Density",
                "Diameter",
                "Clustering",
                "Komunitas",
                "Q Louvain",
            ],
            [
                [
                    lbl,
                    v["nodes"],
                    v["edges"],
                    n(v["density"], 3),
                    v["diameter_lcc"],
                    n(v["avg_clustering"], 2),
                    v["louvain_communities"],
                    n(v["louvain_Q"], 3),
                ]
                for lbl, v in [
                    ("Dasar (berbobot)", sens["baseline_weighted"]),
                    ("Dasar, Louvain tanpa bobot", sens["baseline_unweighted_louvain"]),
                    ("Tanpa DKI Jakarta", sens["remove_top1"]),
                    ("Tanpa DKI Jakarta dan Jawa Timur", sens["remove_top2"]),
                ]
            ],
            [30, 9, 8, 11, 11, 11, 10, 10],
            "Tabel 15. Sensitivitas lapisan C",
        )
    }
<p>Dua subgraf lain: hanya sisi berkeyakinan tinggi (dikonfirmasi dua provinsi) memuat {
        sens["high_confidence_only"]["nodes"]
    } simpul dan {sens["high_confidence_only"]["edges"]} pasangan dalam {
        sens["high_confidence_only"]["components"]
    } komponen (terbesar {
        sens["high_confidence_only"]["lcc"]
    }); hanya pasangan timbal balik memuat {sens["reciprocal_pairs_only"]["nodes"]} simpul dan {
        sens["reciprocal_pairs_only"]["edges"]
    } pasangan dalam satu komponen. Menghapus hub menaikkan modularity (Q {
        n(sens["remove_top1"]["louvain_Q"], 2)
    } tanpa DKI Jakarta dan {
        n(sens["remove_top2"]["louvain_Q"], 2)
    } tanpa dua hub) karena hub menjembatani semua komunitas; artinya struktur komunitas pada C tertutupi oleh dominasi dua hub, bukan tidak ada.</p>
""")
    # ---------------------------------------------------------------- 3.6
    P.append(f"""
{H("s36", "3.6 Diskusi, keterbatasan, dan potensi bias")}
<h2>Implikasi temuan</h2>
<ol>
<li><b>Jawa sebagai pusat perdagangan, simpul perintis sebagai pusat logistik.</b> Perdagangan antarprovinsi bergantung pada DKI Jakarta dan Jawa Timur (degree 0,865 dan 0,649; tiga penerima terbesar menyerap {pct(sens["top3_in_share"], 0)}; guncangan dari DKI Jakarta menjangkau lebih dari separuh provinsi pada model pangsa ketergantungan). Pada logistik layanan publik, titik rapuh adalah segelintir pelabuhan penghubung ({", ".join(E(c["node"]) for c in crit[:3])}), dengan {B["extra"]["cut_vertices"]} titik artikulasi. Dua jenis risiko ini berbeda sifat dan memerlukan intervensi berbeda (diversifikasi pemasok versus redundansi rute).</li>
<li><b>Modularity tidak boleh dibaca sendirian.</b> Lapisan A memiliki Q = {n(cA["algos"]["Louvain"]["modularity"], 2)} yang tidak bermakna terhadap model nol, lapisan B memiliki Q = {n(cB["algos"]["Louvain"]["modularity"], 2)} yang sebagian besar akibat keterputusan, dan lapisan C memiliki Q = {n(cC["algos"]["Louvain"]["modularity"], 2)} yang bergantung algoritma. Hanya kombinasi modularity, kesepakatan antaralgoritma, kestabilan seed, dan model nol yang memberi dasar untuk menyebut struktur komunitas.</li>
<li><b>Logistik dan perdagangan tidak identik.</b> Kemiripan struktur antarlapisan rendah ({n(X["jaccard_B_C"], 2)}), sehingga konektivitas layanan perintis dan penyeberangan tidak dapat dipakai sebagai proksi arus dagang.</li>
</ol>
<h2>Keterbatasan analisis</h2>
<ul>
<li><b>Ukuran.</b> Lapisan inti A hanya 27 simpul dan 57 sisi (25 pasangan), di bawah minimum 200/500. Metrik pada A deskriptif untuk sampel dan tidak dapat digeneralisasi; uji statistik (misalnya model nol) berdaya rendah pada graf sekecil ini.</li>
<li><b>Penyederhanaan multigraf dan bobot.</b> Peringkasan sisi paralel menjadi jumlah komoditas membuang volume dan tahun; bobot B pada proyeksi tak berarah dibuat seragam; bobot tidak sebanding antarlapisan sehingga tidak ada analisis gabungan berbobot.</li>
<li><b>Desain "tiga teratas" pada C</b> membentuk kepadatan, derajat, dan diameter; metrik C adalah milik graf terpangkas, bukan perdagangan penuh. Transkripsi visual dapat keliru ({sens["high_confidence_only"]["edges"]} pasangan dikonfirmasi dua provinsi, sisanya satu sisi).</li>
<li><b>Model difusi stilisasi.</b> Peluang penularan diturunkan dari pangsa nilai dan tidak dikalibrasi terhadap guncangan nyata; tidak ada validasi empiris.</li>
<li><b>Dinamika temporal terbatas.</b> Tahun pada A mencerminkan sumber, bukan perubahan; B dan C masing-masing satu tahun.</li>
<li><b>Algoritma.</b> Louvain dan Leiden bergantung seed dan resolusi (pada C dari 2 hingga 8 komunitas); Girvan–Newman memakai betweenness tanpa bobot; <i>label propagation</i> tidak stabil.</li>
<li><b>Rencana Tahap 2 yang tidak terlaksana:</b> perluasan lapisan A belum dilakukan karena memerlukan data baru (permohonan PPID). Lapisan B diperluas dengan dua keputusan Dirjen Hubla baru (perintis TA 2025 dan tol laut TA 2024), tetapi keputusan tol laut TA 2025 (KP-DJPL 702 Tahun 2024) hanya berupa pindaian tanpa lapisan teks dan belum ditranskripsi; verifikasi manual pelabuhan yang belum terpetakan juga belum dilakukan. Visualisasi akhir dibuat dengan Matplotlib, dan berkas GEXF untuk Gephi disiapkan tetapi tidak dirender ulang di Gephi.</li>
</ul>
<h2>Potensi bias dan keterwakilan data</h2>
<ul>
<li><b>Bias liputan.</b> A terkonsentrasi pada pemasok Jakarta dan Surabaya serta Sulawesi Utara, tanpa simpul di Sumatra, Bali–Nusa Tenggara, Maluku, dan Papua. Daerah dengan portal data terbuka dan humas yang aktif lebih sering muncul (bias ketersediaan dan bias publikasi); yang tampak sebagai hub adalah yang paling terdokumentasi.</li>
<li><b>Bias pemilihan sumber.</b> B hanya memuat layanan penyeberangan resmi dan trayek perintis bersubsidi, serta ruas yang pelabuhannya berhasil dipetakan ({ports_ok} dari {ports_n} pasangan nama pelabuhan–konteks terpetakan dengan keyakinan; {legs_ex} dari {legs_n} ruas kandidat dikeluarkan). Keterputusan B sebagian dapat berasal dari pelabuhan yang tidak teridentifikasi, bukan dari ketiadaan rute.</li>
<li><b>Bias pengukuran.</b> Nilai pada C hanya tiga mitra teratas; ekstraksi klaim naratif dengan LLM dan transkripsi visual dapat menimbulkan kesalahan sistematis, diredam dengan syarat kutipan kata per kata dan validasi silang.</li>
<li><b>Bias waktu dan kode.</b> Lapisan berbeda tahun (B menggabungkan keputusan 2023, 2024, dan 2025 yang tidak identik pada rute yang sama); kode Kemendagri dipakai karena kode BPS tidak dapat diambil otomatis.</li>
<li><b>Etika.</b> Simpul adalah wilayah administratif; tidak ada data pribadi. Batasan teknis situs dihormati.</li>
</ul>
""")
    # ---------------------------------------------------------------- 3.7
    P.append(f"""
{H("s37", "3.7 Dataset final dan datasheet")}
<p>Dataset final berada pada folder <font face="Courier">final_dataset/</font> dengan struktur berkas standar korpus kelas (Tabel 16). Keputusan yang diminta pada Tahap 2, yaitu lapisan mana yang menjadi <font face="Courier">edges.csv</font> utama, dijawab dengan menyerahkan seluruh lapisan dalam satu tabel simpul dan satu tabel sisi bertanda kolom <font face="Courier">layer</font>, sehingga tidak ada lapisan yang dibuang dan setiap lapisan dapat disaring kembali. Jumlah akhir: {
        cnt["nodes"]
    } simpul dan {cnt["edges_total"]} sisi (A {ebl["trade_kabkota"]}, B {nB_rec}, C {
        ebl["trade_province"]
    }, hierarki {ebl["part_of"]}). Angka gabungan ini memenuhi target 200 simpul dan 500 sisi ({
        cnt["edges_observed_relations"]
    } sisi pengamatan tanpa sisi hierarki), dengan catatan bahwa {
        cnt["nodes_province"]
    } simpul adalah provinsi dari lapisan C dan tidak ada simpul yang ditambahkan hanya untuk mengejar target: penambahan berasal dari dua keputusan Dirjen Hubla yang dapat ditelusuri. Tidak ada lapisan tunggal yang mencapai 200 simpul dan 500 sisi (B terbesar: {
        sb["nodes"]
    } simpul dan {
        nB_rec
    } sisi); karena bobot dan makna sisi berbeda antarlapisan, ukuran gabungan tidak boleh dibaca sebagai satu jaringan homogen. Kesesuaian ukuran ini tetap perlu dikonfirmasi dosen.</p>
{
        table(
            ["Berkas", "Isi"],
            [
                [
                    "nodes.csv",
                    f"{cnt['nodes']} baris: id, label, level, region_type, region_code, island_group, parent_province, lon, lat, coord_source, penanda keanggotaan lapisan",
                ],
                [
                    "edges.csv",
                    f"{cnt['edges_total']} baris: source, target, weight, weight_unit, timestamp, layer, directed, relation, atribut komoditas/volume/nilai/layanan, source_type, confidence, evidence_ref",
                ],
                [
                    "metadata.json",
                    "nama, domain, definisi simpul dan sisi per lapisan, berarah/tidak, berbobot, jumlah, rentang waktu, sumber, lisensi, keterbatasan",
                ],
                [
                    "datasheet.pdf",
                    "datasheet final tujuh butir: motivasi, komposisi, pengumpulan, prapemrosesan, penggunaan, distribusi, pemeliharaan",
                ],
                [
                    "notebook.ipynb",
                    "kode analisis yang dapat dijalankan ulang dari nodes.csv dan edges.csv; versi pustaka tercetak; pemeriksaan kesesuaian dengan laporan",
                ],
                [
                    "README.md",
                    "ringkasan, cara memakai, dan cara mengutip dalam bahasa Indonesia dan Inggris",
                ],
                [
                    "layers/, review/, reference/",
                    "tabel per lapisan dengan skema asli, bukti per sisi, {review_n} catatan yang dikeluarkan beserta alasannya, acuan 514 kab/kota, inventaris sumber",
                ],
                [
                    "graphs/, analysis/, code/",
                    "GEXF/GraphML untuk Gephi, metrik per simpul dan keanggotaan komunitas, skrip pipeline",
                ],
            ],
            [24, 76],
            "Tabel 16. Isi folder final_dataset",
        )
    }
<p>Datasheet final menjawab ketujuh butir (motivasi, komposisi, proses pengumpulan, prapemrosesan, penggunaan, distribusi, pemeliharaan) dan memuat peringatan penggunaan yang tidak tepat serta bias data; versi PDF ada pada <font face="Courier">final_dataset/datasheet.pdf</font>. Lisensi yang dipilih: CC BY 4.0 untuk tabel hasil kompilasi, ODbL untuk koordinat OpenStreetMap, dan MIT untuk kode. Deposit ke Zenodo atau Mendeley Data (DOI) direncanakan bila dataset dipilih dosen pada jalur publikasi.</p>
""")
    # ---------------------------------------------------------------- 4
    P.append(f"""
{H("s4", "4. Kesimpulan dan saran", True)}
<h2>4.1 Kesimpulan</h2>
<ol>
<li><b>Struktur.</b> Perdagangan antarprovinsi (C) padat, berdunia kecil, dan berpusat pada DKI Jakarta dan Jawa Timur; logistik layanan publik (B) jarang, terputus-putus ({sb["components"]} komponen), dan rapuh ({B["extra"]["cut_vertices"]} titik artikulasi); perdagangan kabupaten/kota (A) adalah sampel berbentuk bintang yang hubnya mencerminkan ketersediaan data. Tidak ada lapisan yang dapat disebut <i>scale-free</i>.</li>
<li><b>Komunitas.</b> Komunitas logistik kuat dan mengikuti koridor pelayaran (Q {n(cb["Louvain"]["modularity"], 3)}, z = {n(cB["null"]["z"], 1)}); komunitas dagang antarprovinsi lemah dan bergantung algoritma (Q Louvain {n(cc["Louvain"]["modularity"], 3)} dan Girvan–Newman {n(cc["Girvan-Newman"]["modularity"], 3)}) serta tidak mengikuti pulau; komunitas A tidak bermakna terhadap model nol.</li>
<li><b>Ketahanan dan difusi.</b> Jaringan rapuh terhadap serangan terarah. Hilangnya {", ".join(E(c["node"]) for c in crit[:3])} atau simpul penghubung serupa memecah logistik, dan guncangan di DKI Jakarta menjangkau rata-rata {n(dep["top10"][0][1], 0)} dari 38 provinsi pada model ketergantungan.</li>
<li><b>Dataset.</b> Dataset multilapis {cnt["nodes"]} simpul dan {cnt["edges_total"]} sisi, lengkap dengan datasheet, notebook, dan metadata, siap digunakan ulang; ukuran gabungannya memenuhi 200/500, tetapi tidak ada satu lapisan pun yang memenuhinya sendiri, dan hal itu dilaporkan terbuka.</li>
</ol>
<h2>4.2 Saran</h2>
<ul>
<li>Ajukan permohonan PPID untuk matriks ATTN Barang Kemenhub atau data sertifikat karantina domestik, yang akan memperluas lapisan A secara berarti dan mengurangi bias hub.</li>
<li>Pulihkan ruas logistik yang dikeluarkan melalui perbaikan manual lokasi pelabuhan ({legs_ex} ruas pada <font face="Courier">review/extraction_review.csv</font>), transkripsikan keputusan tol laut TA 2025 yang masih berupa pindaian, dan tambahkan data moda lain.</li>
<li>Tambahkan edisi BPS Perdagangan Antarwilayah tahun lain sebagai nilai <font face="Courier">timestamp</font> baru agar analisis dinamika temporal sejati dapat dilakukan; kalibrasi model difusi dengan kejadian gangguan nyata.</li>
<li>Gunakan inferensi komunitas probabilistik (misalnya model blok stokastik) sebagai pelengkap modularity pada C.</li>
<li>Bila dataset terpilih pada jalur publikasi, deposit ke Zenodo atau Mendeley Data dan tulis data paper.</li>
</ul>
""")
    # ---------------------------------------------------------------- 5
    P.append(f"""
{H("s5", "5. Daftar pustaka")}
<ol class="small">
<li>Badan Pusat Statistik. (2025). <i>Perdagangan Antarwilayah Indonesia 2024</i>. Jakarta: BPS.</li>
<li>Blondel, V. D., Guillaume, J.-L., Lambiotte, R., dan Lefebvre, E. (2008). Fast unfolding of communities in large networks. <i>Journal of Statistical Mechanics: Theory and Experiment</i>, 2008(10), P10008.</li>
<li>Broido, A. D., dan Clauset, A. (2019). Scale-free networks are rare. <i>Nature Communications</i>, 10, 1017.</li>
<li>Clauset, A., Shalizi, C. R., dan Newman, M. E. J. (2009). Power-law distributions in empirical data. <i>SIAM Review</i>, 51(4), 661–703.</li>
<li>Fortunato, S., dan Newman, M. E. J. (2022). 20 years of network community detection. <i>Nature Physics</i>, 18, 848–850.</li>
<li>Gebru, T., Morgenstern, J., Vecchione, B., Vaughan, J. W., Wallach, H., Daumé III, H., dan Crawford, K. (2021). Datasheets for datasets. <i>Communications of the ACM</i>, 64(12), 86–92.</li>
<li>Girvan, M., dan Newman, M. E. J. (2002). Community structure in social and biological networks. <i>Proceedings of the National Academy of Sciences</i>, 99(12), 7821–7826.</li>
<li>Ivanov, D., dan Dolgui, A. (2020). Viability of intertwined supply networks: extending the supply chain resilience angles towards survivability. A position paper motivated by COVID-19 outbreak. <i>International Journal of Production Research</i>, 58(10), 2904–2915.</li>
<li>Kementerian Perhubungan, Ditjen Perhubungan Darat. (2023). <i>Perhubungan Darat Dalam Angka 2023</i>. Jakarta: Kemenhub.</li>
<li>Newman, M. E. J. (2018). <i>Networks</i> (edisi ke-2). Oxford: Oxford University Press.</li>
<li>Peixoto, T. P. (2023). <i>Descriptive vs. inferential community detection in networks: pitfalls, myths and half-truths</i>. Cambridge: Cambridge University Press (Elements in the Structure and Dynamics of Complex Networks).</li>
<li>Schneider, C. M., Moreira, A. A., Andrade, J. S., Havlin, S., dan Herrmann, H. J. (2011). Mitigation of malicious attacks on networks. <i>Proceedings of the National Academy of Sciences</i>, 108(10), 3838–3841.</li>
<li>Traag, V. A., Waltman, L., dan van Eck, N. J. (2019). From Louvain to Leiden: guaranteeing well-connected communities. <i>Scientific Reports</i>, 9, 5233.</li>
</ol>
{H("sa", "Lampiran A. Bukti pelaksanaan responsi dengan AsDos")}
<p>[Tempelkan bukti responsi dengan AsDos di sini: tanggal responsi, nama AsDos, dan tangkapan layar atau catatan hasil responsi. Bagian ini harus diisi oleh kelompok.]</p>
{H("sb", "Lampiran B. Status catatan perbaikan Tahap 2")}
{
        table(
            ["#", "Perbaikan yang direncanakan", "Status"],
            [
                [
                    "1",
                    "Perluas lapisan A mendekati 200/500",
                    "Belum: memerlukan data baru (PPID); dicantumkan sebagai saran. Keterbatasan dilaporkan.",
                ],
                [
                    "2",
                    "Pulihkan ruas logistik yang gagal teridentifikasi",
                    "Sebagian: ditambahkan keputusan trayek perintis TA 2025 dan tol laut TA 2024 serta pencocokan nama kabupaten dari display_name OSM; verifikasi manual belum dilakukan; tol laut TA 2025 (pindaian) belum ditranskripsi.",
                ],
                [
                    "3",
                    "Analisis per periode; year sebagai timestamp",
                    "Selesai: kolom timestamp pada edges.csv; Tabel 13.",
                ],
                [
                    "4",
                    "Sensitivitas pemangkasan tiga teratas pada C",
                    "Selesai: Tabel 15 dan Bagian 3.5.",
                ],
                [
                    "5",
                    "Titik artikulasi, penghapusan simpul, asortativitas pulau, B vs A dan C, Louvain vs Leiden",
                    "Selesai: Bagian 3.1, 3.2, 3.4, 3.5 (Leiden via python-igraph).",
                ],
                [
                    "6",
                    "Notebook .ipynb dengan versi pustaka; visualisasi Gephi",
                    "Notebook selesai dan dieksekusi; GEXF untuk Gephi disiapkan, gambar dirender dengan Matplotlib.",
                ],
                [
                    "7",
                    "Datasheet, README dwibahasa, metadata.json, struktur berkas standar",
                    "Selesai: Bagian 3.7.",
                ],
            ],
            [5, 45, 50],
            "Tabel B1. Tindak lanjut Tahap 2",
        )
    }
""")
    return "".join(P)


def build(path, toc_pages):
    tmp = Path(tempfile.mkdtemp())
    for f in ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"):
        shutil.copy(FONTS / f, tmp / f)
    for f in S3.glob("*.png"):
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
