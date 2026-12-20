"""QA akhir basis data (sembilan pemeriksaan), versi Python untuk skema geoportal_aset.
  python uji/qa_db.py                 # basis data dari .env
  python uji/qa_db.py --srid 32749
Setiap baris diberi OK atau PERIKSA. Hasil juga disimpan ke hasil_uji/qa_akhir.txt. Kode keluar 1 bila ada PERIKSA.
"""
import argparse, os, re, sys
from sqlalchemy import text
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from db import engine

ap = argparse.ArgumentParser(); ap.add_argument("--srid", type=int, default=32749); ap.add_argument("--skema", default="public")
a = ap.parse_args()
WAJIB = ["judul", "produsen", "tahun_data", "crs_epsg", "lisensi", "atribusi"]
baris, periksa = [], 0
def catat(no, nama, tabel, ok, rinci):
    global periksa
    periksa += (not ok)
    baris.append(f"{no}. {nama:<28} {tabel:<22} {'OK' if ok else 'PERIKSA':<8} {rinci}")

with engine.connect() as c:
    q = lambda sql, **p: c.execute(text(sql), p).fetchall()
    gc = q("""SELECT g.f_table_name, g.f_geometry_column, g.srid, g.type, t.table_type FROM geometry_columns g
              JOIN information_schema.tables t ON t.table_schema = g.f_table_schema AND t.table_name = g.f_table_name
              WHERE g.f_table_schema = :s ORDER BY 1""", s=a.skema)
    tabel = [r for r in gc if r[4] == "BASE TABLE"]; view = [r[0] for r in gc if r[4] != "BASE TABLE"]
    catat(1, "Jumlah tabel spasial", "(semua)", len(tabel) > 0, f"{len(tabel)} tabel: {', '.join(r[0] for r in tabel)}" + (f" | view dilewati: {', '.join(view)}" if view else ""))
    meta = {r[0]: r for r in q(f"SELECT nama_tabel, {', '.join(WAJIB)}, layanan_wms FROM dataset_metadata")}
    for nama, kol, srid, tipe, _ in tabel:
        assert re.fullmatch(r"\w+", nama) and re.fullmatch(r"\w+", kol)
        pk = q("""SELECT count(*) FROM pg_index i JOIN pg_class c ON c.oid=i.indrelid JOIN pg_namespace n ON n.oid=c.relnamespace
                  WHERE n.nspname=:s AND c.relname=:t AND i.indisprimary""", s=a.skema, t=nama)[0][0]
        catat(2, "Primary key", nama, pk > 0, "ada" if pk else "tidak ada: ALTER TABLE ... ADD PRIMARY KEY (id)")
        gi = q("""SELECT count(*) FROM pg_index i JOIN pg_class c ON c.oid=i.indrelid JOIN pg_class ic ON ic.oid=i.indexrelid
                  JOIN pg_am am ON am.oid=ic.relam JOIN pg_namespace n ON n.oid=c.relnamespace
                  WHERE n.nspname=:s AND c.relname=:t AND am.amname='gist'""", s=a.skema, t=nama)[0][0]
        catat(3, "Indeks GiST", nama, gi > 0, "ada" if gi else f"tidak ada: CREATE INDEX ON {nama} USING gist({kol})")
        catat(4, "SRID dan tipe geometri", nama, srid == a.srid and tipe.upper() != "GEOMETRY", f"SRID {srid}, tipe {tipe}")
        n = q(f'SELECT count(*) FROM "{a.skema}"."{nama}"')[0][0]
        catat(5, "Jumlah fitur", nama, n > 0, f"{n} fitur")
        bad = q(f'SELECT count(*) FROM "{a.skema}"."{nama}" WHERE "{kol}" IS NULL OR ST_IsEmpty("{kol}") OR NOT ST_IsValid("{kol}")')[0][0]
        catat(6, "Geometri null/kosong/tidak valid", nama, bad == 0, f"{bad} bermasalah")
        m = meta.get(nama)
        catat(7, "Tercatat di dataset_metadata", nama, m is not None, "tercatat" if m else "belum: INSERT INTO dataset_metadata (nama_tabel, judul, ...)")
        if m:
            kosong = [k for k, v in zip(WAJIB, m[1:7]) if v is None or str(v).strip() == ""]
            catat(8, "Metadata wajib lengkap", nama, not kosong, "lengkap" if not kosong else "kosong: " + ", ".join(kosong))
            catat(9, "Endpoint WMS tercatat", nama, bool(m[7]), m[7] or "layanan_wms kosong")
        else:
            catat(8, "Metadata wajib lengkap", nama, False, "tidak ada baris metadata"); catat(9, "Endpoint WMS tercatat", nama, False, "tidak ada baris metadata")
keluar = "\n".join(baris) + f"\n\nTotal: {len(baris)} pemeriksaan, {len(baris) - periksa} OK, {periksa} PERIKSA"
print(keluar)
os.makedirs("hasil_uji", exist_ok=True); open("hasil_uji/qa_akhir.txt", "w", encoding="utf-8").write(keluar)
sys.exit(1 if periksa else 0)
