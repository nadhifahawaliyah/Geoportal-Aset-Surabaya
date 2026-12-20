"""Mengumpulkan hasil evaluasi (QA basis data, uji kinerja, SUS, indeks kesiapan IIG) ke satu Excel dan satu Word.
Membaca keluaran skrip dosen, jadi jalankan dulu skrip-skrip itu. Bagian yang datanya belum ada otomatis dilewati.

  pip install openpyxl python-docx
  python uji\\kumpulkan_hasil.py
Hasil: hasil_uji\\hasil_evaluasi.xlsx (SUS dan kesiapan memakai rumus, bisa diedit) dan hasil_uji\\hasil_evaluasi.docx (tabel siap ditempel ke laporan).

Opsi (bila file tidak ditemukan otomatis di bawah folder proyek):
  --paket <folder paket dosen>   --qa <qa_akhir.sql>   --sus <uji_pengguna_sus.csv>   --kesiapan <evaluasi_kesiapan_iig.csv>
  --kinerja <hasil_kinerja_sebelum.csv> <hasil_kinerja_sesudah.csv>      (satu atau beberapa file; nama file jadi label)
"""
import argparse, csv, statistics, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--paket"); ap.add_argument("--qa"); ap.add_argument("--sus"); ap.add_argument("--kesiapan"); ap.add_argument("--kinerja", nargs="*")
ap.add_argument("--keluar", default=str(ROOT / "hasil_uji")); ap.add_argument("--batas", type=float, default=5.0)
a = ap.parse_args()
Path(a.keluar).mkdir(parents=True, exist_ok=True)
DASAR = Path(a.paket) if a.paket else ROOT

def cari(pola, eksplisit=None):
    if eksplisit: return [Path(p) for p in (eksplisit if isinstance(eksplisit, list) else [eksplisit])]
    return sorted(p for p in DASAR.rglob(pola) if "raw" not in p.parts and "__pycache__" not in p.parts)

def baca_csv(p):
    teks = Path(p).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    sep = ";" if teks and teks[0].count(";") > teks[0].count(",") else ","
    return list(csv.DictReader(teks, delimiter=sep))

# ---------------------------------------------------------------- 1. QA
qa_kol = qa_baris = None
f_qa = cari("qa_akhir.sql", a.qa)
if f_qa:
    try:
        from db import engine
        fungsi = f_qa[0].read_text(encoding="utf-8").split("\\pset")[0]      # bagian CREATE FUNCTION; baris meta-perintah psql dibuang
        raw = engine.raw_connection()
        try:
            cur = raw.cursor(); cur.execute(fungsi); cur.execute("SELECT * FROM pg_temp.qa_akhir()")
            qa_kol = [d[0] for d in cur.description]; qa_baris = [list(r) for r in cur.fetchall()]
        finally: raw.close()
        print(f"QA: {len(qa_baris)} baris dari {f_qa[0]}")
    except Exception as e: print("QA dilewati:", str(e)[:200])
else: print("QA dilewati: qa_akhir.sql tidak ditemukan (pakai --qa)")

# ---------------------------------------------------------------- 2. Kinerja
def p95(v):
    v = sorted(v); return v[min(len(v) - 1, int(round(0.95 * (len(v) - 1))))]
kinerja = {}   # label -> daftar (jenis, layer, berhasil, n, median, p95, maks, status)
for f in cari("hasil_kinerja*.csv", a.kinerja):
    g = {}
    for r in baca_csv(f): g.setdefault((r["jenis"], r["layer"]), []).append(r)
    hasil = []
    for (j, l), rs in g.items():
        ok = [float(r["respons_awal_s"]) for r in rs if str(r["berhasil"]).strip().lower() in ("true", "1", "ya")]
        if ok:
            md, q, mx = statistics.median(ok), p95(ok), max(ok)
            hasil.append([j, l, len(ok), len(rs), round(md, 3), round(q, 3), round(mx, 3), "MEMENUHI" if q <= a.batas else "PERLU PERBAIKAN"])
        else: hasil.append([j, l, 0, len(rs), None, None, None, "GAGAL"])
    kinerja[f.stem.replace("hasil_kinerja", "").strip("_- ") or "hasil"] = hasil
print("Kinerja:", ", ".join(kinerja) or "tidak ada file hasil_kinerja*.csv")

# ---------------------------------------------------------------- 3. SUS dan tugas
sus = []
f_sus = cari("uji_pengguna_sus.csv", a.sus)
for f in f_sus[:1]:
    sus = [r for r in baca_csv(f) if (r.get("penguji") or "").strip() and not r["penguji"].strip().startswith("#")]
print("SUS:", f"{len(sus)} penguji" if sus else "belum ada data penguji")
def nilai_sus(r):
    q = [int(float(r[f"q{i}"])) for i in range(1, 11)]
    return sum((v - 1) if i % 2 == 0 else (5 - v) for i, v in enumerate(q)) * 2.5
def kat_sus(m): return "sangat baik" if m >= 80.3 else "baik" if m >= 68 else "cukup" if m >= 51 else "kurang"

# ---------------------------------------------------------------- 4. Kesiapan
BOBOT = {"Kebijakan": 15, "Kelembagaan": 15, "Teknologi": 20, "SDM": 25, "Standar": 25}
kes = []
for f in cari("evaluasi_kesiapan_iig.csv", a.kesiapan)[:1]: kes = baca_csv(f)
def skor_kes(r):
    s = (r.get("skor") or "").strip(); return float(s) if s != "" else None
kes_ada = any(skor_kes(r) is not None for r in kes)
print("Kesiapan:", f"{len(kes)} indikator" + ("" if kes_ada else " (belum ada skor)") if kes else "file tidak ditemukan")

# ================================================================= EXCEL
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter as L
F, FB, FIN = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True), Font(name="Arial", size=10, color="0000FF")
HDR = PatternFill("solid", fgColor="1F2A44"); FH = Font(name="Arial", size=10, bold=True, color="FFFFFF")
OKF, BADF = PatternFill("solid", fgColor="D9F2D9"), PatternFill("solid", fgColor="F8D7DA")
tip = Side(style="thin", color="BBBBBB"); KOTAK = Border(left=tip, right=tip, top=tip, bottom=tip)
wb = Workbook(); wb.remove(wb.active)

def lembar(nama, judul, catatan=None):
    ws = wb.create_sheet(nama); ws["A1"] = judul; ws["A1"].font = Font(name="Arial", size=13, bold=True)
    if catatan: ws["A2"] = catatan; ws["A2"].font = Font(name="Arial", size=9, italic=True)
    return ws
def kepala(ws, baris, kolom):
    for j, k in enumerate(kolom, 1):
        c = ws.cell(baris, j, k); c.font, c.fill, c.border = FH, HDR, KOTAK; c.alignment = Alignment(wrap_text=True, vertical="center")
def isi(ws, baris, nilai, font=F):
    for j, v in enumerate(nilai, 1):
        c = ws.cell(baris, j, v); c.font, c.border = font, KOTAK
def lebar(ws, w):
    for j, x in enumerate(w, 1): ws.column_dimensions[L(j)].width = x

if qa_baris:
    ws = lembar("QA", "QA akhir basis data", f"Keluaran qa_akhir.sql, dijalankan {datetime.now():%Y-%m-%d %H:%M}. OK = siap; PERIKSA = perlu ditindaklanjuti.")
    kepala(ws, 4, qa_kol)
    for i, r in enumerate(qa_baris, 5):
        isi(ws, i, r)
        st = ws.cell(i, qa_kol.index("status") + 1); st.fill = OKF if st.value == "OK" else BADF
    n = len(qa_baris); k = qa_kol.index("status") + 1; kl = L(k)
    ws.cell(n + 7, 1, "Jumlah OK").font = FB;      ws.cell(n + 7, 2, f'=COUNTIF({kl}5:{kl}{n+4},"OK")').font = F
    ws.cell(n + 8, 1, "Jumlah PERIKSA").font = FB; ws.cell(n + 8, 2, f'=COUNTIF({kl}5:{kl}{n+4},"PERIKSA")').font = F
    lebar(ws, [6, 38, 26, 22, 10]); ws.freeze_panes = "A5"

if kinerja:
    ws = lembar("Kinerja", "Uji kinerja layanan WMS/WFS", f"Acuan INSPIRE: P95 respons awal <= {a.batas:g} detik. Sumber: hasil_kinerja*.csv (skrip uji_kinerja.py).")
    kolom = ["Label", "Request", "Layer", "Berhasil", "Total", "Median (s)", "P95 (s)", "Maks (s)", "Status"]
    kepala(ws, 4, kolom); r0 = 5
    for lab, hs in kinerja.items():
        for h in hs:
            isi(ws, r0, [lab] + h); st = ws.cell(r0, 9); st.fill = OKF if st.value == "MEMENUHI" else BADF; r0 += 1
    lebar(ws, [12, 24, 26, 10, 8, 11, 10, 10, 18]); ws.freeze_panes = "A5"

if sus:
    ws = lembar("SUS", "System Usability Scale", "Nilai q1..q10 (biru) bisa diedit; skor dan rata-rata dihitung dengan rumus: butir ganjil (x-1), genap (5-x), jumlah x 2,5.")
    kepala(ws, 4, ["Penguji", "Peran"] + [f"q{i}" for i in range(1, 11)] + ["Skor SUS", "Komentar"])
    for i, r in enumerate(sus, 5):
        isi(ws, i, [r["penguji"], r.get("peran", "")] + [int(float(r[f"q{k}"])) for k in range(1, 11)] + [None, r.get("komentar", "")])
        for j in range(3, 13): ws.cell(i, j).font = FIN
        ws.cell(i, 13, f"=((C{i}-1)+(5-D{i})+(E{i}-1)+(5-F{i})+(G{i}-1)+(5-H{i})+(I{i}-1)+(5-J{i})+(K{i}-1)+(5-L{i}))*2.5").font = FB
    e = 4 + len(sus); b = e + 2
    for k, (lb, rm) in enumerate([("Jumlah penguji", f"=COUNT(M5:M{e})"), ("Rata-rata SUS", f"=AVERAGE(M5:M{e})"),
        ("Kategori", f'=IF(B{b+1}>=80.3,"sangat baik",IF(B{b+1}>=68,"baik",IF(B{b+1}>=51,"cukup","kurang")))')]):
        ws.cell(b + k, 1, lb).font = FB; ws.cell(b + k, 2, rm).font = F
    ws.cell(b + 3, 1, "Acuan: 68 = rata-rata; >= 80,3 = sangat baik (Sauro & Lewis). Skala 0-100, bukan persen.").font = Font(name="Arial", size=9, italic=True)
    ws["B" + str(b + 1)].number_format = "0.0"
    lebar(ws, [16, 22] + [5] * 10 + [10, 40]); ws.freeze_panes = "C5"
    if any((sus[0].get(f"t{i}_berhasil") or "").strip() for i in range(1, 6)):
        wt = lembar("Tugas", "Uji tugas pengguna", "ya/tidak dan waktu (detik) per penguji. Ringkasan dihitung dengan rumus.")
        kepala(wt, 4, ["Penguji"] + [x for i in range(1, 6) for x in (f"t{i}_berhasil", f"t{i}_detik")])
        for i, r in enumerate(sus, 5):
            isi(wt, i, [r["penguji"]] + [(r.get(f"t{k}_berhasil") or "").strip().lower() if c == 0 else (float(r[f"t{k}_detik"]) if (r.get(f"t{k}_detik") or "").strip() else None)
                                       for k in range(1, 6) for c in (0, 1)])
            for j in range(2, 12): wt.cell(i, j).font = FIN
        s0 = e + 2
        kepala(wt, s0, ["Tugas", "Berhasil", "Penguji", "Keberhasilan", "Median waktu (s)"])
        for k in range(1, 6):
            kb, kd, r = L(2 * k), L(2 * k + 1), s0 + k
            isi(wt, r, [f"Tugas {k}", f'=COUNTIF({kb}5:{kb}{e},"ya")', f'=COUNTA({kb}5:{kb}{e})', f"=IF(C{r}=0,0,B{r}/C{r})", f"=IFERROR(MEDIAN({kd}5:{kd}{e}),\"-\")"])
            wt.cell(r, 4).number_format = "0%"
        lebar(wt, [14] + [12] * 10)

if kes:
    ws = lembar("Kesiapan", "Indeks kesiapan IIG (penilaian mandiri)", "Skor 0 = belum ada, 1 = sebagian, 2 = lengkap dan ada bukti. Isi skor (biru); capaian dan indeks dihitung dengan rumus.")
    kepala(ws, 4, ["No", "Komponen", "Indikator", "Skor", "Bukti kelompok"])
    for i, r in enumerate(kes, 5):
        isi(ws, i, [r["no"], r["komponen"], r["indikator"], skor_kes(r), r.get("bukti_kelompok", "")]); ws.cell(i, 4).font = FIN
        ws.cell(i, 3).alignment = Alignment(wrap_text=True, vertical="top")
    e = 4 + len(kes); s0 = e + 3
    kepala(ws, s0, ["", "Komponen", "Bobot", "Skor", "Maks", "Capaian", "Nilai"])
    for k, (nm, bw) in enumerate(BOBOT.items(), 1):
        r = s0 + k
        isi(ws, r, ["", nm, bw, f"=SUMIF($B$5:$B${e},B{r},$D$5:$D${e})", f'=COUNTIFS($B$5:$B${e},B{r},$D$5:$D${e},"<>")*2', f"=IF(E{r}=0,0,D{r}/E{r})", f"=F{r}*C{r}"])
        ws.cell(r, 6).number_format = "0%"; ws.cell(r, 7).number_format = "0.0"
    t = s0 + len(BOBOT) + 1
    ws.cell(t, 2, "Indeks kesiapan (maks 100)").font = FB; ws.cell(t, 7, f"=SUM(G{s0+1}:G{t-1})").font = FB; ws.cell(t, 7).number_format = "0.0"
    ws.cell(t + 1, 2, "Komponen capaian terendah").font = FB
    ws.cell(t + 1, 7, f"=INDEX(B{s0+1}:B{t-1},MATCH(MIN(F{s0+1}:F{t-1}),F{s0+1}:F{t-1},0))").font = F
    lebar(ws, [5, 14, 70, 8, 40, 10, 10])

if not wb.sheetnames: sys.exit("Tidak ada data yang bisa dikumpulkan. Jalankan dulu skrip uji (QA, kinerja, SUS, kesiapan).")
p_x = Path(a.keluar) / "hasil_evaluasi.xlsx"; wb.save(p_x); print("Excel:", p_x)

# ================================================================= WORD
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
d = Document()
d.styles["Normal"].font.name = "Arial"; d.styles["Normal"].font.size = Pt(10)
for h in ("Title", "Heading 1", "Heading 2"): d.styles[h].font.name = "Arial"
d.add_heading("Hasil evaluasi geoportal", 0)
d.add_paragraph(f"Dikumpulkan otomatis pada {datetime.now():%d-%m-%Y %H:%M}. Tabel di bawah dapat ditempel ke laporan akhir.")
def tabel(kolom, baris, ukuran=9, lebar_kolom=None):
    t = d.add_table(rows=1, cols=len(kolom)); t.style = "Table Grid"
    for j, k in enumerate(kolom):
        t.rows[0].cells[j].text = ""; r = t.rows[0].cells[j].paragraphs[0].add_run(str(k)); r.bold = True; r.font.size = Pt(ukuran)
    for b in baris:
        cells = t.add_row().cells
        for j, v in enumerate(b):
            cells[j].text = ""; cells[j].paragraphs[0].add_run("" if v is None else (f"{v:.3f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v))).font.size = Pt(ukuran)
    d.add_paragraph()
if qa_baris:
    d.add_heading("1. QA akhir basis data", 1)
    st = qa_kol.index("status"); n_ok = sum(1 for r in qa_baris if r[st] == "OK"); n_pr = len(qa_baris) - n_ok
    d.add_paragraph(f"Dari {len(qa_baris)} pemeriksaan, {n_ok} berstatus OK dan {n_pr} berstatus PERIKSA. Sumber: qa_akhir.sql.")
    tabel(qa_kol, qa_baris, 8)
if kinerja:
    d.add_heading("2. Uji kinerja layanan", 1)
    d.add_paragraph(f"Acuan INSPIRE: P95 respons awal GetMap tidak lebih dari {a.batas:g} detik. Waktu dalam detik.")
    for lab, hs in kinerja.items():
        d.add_heading(f"Pengukuran: {lab}", 2)
        tabel(["Request", "Layer", "Berhasil", "Total", "Median", "P95", "Maks", "Status"], hs)
    if len(kinerja) > 1:
        (l1, h1), (l2, h2) = list(kinerja.items())[0], list(kinerja.items())[-1]
        m2 = {(h[0], h[1]): h for h in h2}
        d.add_heading(f"Perbandingan {l1} dan {l2} (P95, detik)", 2)
        tabel(["Request", "Layer", l1, l2, "Selisih"], [[h[0], h[1], h[5], m2[(h[0], h[1])][5],
              (round(m2[(h[0], h[1])][5] - h[5], 3) if h[5] is not None and m2.get((h[0], h[1]), [None] * 6)[5] is not None else None)] for h in h1 if (h[0], h[1]) in m2])
if sus:
    d.add_heading("3. Uji pengguna (SUS)", 1)
    skor = [nilai_sus(r) for r in sus]; m = statistics.mean(skor)
    d.add_paragraph(f"{len(sus)} penguji. Rata-rata SUS = {m:.1f} dari 100, kategori {kat_sus(m)}. Acuan: 68 = rata-rata; 80,3 atau lebih = sangat baik.")
    tabel(["Penguji", "Peran", "Skor SUS", "Komentar"], [[r["penguji"], r.get("peran", ""), round(s, 1), r.get("komentar", "")] for r, s in zip(sus, skor)])
    if any((sus[0].get(f"t{i}_berhasil") or "").strip() for i in range(1, 6)):
        br = []
        for i in range(1, 6):
            h = [(r.get(f"t{i}_berhasil") or "").strip().lower() for r in sus]; w = [float(r[f"t{i}_detik"]) for r in sus if (r.get(f"t{i}_detik") or "").strip()]
            br.append([f"Tugas {i}", f"{h.count('ya')}/{len(h)}", f"{100 * h.count('ya') / len(h):.0f}%", f"{statistics.median(w):.0f}" if w else "-"])
        d.add_paragraph("Keberhasilan tugas:"); tabel(["Tugas", "Berhasil", "Persen", "Median waktu (detik)"], br)
if kes and kes_ada:
    d.add_heading("4. Indeks kesiapan IIG", 1)
    baris, tot = [], 0.0
    for nm, bw in BOBOT.items():
        sk = [skor_kes(r) for r in kes if r["komponen"].strip() == nm and skor_kes(r) is not None]
        cap = (sum(sk) / (2 * len(sk))) if sk else 0; tot += cap * bw
        baris.append([nm, bw, sum(sk), 2 * len(sk), f"{cap:.0%}", round(cap * bw, 1)])
    d.add_paragraph(f"Indeks kesiapan = {tot:.1f} dari 100. Komponen dengan capaian terendah menjadi prioritas perbaikan.")
    tabel(["Komponen", "Bobot", "Skor", "Maks", "Capaian", "Nilai"], baris)
p_d = Path(a.keluar) / "hasil_evaluasi.docx"; d.save(p_d); print("Word :", p_d)
