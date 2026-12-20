# API GeoJSON dari PostGIS (tanpa library tambahan). Jalankan: python api.py  -> http://localhost:8001
import os, mimetypes
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from sqlalchemy import text
from db import engine
FC = "SELECT json_build_object('type','FeatureCollection','features',coalesce(json_agg(json_build_object('type','Feature','geometry',ST_AsGeoJSON(t.geom,6)::json,'properties',{p})),'[]'::json))::text FROM ({q}) t"
Q = {
 "aset": ("to_jsonb(t)-'geom'", "SELECT id,kegiatan,tahun,luas_sbd_m2,luas_sert_m2,to_char(terbit_sert,'YYYY-MM-DD') AS terbit_sert,kecamatan,kelurahan,ST_Transform(geom,4326) AS geom FROM v_aset"),
 "kecamatan": ("to_jsonb(t)-'geom'", "SELECT id,nama,kepadatan,jumlah_aset,round((ST_Area(geom)/1e6)::numeric,2)::float8 AS luas_km2,aset_per_km2::float8 AS aset_per_km2,ST_Transform(ST_SimplifyPreserveTopology(geom,15),4326) AS geom FROM v_ringkasan_kecamatan"),
 "kelurahan": ("to_jsonb(t)-'geom'", "SELECT id,nama,kecamatan,ST_Transform(ST_SimplifyPreserveTopology(geom,10),4326) AS geom FROM batas_kelurahan"),
 "fasilitas": ("t.props", "SELECT props,ST_Transform(geom,4326) AS geom FROM fasilitas_osm"),
}
_c = [os.getenv('DOCS'), 'G:/iig/geoportal_web/docs', '../geoportal_web/docs', 'docs', '../docs']
DOCS = next((d for d in _c if d and os.path.isfile(os.path.join(d, 'index.html'))), _c[1])
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        if not path.startswith("/api/"):  # sajikan web dari folder docs
            f = os.path.realpath(os.path.join(DOCS, path.lstrip("/") or "index.html"))
            if not f.startswith(os.path.realpath(DOCS)) or not os.path.isfile(f):
                self.send_error(404); return
            b = open(f, "rb").read()
            self.send_response(200); self.send_header("Content-Type", mimetypes.guess_type(f)[0] or "application/octet-stream")
            self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        n = path.removeprefix("/api/")
        if n not in Q:
            self.send_error(404); return
        with engine.connect() as c:
            body = c.execute(text(FC.format(p=Q[n][0], q=Q[n][1]))).scalar().encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json"); self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
print("Web disajikan dari:", os.path.realpath(DOCS), "| index.html ada:", os.path.isfile(os.path.join(DOCS, "index.html")))
print("Buka http://localhost:8001")
ThreadingHTTPServer(("localhost", 8001), H).serve_forever()
