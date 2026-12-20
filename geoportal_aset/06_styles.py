# Pasang style (SLD) ke GeoServer supaya layer WMS tidak abu-abu default.
# Pakai (GeoServer harus jalan): set GS_PASSWORD=...  lalu  python 06_styles.py
import os, requests
from sqlalchemy import text
from db import engine

U = os.getenv("GS_URL", "http://localhost:8080/geoserver") + "/rest"
A = ("admin", os.environ["GS_PASSWORD"])
WS = "sby"
WARNA = ["#fff1e0", "#ffc98a", "#ff9a3d", "#e8590c", "#8f2d00"]  # sama dengan tema 'Kepadatan' di web

# kelas kepadatan = kuantil, rumus sama seperti fungsi batas() di index.html
with engine.connect() as c:
    v = sorted(float(r[0]) for r in c.execute(text("SELECT kepadatan FROM batas_kecamatan WHERE kepadatan IS NOT NULL")))
B = [v[round(i * (len(v) - 1) / 5)] for i in range(6)]
print("batas kelas kepadatan:", B)

def kelas(i):
    p = "<ogc:PropertyName>kepadatan</ogc:PropertyName>"
    if i == 0:
        f = f"<ogc:PropertyIsLessThanOrEqualTo>{p}<ogc:Literal>{B[1]}</ogc:Literal></ogc:PropertyIsLessThanOrEqualTo>"
    elif i == 4:
        f = f"<ogc:PropertyIsGreaterThan>{p}<ogc:Literal>{B[4]}</ogc:Literal></ogc:PropertyIsGreaterThan>"
    else:
        f = (f"<ogc:And><ogc:PropertyIsGreaterThan>{p}<ogc:Literal>{B[i]}</ogc:Literal></ogc:PropertyIsGreaterThan>"
             f"<ogc:PropertyIsLessThanOrEqualTo>{p}<ogc:Literal>{B[i+1]}</ogc:Literal></ogc:PropertyIsLessThanOrEqualTo></ogc:And>")
    judul = f"{B[0]:.0f} - {B[1]:.0f}" if i == 0 else (f"> {B[4]:.0f}" if i == 4 else f"> {B[i]:.0f} - {B[i+1]:.0f}")
    return (f"<Rule><Title>{judul} jiwa/km2</Title><ogc:Filter>{f}</ogc:Filter><PolygonSymbolizer>"
            f"<Fill><CssParameter name=\"fill\">{WARNA[i]}</CssParameter><CssParameter name=\"fill-opacity\">0.9</CssParameter></Fill>"
            f"<Stroke><CssParameter name=\"stroke\">#171329</CssParameter><CssParameter name=\"stroke-width\">1.2</CssParameter></Stroke>"
            f"</PolygonSymbolizer></Rule>")

LABEL = ("<Rule><MaxScaleDenominator>150000</MaxScaleDenominator><TextSymbolizer><Label><ogc:PropertyName>nama</ogc:PropertyName></Label>"
         "<Font><CssParameter name=\"font-family\">Arial</CssParameter><CssParameter name=\"font-size\">10</CssParameter>"
         "<CssParameter name=\"font-weight\">bold</CssParameter></Font>"
         "<Halo><Radius>2</Radius><Fill><CssParameter name=\"fill\">#ffffff</CssParameter></Fill></Halo>"
         "<Fill><CssParameter name=\"fill\">#171329</CssParameter></Fill></TextSymbolizer></Rule>")

def sld(nama, rules):
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<StyledLayerDescriptor version="1.0.0" xmlns="http://www.opengis.net/sld" xmlns:ogc="http://www.opengis.net/ogc" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<NamedLayer><Name>{nama}</Name><UserStyle><Title>{nama}</Title><FeatureTypeStyle>{rules}</FeatureTypeStyle></UserStyle></NamedLayer>'
            '</StyledLayerDescriptor>')

ELSE = ("<Rule><ElseFilter/><PolygonSymbolizer><Fill><CssParameter name=\"fill\">#bbbbbb</CssParameter></Fill>"
        "<Stroke><CssParameter name=\"stroke\">#171329</CssParameter><CssParameter name=\"stroke-width\">1.2</CssParameter></Stroke></PolygonSymbolizer></Rule>")
STYLES = {
    "kec_kepadatan": sld("kec_kepadatan", "".join(kelas(i) for i in range(5)) + ELSE + LABEL),
    "kel_garis": sld("kel_garis", "<Rule><PolygonSymbolizer><Stroke><CssParameter name=\"stroke\">#1b1340</CssParameter>"
                     "<CssParameter name=\"stroke-width\">0.8</CssParameter></Stroke></PolygonSymbolizer></Rule>"),
    "aset_garis": sld("aset_garis", "<Rule><LineSymbolizer><Stroke><CssParameter name=\"stroke\">#0050ff</CssParameter>"
                      "<CssParameter name=\"stroke-width\">2.5</CssParameter></Stroke></LineSymbolizer></Rule>"),
}
PASANG = {"batas_kecamatan": "kec_kepadatan", "v_ringkasan_kecamatan": "kec_kepadatan",
          "batas_kelurahan": "kel_garis", "v_aset": "aset_garis"}

def cek(r, ket):
    print(ket, r.status_code, "" if r.ok else r.text[:300])

for nama, xml in STYLES.items():
    r = requests.post(f"{U}/workspaces/{WS}/styles", json={"style": {"name": nama, "filename": nama + ".sld"}}, auth=A)
    if r.status_code not in (200, 201, 409, 500):  # 500 = sudah ada di beberapa versi GeoServer
        cek(r, "buat " + nama)
    r = requests.put(f"{U}/workspaces/{WS}/styles/{nama}", data=xml.encode("utf-8"),
                     headers={"Content-Type": "application/vnd.ogc.sld+xml"}, auth=A)
    cek(r, "isi " + nama)

for layer, st in PASANG.items():
    r = requests.put(f"{U}/layers/{WS}:{layer}", json={"layer": {"defaultStyle": {"name": f"{WS}:{st}", "workspace": WS}}}, auth=A)
    cek(r, f"{layer} -> {st}")
print("Selesai. Refresh peta (Ctrl+F5). Kalau tile masih abu-abu: GeoServer > Tile Caching > Empty cache.")
