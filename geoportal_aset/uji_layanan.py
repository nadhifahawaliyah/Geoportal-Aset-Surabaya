# Uji layanan OGC GeoServer (klien Python). Jalankan: python uji_layanan.py
import os, json, requests
B = "http://localhost:8080/geoserver/sby/ows"
os.makedirs("hasil_uji", exist_ok=True)
log = []
def uji(nama, fn):
    try:
        bukti = fn(); s = "BERHASIL"
    except Exception as e:
        bukti = repr(e); s = "GAGAL"
    log.append(f"{s} | {nama} | {bukti}"); print(log[-1])
def get(**p):
    r = requests.get(B, params=p, timeout=60); r.raise_for_status(); return r
def cek(r, kata):
    assert kata in r.text[:3000], "Respons tidak sesuai"; return f"HTTP {r.status_code}, {len(r.content)} byte"
def getmap():
    r = get(service="WMS", version="1.3.0", request="GetMap", layers="sby:batas_kecamatan,sby:v_aset",
            styles="", crs="EPSG:4326", bbox="-7.36,112.59,-7.18,112.86", width=800, height=600, format="image/png")
    assert r.headers["Content-Type"].startswith("image/png"), r.text[:200]
    open("hasil_uji/getmap.png", "wb").write(r.content); return f"PNG {len(r.content)} byte, disimpan hasil_uji/getmap.png"
def gfi():
    r = get(service="WMS", version="1.1.1", request="GetFeatureInfo", layers="sby:batas_kecamatan", query_layers="sby:batas_kecamatan",
            styles="", srs="EPSG:4326", bbox="112.59,-7.36,112.86,-7.18", width=800, height=600, x=400, y=300,
            info_format="application/json")
    f = r.json()["features"]; return f"{len(f)} fitur, atribut: {f[0]['properties'] if f else '-'}"
def wfs(**p):
    r = get(service="WFS", version="2.0.0", request="GetFeature", outputFormat="application/json", **p); return r.json()["features"]
uji("WMS GetCapabilities", lambda: cek(get(service="WMS", version="1.3.0", request="GetCapabilities"), "WMS_Capabilities"))
uji("WMS GetMap", getmap)
uji("WMS GetFeatureInfo", gfi)
uji("WFS GetCapabilities", lambda: cek(get(service="WFS", version="2.0.0", request="GetCapabilities"), "WFS_Capabilities"))
uji("WFS DescribeFeatureType", lambda: cek(get(service="WFS", version="2.0.0", request="DescribeFeatureType", typeNames="sby:v_aset"), "kegiatan"))
uji("WFS GetFeature", lambda: f"{len(wfs(typeNames='sby:v_aset', count=500))} fitur diterima")
def filt():
    f = wfs(typeNames="sby:v_aset", CQL_FILTER="kecamatan='Gubeng'")
    assert f and all(x["properties"]["kecamatan"] == "Gubeng" for x in f); return f"{len(f)} fitur, semua Gubeng"
uji("WFS filter CQL", filt)
open("hasil_uji/hasil_uji.txt", "w", encoding="utf-8").write("\n".join(log))
