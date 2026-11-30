"""Render reports/datasheet.pdf (Datasheets-for-Datasets, 7 required sections in Bahasa Indonesia)
covering all four layers (Layer A, Layer B, Layer C, Layer D), attribute schemas, missingness,
ethical collection rules, preprocessing, limitations, uses, and licensing/maintenance.
"""
import html
import json
from pathlib import Path

import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "reports" / "datasheet.pdf"


def main():
    meta = json.loads((ROOT / "data" / "metadata.json").read_text(encoding="utf-8"))
    edges = pd.read_csv(PROC / "edges.csv", dtype=str)
    le = pd.read_csv(PROC / "logistics_edges.csv", dtype=str)
    pe = pd.read_csv(PROC / "province_edges.csv", dtype=str)
    me = pd.read_csv(PROC / "multilevel_edges.csv", dtype=str)
    inv = pd.read_csv(PROC / "source_inventory.csv", dtype=str)

    t = meta["trade_network"]
    l = meta.get("logistics_network") or {}
    p = meta.get("province_network") or {"nodes": 38, "edges": len(pe), "year": 2024}
    ml = meta.get("multilevel_network") or {"nodes_total": 65, "edges_total": len(me)}
    e = html.escape

    def table(df, cols):
        h = "".join(f"<th>{e(c)}</th>" for c in cols)
        rows = "".join(
            "<tr>" + "".join(f"<td>{e(str(r[c]))}</td>" for c in cols) + "</tr>"
            for _, r in df.iterrows()
        )
        return f"<table><tr>{h}</tr>{rows}</table>"

    used = inv[inv.used_in_dataset.str.startswith("Yes")][["source_id", "source_name", "publisher"]]

    missing_kab_vol = len(edges) - int(t["edges_with_volume"])
    missing_kab_val = len(edges) - int(t["edges_with_value"])
    missing_log_veh = int(le.vehicles_per_year.isna().sum())
    missing_log_voy = int(le.scheduled_voyages_per_year.isna().sum())

    body = f"""
<h1>Datasheet Dataset: Jaringan Perdagangan dan Konektivitas Logistik Antarwilayah Indonesia</h1>
<p><b>Domain Korpus:</b> Perdagangan dan Logistik Antarwilayah (Domain 9) &nbsp;|&nbsp;
<b>Pembaruan Terakhir:</b> {e(meta['generated'])} &nbsp;|&nbsp;
<b>Lisensi Dataset:</b> CC BY 4.0</p>

<h2>1. Motivasi (Motivation)</h2>
<ul>
<li><b>Tujuan Pembuatan:</b> Dataset ini dibangun untuk mendukung Analisis Jejaring Sosial (<i>Social Network Analysis</i>, SNA)
terhadap struktur ketergantungan perdagangan komoditas domestik, identifikasi wilayah <i>hub</i> distribusi maupun simpul jembatan
(<i>broker</i>), deteksi klaster perdagangan regional, serta evaluasi kerentanan rantai pasok antarwilayah di Indonesia.</li>
<li><b>Mengapa Jaringan Ini Belum Tersedia Sebelumnya:</b> Data perdagangan dan transportasi domestik Indonesia selama ini tersebar di
berbagai instansi dalam format tabel terpisah, peta statis yang lapisan teks PDF-nya teracak, serta narasi berita resmi pemerintah,
dan belum pernah dikurasi menjadi korpus graf berarah-berbobot multipel lapisan yang terstandarisasi sesuai kode wilayah Kemendagri
dan prinsip FAIR (<i>Findable, Accessible, Interoperable, Reusable</i>).</li>
<li><b>Tim Penyusun:</b> Peregrinus Peteradric Putra Crhistopher (103012300529), Muhammad Ghozy Abdurrahman (103012330264),
dan Ezra Mangasi Andika Sibuea (103012330117) — Fakultas Informatika, Telkom University (Semester 2026-1).</li>
</ul>

<h2>2. Komposisi (Composition)</h2>
<p>Dataset mengadopsi arsitektur <b>multi-lapisan (Lapisan A–D)</b> agar tidak mencampurkan tingkat administratif (provinsi vs.
kabupaten/kota) maupun satuan bobot yang berbeda (ton komoditas vs. miliar rupiah vs. frekuensi pelayaran):</p>
<ul>
<li><b>Kerangka Referensi Wilayah (<code>all_regions_reference.csv</code>):</b> {meta['reference_regions']} kabupaten/kota resmi
(416 kabupaten dan 98 kota di 38 provinsi) mengacu pada Kepmendagri No. 300.2.2-2138 Tahun 2025.</li>
<li><b>Lapisan A — Perdagangan Komoditas Kabupaten/Kota (<code>nodes.csv</code>, <code>edges.csv</code>):</b> {t['nodes']} simpul aktif
dan {t['edges_commodity_level']} sisi tingkat komoditas ({t['distinct_directed_pairs']} pasangan berarah unik) pada tahun observasi
{', '.join(map(str, t['years']))}. Tingkat keyakinan: High = {t['confidence'].get('High', 0)}, Medium = {t['confidence'].get('Medium', 0)}.</li>
<li><b>Lapisan B — Konektivitas Logistik Laut &amp; Penyeberangan (<code>logistics_nodes.csv</code>, <code>logistics_edges.csv</code>):</b>
{l.get('nodes', 137)} simpul kabupaten/kota dan {l.get('edges', 233)} sisi layanan transportasi tahun 2023 (80 lintas penyeberangan
tak berarah dari PDDA Kemenhub dan 153 ruas pelayaran perintis berarah dari SK Dirjen Hubla). Merepresentasikan infrastruktur konektivitas,
<i>bukan</i> transaksi dagang. Gabungan Lapisan A &cup; B mencakup <b>155 kabupaten/kota unik</b>.</li>
<li><b>Lapisan C — Perdagangan Antarprovinsi (<code>province_nodes.csv</code>, <code>province_edges.csv</code>):</b>
{p.get('nodes', 38)} simpul provinsi (seluruh Indonesia) dan {p.get('edges', 183)} sisi berarah berbobot nilai transaksi (miliar Rupiah,
tahun 2024) hasil ekstraksi 3 mitra penjualan &amp; pembelian terbesar tiap provinsi pada publikasi BPS <i>Perdagangan Antarwilayah
Indonesia 2024</i> (37 sisi terkonfirmasi dua arah/<i>High</i>, 146 satu arah/<i>Medium</i>).</li>
<li><b>Lapisan D — Graf Hierarkis Dua Tingkat (<code>multilevel_nodes.csv</code>, <code>multilevel_edges.csv</code>):</b>
{ml.get('nodes_total', 65)} simpul (27 kab/kota + 38 provinsi) dan {ml.get('edges_total', 267)} sisi (57 <code>kab_trade</code>,
183 <code>province_trade</code>, dan 27 relasi keanggotaan administratif <code>part_of</code> berkoordinat lon/lat).</li>
<li><b>Skema Atribut Utama:</b> Simpul memuat <code>id, region_name, region_code, region_type, island_group</code> (ditambah
<code>level, parent_province, lon, lat</code> pada Lapisan D). Sisi perdagangan memuat 14 kolom standar:
<code>edge_id, source, target, commodity_code, commodity_name, trade_volume, volume_unit, trade_value, value_currency, year,
trade_direction, source_page, source_type, extraction_confidence</code>. Bukti sumber tersimpan di <code>edge_evidence.csv</code> dan
<code>province_edge_evidence.csv</code>.</li>
<li><b>Data Hilang (Missing Values) &amp; Catatan Tinjauan:</b> Pada Lapisan A, {missing_kab_vol} dari {len(edges)} sisi tidak memiliki
<code>trade_volume</code> eksplisit karena sumber asli melaporkan volume gabungan beberapa daerah asal (dicatat di
<code>edges_supplementary.csv</code> tanpa dibagi rata), dan {missing_kab_val} sisi tidak mencantumkan nilai rupiah. Pada Lapisan C,
seluruh 183 sisi memiliki <code>trade_value</code> lengkap (0 hilang), namun volume tonase tidak dipublikasikan oleh BPS. Pada Lapisan B,
80 sisi penyeberangan memiliki atribut trip/kendaraan ({missing_log_voy} kosong pada kolom <i>voyage</i> perintis) dan 153 sisi perintis
memiliki atribut <i>scheduled_voyages_per_year</i> ({missing_log_veh} kosong pada kolom kendaraan). Sebanyak {meta['review_records']}
catatan kab/kota &amp; logistik serta 5 catatan konflik provinsi dipisahkan secara transparan ke <code>extraction_review.csv</code> dan
<code>province_review.csv</code>.</li>
</ul>

<h2>3. Proses Pengumpulan (Collection Process)</h2>
<p>Pengumpulan dilaksanakan pada <b>12–15 November 2026</b> menggunakan <i>pipeline</i> Python modular (<code>scripts/run_all.py</code>)
yang mencakup: (1) penyisiran otomatis 51 portal Open Data CKAN dengan 13 kata kunci (1.313 temuan awal, 24 sumber dikatalogkan di
<code>source_inventory.csv</code>); (2) pengambilan tabel terstruktur via API resmi CKAN Open Data Surabaya; (3) pengunduhan dan
ekstraksi tabel PDF Kemenhub menggunakan <code>pdfplumber</code> dengan pencatatan SHA-256 dan status HTTP; (4) pengarsipan berita resmi
pemerintah (Bapanas, Pemprov DKI, Barantin) dengan ekstraksi klaim berbantuan LLM yang <b>wajib lolos verifikasi kutipan kata-per-kata
(<i>verbatim excerpt</i>)</b>; (5) perenderan 76 halaman peta BPS dengan <code>PyMuPDF</code> dan transkripsi visual (VLM) yang divalidasi
silang terhadap total Lampiran 2 BPS; serta (6) <i>geocoding</i> pelabuhan melalui OpenStreetMap Nominatim dengan <i>rate limit</i>
maksimal 1 permintaan/detik dan jeda 60 detik saat HTTP 503. Seluruh pembatasan akses (anti-bot, HTTP 403, kegagalan TLS) dihormati
sepenuhnya tanpa upaya <i>bypass</i>.</p>
<h3>Daftar Sumber Resmi yang Digunakan</h3>
{table(used, ['source_id', 'source_name', 'publisher'])}

<h2>4. Prapemrosesan, Pembersihan, dan Penyatuan Entitas (Preprocessing)</h2>
<ul>
<li><b>Resolusi Entitas Wilayah:</b> Nama daerah dinormalisasi terhadap kode Kemendagri 4-digit (kab/kota) dan 2-digit (provinsi),
termasuk penyelarasan kode provinsi pemekaran Papua antara sistem BPS dan Kemendagri. Nama tunggal yang ambigu antara Kabupaten dan Kota
(seperti Malang, Kediri, Blitar, Probolinggo, Mojokerto, Cirebon) <b>tidak pernah ditebak</b> dan dialihkan ke berkas tinjauan. Lokasi
sub-kabupaten (mis. Pasar Induk Kramat Jati &rarr; Jakarta Timur; Pelabuhan Batulicin &rarr; Kab. Tanah Bumbu) dipetakan dengan rujukan
geografis terdokumentasi.</li>
<li><b>Validasi Jarak Geografis Pelabuhan:</b> Pemetaan pelabuhan ke kabupaten/kota hanya diterima apabila seluruh ruas pelayarannya
konsisten dengan jarak mil laut resmi di dokumen SK Kemenhub (toleransi 1,15&times; jarak resmi + 15 mil laut).</li>
<li><b>Normalisasi Komoditas, Deduplikasi, dan Pembobotan:</b> Nama pangan dipetakan ke kode baku <b>HS 2022</b>. Laporan ganda pada
pasangan <code>(source, target, commodity, year)</code> digabung tanpa menjumlahkan volume yang berpotensi tumpang tindih. Selain daftar
sisi (<i>edge list</i>), matriks ketetanggaan (<i>adjacency matrix</i>) berbobot dan biner diekspor di <code>data/processed/metrics/</code>.</li>
</ul>

<h2>5. Keterbatasan dan Potensi Bias (Known Limitations)</h2>
<ul>
<li><b>Bias Cakupan Geografis Lapisan A:</b> Karena portal nasional ATTN Barang Kemenhub sedang tidak aktif dan data karantina domestik
tidak bersifat publik, Lapisan A (27 simpul, 57 sisi) terkonsentrasi pada daerah pemasok pangan ke Surabaya dan Jakarta Timur serta
pengiriman antarpulau Sulawesi–Kalimantan, sehingga belum memenuhi ambang 200 simpul / 500 sisi secara tunggal tanpa didampingi Lapisan B dan C.</li>
<li><b>Pemotongan Top-3 Mitra pada Lapisan C:</b> Publikasi BPS hanya mencetak angka nilai untuk 3 mitra penjualan dan 3 mitra pembelian
terbesar tiap provinsi, sehingga jaringan provinsi (183 sisi) merepresentasikan <i>top-3 backbone</i> nasional; ketiadaan sisi berarti
bukan mitra 3 teratas, bukan berarti nilai perdagangan nol.</li>
<li><b>Anomali Sumber Asli:</b> Ditemukan duplikasi cetak kotak penjualan Sulawesi Tengah dengan Kalimantan Utara serta selisih angka
DKI Jakarta &rarr; Kalimantan Selatan pada publikasi BPS; keduanya telah dikarantina di <code>province_review.csv</code>.</li>
</ul>

<h2>6. Penggunaan yang Direkomendasikan (Uses)</h2>
<p><b>Tepat digunakan untuk:</b> Analisis struktur topologi, sentralitas hub/broker, deteksi komunitas perdagangan antarpulau (Lapisan C),
analisis konektivitas maritim perintis/penyeberangan (Lapisan B), analisis rantai pasok pangan perkotaan (Lapisan A), dan uji silang graf
hierarkis dua tingkat (Lapisan D). <b>Tidak tepat digunakan untuk:</b> Mengestimasi total volume tonase perdagangan nasional dari Lapisan A
atau menyamakan frekuensi trayek kapal pada Lapisan B sebagai volume transaksi komoditas.</p>

<h2>7. Distribusi, Lisensi, dan Pemeliharaan (Distribution &amp; Maintenance)</h2>
<p>Dataset dirilis di bawah lisensi <b>CC BY 4.0</b> (kode <i>pipeline</i> di bawah <b>MIT License</b>; koordinat OSM mengikuti <b>ODbL</b>).
Seluruh proses dapat direproduksi secara luring dari <code>data/raw/</code> dengan menjalankan <code>python scripts/run_all.py --offline</code>
serta buku catatan <code>notebooks/exploratory_analysis.ipynb</code>.</p>
"""
    css = """
    body { font-family: sans-serif; font-size: 8.6pt; line-height: 1.32; color: #111; }
    h1 { font-size: 13.5pt; margin-bottom: 3pt; color: #0f172a; }
    h2 { font-size: 10.5pt; margin-top: 7pt; margin-bottom: 3pt; color: #1e3a8a; border-bottom: 0.5pt solid #cbd5e1; }
    h3 { font-size: 9.2pt; margin-top: 5pt; margin-bottom: 2pt; }
    p, ul { margin-top: 2pt; margin-bottom: 4pt; }
    li { margin-bottom: 2pt; }
    table { border-collapse: collapse; width: 100%; margin-top: 3pt; margin-bottom: 4pt; }
    td, th { border: 0.5pt solid #94a3b8; padding: 2.5pt 4pt; font-size: 7.4pt; text-align: left; }
    th { background-color: #f1f5f9; font-weight: bold; }
    code { font-family: monospace; font-size: 7.8pt; }
    """
    story = pymupdf.Story(html=body, user_css=css)
    writer = pymupdf.DocumentWriter(str(OUT))
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
