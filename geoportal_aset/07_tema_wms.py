# Menyiapkan semua layer peta utama untuk GeoServer (WMS): tabel tema per kecamatan dan per kelurahan (nilai + kelas warna per kegiatan),
# tabel fasilitas dengan nama wilayah, tabel batas kelas untuk legenda, lalu menerbitkan layer dan memasang style SLD.
# Urutan: 05_fasilitas.py -> 03_publish.py -> 06_styles.py -> python 07_tema_wms.py   (GeoServer harus menyala; .env berisi GS_PASSWORD)
# Jalankan ulang bila data aset/fasilitas berubah (nilai disimpan sebagai tabel supaya WMS cepat).
import colorsys, html, os, requests
import pandas as pd
from sqlalchemy import text
from db import engine

U = os.getenv("GS_URL", "http://localhost:8080/geoserver") + "/rest"
WS, DS = "sby", "postgis_aset"
TOL = 3  # toleransi penyederhanaan geometri (meter), tak terlihat di peta
RAMP = {  # sama dengan TEMA di app.py dan peta web
    "kepadatan": ["#fff1e0", "#ffc98a", "#ff9a3d", "#e8590c", "#8f2d00"],
    "aset":      ["#f4eaff", "#d9b8ff", "#b57bff", "#8a3dff", "#4a14a8"],
    "fasilitas": ["#e0fbf6", "#9eeedd", "#3fd5b8", "#0f9e86", "#06584d"],
}
KOLOM = {"kepadatan": "kelas_kepadatan", "aset": "kelas_aset", "fasilitas": "kelas_fasilitas"}
WARNA_FAS = {"Pendidikan": "#3276d2", "Kesehatan": "#e45d72", "Tempat ibadah": "#8b6bd6", "Taman & olahraga": "#2eaa78",
             "Transportasi": "#e6a33e", "Layanan publik": "#667985", "Ekonomi": "#cf6ba6"}

# ---------- SLD ----------
def stroke(tebal): return f'<Stroke><CssParameter name="stroke">#171329</CssParameter><CssParameter name="stroke-width">{tebal}</CssParameter></Stroke>'
def poligon(warna, tebal, op=0.9):
    return (f'<PolygonSymbolizer><Fill><CssParameter name="fill">{warna}</CssParameter><CssParameter name="fill-opacity">{op}</CssParameter></Fill>'
            f'{stroke(tebal)}</PolygonSymbolizer>')
def label(prop, maks, ukuran):
    return (f'<FeatureTypeStyle><Rule><MaxScaleDenominator>{maks}</MaxScaleDenominator><TextSymbolizer><Label><ogc:PropertyName>{prop}</ogc:PropertyName></Label>'
            f'<Font><CssParameter name="font-family">Arial</CssParameter><CssParameter name="font-size">{ukuran}</CssParameter><CssParameter name="font-weight">bold</CssParameter></Font>'
            '<Halo><Radius>2</Radius><Fill><CssParameter name="fill">#ffffff</CssParameter></Fill></Halo><Fill><CssParameter name="fill">#171329</CssParameter></Fill>'
            '</TextSymbolizer></Rule></FeatureTypeStyle>')
def sld(nama, *fts):
    return ('<?xml version="1.0" encoding="UTF-8"?><StyledLayerDescriptor version="1.0.0" xmlns="http://www.opengis.net/sld" '
            'xmlns:ogc="http://www.opengis.net/ogc" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<NamedLayer><Name>{nama}</Name><UserStyle><Title>{nama}</Title>{"".join(fts)}</UserStyle></NamedLayer></StyledLayerDescriptor>')
def sama(prop, nilai):
    return f"<ogc:PropertyIsEqualTo><ogc:PropertyName>{prop}</ogc:PropertyName><ogc:Literal>{html.escape(str(nilai))}</ogc:Literal></ogc:PropertyIsEqualTo>"
def fts(rules): return f"<FeatureTypeStyle>{rules}</FeatureTypeStyle>"

def sld_kelas(nama, tema, tebal, lbl):
    r = "".join(f"<Rule><Title>kelas {i}</Title><ogc:Filter>{sama(KOLOM[tema], i)}</ogc:Filter>{poligon(w, tebal)}</Rule>" for i, w in enumerate(RAMP[tema]))
    return sld(nama, fts(r + f'<Rule><ElseFilter/>{poligon("#bbbbbb", tebal, 1)}</Rule>'), lbl)

def aneka_hex(i):  # sama dengan aneka() di app.py: hsl(i*137 % 360, 85%, 58%)
    r, g, b = colorsys.hls_to_rgb(((i * 137) % 360) / 360, 0.58, 0.85)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))

def sld_polos(nama, prop, urut, tebal, lbl):
    r = "".join(f"<Rule><Title>{html.escape(n)}</Title><ogc:Filter>{sama(prop, n)}</ogc:Filter>{poligon(aneka_hex(i), tebal)}</Rule>" for i, n in enumerate(urut))
    return sld(nama, fts(r + f'<Rule><ElseFilter/>{poligon("#bbbbbb", tebal, 1)}</Rule>'), lbl)

def sld_fasilitas():
    def titik(w): return ('<PointSymbolizer><Graphic><Mark><WellKnownName>circle</WellKnownName><Fill><CssParameter name="fill">' + w +
                          '</CssParameter></Fill><Stroke><CssParameter name="stroke">#ffffff</CssParameter><CssParameter name="stroke-width">1.5</CssParameter></Stroke></Mark><Size>9</Size></Graphic></PointSymbolizer>')
    r = "".join(f"<Rule><Title>{html.escape(k)}</Title><ogc:Filter>{sama('kategori', k)}</ogc:Filter>{titik(w)}</Rule>" for k, w in WARNA_FAS.items())
    return sld("fasilitas_titik", fts(r + f'<Rule><ElseFilter/>{titik("#667985")}</Rule>'))

# ---------- hitung nilai & kelas ----------
def kuantil(v):
    v = sorted(float(x) for x in v if pd.notna(x))
    return [v[round(i * (len(v) - 1) / 5)] for i in range(6)]

def kelas(x, B):  # kelas 0 jika x <= B1; kelas i jika B[i] < x <= B[i+1]; kelas 4 jika x > B4
    if pd.isna(x): return None
    i = 0
    while i < 4 and x > B[i + 1]: i += 1
    return i

def hitung(level, unit, cnt, kegs, Bkep):
    """unit: id,nama,[kecamatan],kepadatan,luas_km2,jumlah_fasilitas | cnt: id,kegiatan,n -> tabel panjang (satu baris per wilayah per kegiatan) + batas kelas"""
    tot = cnt.groupby("id").n.sum()
    Bfas = kuantil(unit.jumlah_fasilitas)
    brk = []
    def catat(tema, keg, B): brk.append(dict(level=level, tema=tema, kegiatan=keg, **{f"b{i}": B[i] for i in range(6)}))
    catat("kepadatan", "Semua", Bkep); catat("fasilitas", "Semua", Bfas)
    out = []
    for g in kegs:
        s = tot if g == "Semua" else cnt[cnt.kegiatan == g].set_index("id").n
        d = unit.copy(); d["kegiatan"] = g
        d["jumlah_aset"] = d.id.map(s).fillna(0).astype(int)
        Ba = kuantil(d.jumlah_aset); catat("aset", g, Ba)
        d["aset_per_km2"] = (d.jumlah_aset / d.luas_km2.where(d.luas_km2 > 0)).round(2)
        d["kelas_kepadatan"] = pd.array([kelas(x, Bkep) for x in d.kepadatan], dtype="Int64")
        d["kelas_aset"] = pd.array([kelas(x, Ba) for x in d.jumlah_aset], dtype="Int64")
        d["kelas_fasilitas"] = pd.array([kelas(x, Bfas) for x in d.jumlah_fasilitas], dtype="Int64")
        out.append(d)
    return pd.concat(out, ignore_index=True), brk

if __name__ == "__main__":
    A = ("admin", os.environ["GS_PASSWORD"])

    # 1. bersihkan sisa versi lama (layer + view/tabel tema lama)
    for ft in ("v_tema_kecamatan", "tema_kecamatan", "tema_kec", "tema_kel", "fasilitas_wilayah"):
        r = requests.delete(f"{U}/workspaces/{WS}/datastores/{DS}/featuretypes/{ft}", params={"recurse": "true"}, auth=A)
        if r.status_code != 404: print("hapus layer", ft, r.status_code)
    for n in ("tema_kepadatan", "tema_jumlah_aset", "tema_jumlah_fasilitas", "tema_polos"):
        requests.delete(f"{U}/workspaces/{WS}/styles/{n}", params={"purge": "true"}, auth=A)

    # 2. tabel di PostGIS
    with engine.begin() as c:
        for s in ("DROP VIEW IF EXISTS v_tema_kecamatan", "DROP TABLE IF EXISTS tema_kecamatan, tema_kec, tema_kel, tema_batas, fasilitas_wilayah",
                  "DROP TABLE IF EXISTS tmp_tema_kec, tmp_tema_kel"):
            c.execute(text(s))
        c.execute(text("""CREATE TEMP TABLE aw AS
            SELECT a.id, coalesce(a.kegiatan, '') AS kegiatan, l.id AS kel_id, k.id AS kec_id
            FROM aset_tanah a
            LEFT JOIN batas_kelurahan l ON ST_Intersects(l.geom, ST_PointOnSurface(a.geom))
            LEFT JOIN batas_kecamatan k ON ST_Intersects(k.geom, ST_PointOnSurface(a.geom))"""))
        kegs = ["Semua"] + sorted(r[0] for r in c.execute(text("SELECT DISTINCT kegiatan FROM aw")))
        kec_u = pd.read_sql(text("""SELECT k.id, k.nama, k.kepadatan::float8 AS kepadatan,
            round((ST_Area(k.geom)/1e6)::numeric, 2)::float8 AS luas_km2,
            (SELECT count(*) FROM fasilitas_osm f WHERE ST_Intersects(k.geom, f.geom)) AS jumlah_fasilitas
            FROM batas_kecamatan k ORDER BY k.id"""), c)
        kel_u = pd.read_sql(text("""SELECT l.id, l.nama, k.nama AS kecamatan, k.kepadatan::float8 AS kepadatan,
            round((ST_Area(l.geom)/1e6)::numeric, 2)::float8 AS luas_km2,
            (SELECT count(*) FROM fasilitas_osm f WHERE ST_Intersects(l.geom, f.geom)) AS jumlah_fasilitas
            FROM batas_kelurahan l
            LEFT JOIN LATERAL (SELECT nama, kepadatan FROM batas_kecamatan k WHERE ST_Intersects(k.geom, ST_PointOnSurface(l.geom)) LIMIT 1) k ON true
            ORDER BY l.id"""), c)
        cnt_kec = pd.read_sql(text("SELECT kec_id AS id, kegiatan, count(*) AS n FROM aw WHERE kec_id IS NOT NULL GROUP BY 1, 2"), c)
        cnt_kel = pd.read_sql(text("SELECT kel_id AS id, kegiatan, count(*) AS n FROM aw WHERE kel_id IS NOT NULL GROUP BY 1, 2"), c)

        Bkep = kuantil(kec_u.kepadatan)
        d_kec, b_kec = hitung("kec", kec_u, cnt_kec, kegs, Bkep)
        d_kel, b_kel = hitung("kel", kel_u, cnt_kel, kegs, Bkep)   # kepadatan hanya ada per kecamatan: kelurahan memakai nilai & batas kecamatan induk
        d_kec.to_sql("tmp_tema_kec", c, index=False); d_kel.to_sql("tmp_tema_kel", c, index=False)
        pd.DataFrame(b_kec + b_kel).to_sql("tema_batas", c, index=False)
        for nama, tmp, sumber in (("tema_kec", "tmp_tema_kec", "batas_kecamatan"), ("tema_kel", "tmp_tema_kel", "batas_kelurahan")):
            c.execute(text(f"""CREATE TABLE {nama} AS SELECT t.*, ST_Multi(ST_SimplifyPreserveTopology(g.geom, {TOL})) AS geom
                               FROM {tmp} t JOIN {sumber} g ON g.id = t.id"""))
            c.execute(text(f"ALTER TABLE {nama} ALTER COLUMN geom TYPE geometry(MultiPolygon,32749) USING ST_SetSRID(geom,32749)"))
            c.execute(text(f"ALTER TABLE {nama} ADD COLUMN fid serial PRIMARY KEY"))
            c.execute(text(f"CREATE INDEX ON {nama} USING gist(geom)"))
            c.execute(text(f"CREATE INDEX ON {nama} (kegiatan)"))
            c.execute(text(f"DROP TABLE {tmp}"))
        c.execute(text("""CREATE TABLE fasilitas_wilayah AS
            SELECT f.id, f.kategori, f.props->>'name' AS nama,
                   coalesce(f.props->>'amenity', f.props->>'leisure', f.props->>'shop', f.props->>'highway', f.props->>'railway') AS jenis,
                   k.nama AS kecamatan, l.nama AS kelurahan, f.geom
            FROM fasilitas_osm f
            LEFT JOIN LATERAL (SELECT nama FROM batas_kecamatan k WHERE ST_Intersects(k.geom, f.geom) LIMIT 1) k ON true
            LEFT JOIN LATERAL (SELECT nama FROM batas_kelurahan l WHERE ST_Intersects(l.geom, f.geom) LIMIT 1) l ON true"""))
        c.execute(text("ALTER TABLE fasilitas_wilayah ADD PRIMARY KEY (id)"))
        c.execute(text("CREATE INDEX ON fasilitas_wilayah USING gist(geom)"))
        c.execute(text("CREATE INDEX ON fasilitas_wilayah (kategori)"))
        # catat tabel turunan ke dataset_metadata (agar lolos pemeriksaan QA #7-#9)
        gs = os.getenv("GS_URL", "http://localhost:8080/geoserver") + "/sby"
        akademik = "Tidak dinyatakan; digunakan terbatas untuk keperluan akademik"
        for nm, judul, prod, lis, atr in (
            ("tema_kec", "Tema per kecamatan (nilai dan kelas warna per kegiatan)", "Turunan dari batas_kecamatan dan aset_tanah", akademik, "Sumber: Pemerintah Kota Surabaya"),
            ("tema_kel", "Tema per kelurahan (nilai dan kelas warna per kegiatan)", "Turunan dari batas_kelurahan dan aset_tanah", akademik, "Sumber: Pemerintah Kota Surabaya"),
            ("fasilitas_wilayah", "Fasilitas publik dengan nama kecamatan dan kelurahan", "Turunan dari OpenStreetMap contributors", "ODbL 1.0", "© OpenStreetMap contributors")):
            c.execute(text("""INSERT INTO dataset_metadata (nama_tabel, judul, produsen, tahun_data, crs_epsg, lisensi, atribusi, layanan_wms, layanan_wfs)
                VALUES (:n, :j, :p, extract(year FROM now())::int, 32749, :l, :a, :w, :f)
                ON CONFLICT (nama_tabel) DO UPDATE SET judul=EXCLUDED.judul, produsen=EXCLUDED.produsen, tahun_data=EXCLUDED.tahun_data,
                  crs_epsg=EXCLUDED.crs_epsg, lisensi=EXCLUDED.lisensi, atribusi=EXCLUDED.atribusi, layanan_wms=EXCLUDED.layanan_wms, layanan_wfs=EXCLUDED.layanan_wfs"""),
                {"n": nm, "j": judul, "p": prod, "l": lis, "a": atr, "w": gs + "/wms", "f": gs + "/wfs"})
        # bila dataset_metadata sudah punya kolom dataset_id/tipe_geometri (lihat uji/selaraskan_metadata.sql), isi untuk baris baru
        kol = {r[0] for r in c.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name = 'dataset_metadata'"))}
        if {"dataset_id", "tipe_geometri"} <= kol:
            c.execute(text("""WITH baru AS (SELECT nama_tabel, row_number() OVER (ORDER BY nama_tabel) AS r FROM dataset_metadata WHERE dataset_id IS NULL),
                   awal AS (SELECT coalesce(max(substr(dataset_id, 3)::int), 0) AS m FROM dataset_metadata WHERE dataset_id ~ '^DS[0-9]+$')
                UPDATE dataset_metadata d SET dataset_id = 'DS' || lpad((baru.r + awal.m)::text, 2, '0') FROM baru, awal WHERE d.nama_tabel = baru.nama_tabel"""))
            c.execute(text("""UPDATE dataset_metadata m SET tipe_geometri = coalesce((SELECT g.type FROM geometry_columns g
                WHERE g.f_table_schema = 'public' AND g.f_table_name = m.nama_tabel LIMIT 1), 'TANPA GEOMETRI') WHERE tipe_geometri IS NULL"""))
        urut = list(kec_u.sort_values("id").nama)
    print(f"tabel tema_kec ({len(d_kec)} baris), tema_kel ({len(d_kel)} baris), fasilitas_wilayah, tema_batas siap; {len(kegs) - 1} kegiatan")
    print("batas kepadatan", [round(x) for x in Bkep])

    # 3. segarkan cache GeoServer lalu terbitkan layer
    print("reset cache GeoServer", requests.post(f"{U}/reset", auth=A).status_code)
    for ft in ("tema_kec", "tema_kel", "fasilitas_wilayah"):
        r = requests.post(f"{U}/workspaces/{WS}/datastores/{DS}/featuretypes", auth=A,
                          json={"featureType": {"name": ft, "nativeName": ft, "srs": "EPSG:32749"}})
        print("layer", ft, r.status_code, "" if r.ok else r.text[:150] + "\n>> Bila gagal: GeoServer > Data > Stores > postgis_aset > Save, lalu jalankan ulang skrip ini.")

    # 4. style
    lbl_kec, lbl_kel = label("nama", 150000, 10), label("nama", 45000, 9)
    STYLES = {}
    for tema in RAMP:
        STYLES[f"tema_kec_{tema}"] = sld_kelas(f"tema_kec_{tema}", tema, 1.6, lbl_kec)
        STYLES[f"tema_kel_{tema}"] = sld_kelas(f"tema_kel_{tema}", tema, 0.8, lbl_kel)
    STYLES["tema_kec_polos"] = sld_polos("tema_kec_polos", "nama", urut, 1.6, lbl_kec)
    STYLES["tema_kel_polos"] = sld_polos("tema_kel_polos", "kecamatan", urut, 0.8, lbl_kel)
    STYLES["fasilitas_titik"] = sld_fasilitas()
    for nama, xml in STYLES.items():
        r = requests.post(f"{U}/workspaces/{WS}/styles", json={"style": {"name": nama, "filename": nama + ".sld"}}, auth=A)
        if r.status_code not in (200, 201, 409, 500): print("buat", nama, r.status_code, r.text[:150])
        r = requests.put(f"{U}/workspaces/{WS}/styles/{nama}", data=xml.encode("utf-8"), headers={"Content-Type": "application/vnd.ogc.sld+xml"}, auth=A)
        print("isi", nama, r.status_code, "" if r.ok else r.text[:300])
    for ft, st in (("tema_kec", "tema_kec_kepadatan"), ("tema_kel", "tema_kel_kepadatan"), ("fasilitas_wilayah", "fasilitas_titik")):
        r = requests.put(f"{U}/layers/{WS}:{ft}", auth=A, json={"layer": {"defaultStyle": {"name": f"{WS}:{st}", "workspace": WS}}})
        print("style bawaan", ft, r.status_code)
    print("Selesai. Mulai ulang Streamlit lalu Ctrl+F5.")
