# Memuat data fasilitas OSM ke PostGIS, membuat view v_fasilitas (untuk GeoServer), dan mencatat metadata.
# Pakai: python 05_fasilitas.py [path fasilitas.geojson]
import os, sys, json, datetime
from sqlalchemy import text
from db import engine
HOME = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HOME, "..", "geoportal_web", "docs", "data", "fasilitas.geojson")
fs = json.load(open(src, encoding="utf-8"))["features"]
rows = [{"osm": f["properties"].get("osm_id"), "kat": f["properties"].get("kategori"),
         "p": json.dumps(f["properties"], ensure_ascii=False),
         "x": f["geometry"]["coordinates"][0], "y": f["geometry"]["coordinates"][1]}
        for f in fs if f["geometry"]["type"] == "Point"]
with engine.begin() as c:
    c.execute(text("DROP VIEW IF EXISTS v_tema_kecamatan"))  # dibuat ulang oleh 07_tema_wms.py
    c.execute(text("DROP VIEW IF EXISTS v_fasilitas"))
    c.execute(text("DROP TABLE IF EXISTS fasilitas_osm"))
    c.execute(text("CREATE TABLE fasilitas_osm(id serial PRIMARY KEY, osm_id text, kategori text, props jsonb, geom geometry(Point,32749))"))
    c.execute(text("INSERT INTO fasilitas_osm(osm_id,kategori,props,geom) VALUES (:osm,:kat,CAST(:p AS jsonb),ST_Transform(ST_SetSRID(ST_MakePoint(:x,:y),4326),32749))"), rows)
    c.execute(text("CREATE INDEX ON fasilitas_osm USING gist(geom)"))
    # view tanpa kolom jsonb, supaya aman diterbitkan sebagai WMS/WFS
    c.execute(text("""CREATE VIEW v_fasilitas AS SELECT id, osm_id, kategori, props->>'name' AS nama,
        coalesce(props->>'amenity', props->>'leisure', props->>'shop', props->>'highway', props->>'railway') AS jenis, geom
        FROM fasilitas_osm"""))
    c.execute(text("""INSERT INTO dataset_metadata VALUES ('fasilitas_osm','Fasilitas publik Kota Surabaya (OpenStreetMap)',
        'OpenStreetMap contributors', :th, 32749, 'ODbL 1.0', '© OpenStreetMap contributors',
        'http://localhost:8080/geoserver/sby/wms', 'http://localhost:8080/geoserver/sby/wfs')
        ON CONFLICT (nama_tabel) DO UPDATE SET judul=EXCLUDED.judul, produsen=EXCLUDED.produsen, tahun_data=EXCLUDED.tahun_data,
        crs_epsg=EXCLUDED.crs_epsg, lisensi=EXCLUDED.lisensi, atribusi=EXCLUDED.atribusi,
        layanan_wms=EXCLUDED.layanan_wms, layanan_wfs=EXCLUDED.layanan_wfs"""), {"th": datetime.date.today().year})
print("fasilitas_osm:", len(rows), "| view v_fasilitas dibuat | metadata tercatat")
