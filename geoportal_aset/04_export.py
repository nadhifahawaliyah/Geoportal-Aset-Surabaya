# Ekspor data web dari PostGIS. Pakai: python 04_export.py [folder_tujuan]
import sys, geopandas as gpd
from db import engine
OUT = sys.argv[1] if len(sys.argv) > 1 else "G:/iig/geoportal_web/docs/data"
Q = {
 "aset": "SELECT id,kegiatan,tahun,luas_sbd_m2,luas_sert_m2,to_char(terbit_sert,'YYYY-MM-DD') AS terbit_sert,kecamatan,kelurahan,ST_Transform(geom,4326) AS geom FROM v_aset",
 "kecamatan": "SELECT id,nama,kepadatan,jumlah_aset,round((ST_Area(geom)/1e6)::numeric,2)::float8 AS luas_km2,aset_per_km2::float8 AS aset_per_km2,ST_Transform(ST_SimplifyPreserveTopology(geom,15),4326) AS geom FROM v_ringkasan_kecamatan",
 "kelurahan": "SELECT id,nama,kecamatan,ST_Transform(ST_SimplifyPreserveTopology(geom,10),4326) AS geom FROM batas_kelurahan",
}
for n, q in Q.items():
    g = gpd.read_postgis(q, engine, geom_col="geom")
    g.to_file(f"{OUT}/{n}.geojson", driver="GeoJSON", COORDINATE_PRECISION=6)
    print(n, len(g))
