# Geoportal Aset Tanah Surabaya (Streamlit). Jalankan dari folder ini: python -m streamlit run app.py
import html, io, os, pathlib, re, tempfile, urllib.parse, zipfile
import folium, geopandas as gpd, pandas as pd, requests, streamlit as st
from branca.element import MacroElement
from jinja2 import Template
from folium.plugins import MarkerCluster
from sqlalchemy import text
from streamlit_folium import st_folium
from db import engine

st.set_page_config(page_title="Geoportal Aset Tanah Surabaya", page_icon="⌖", layout="wide")

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&display=swap');
html, body, .stApp, [class*="st-"] {font-family:'Space Grotesk',sans-serif}
.stApp {background:#fff5fb}
header[data-testid="stHeader"] {background:#d4ff3f;border-bottom:3px solid #171329}
footer {visibility:hidden}
.block-container {padding-top:1.4rem;max-width:1450px}
[data-testid="stSidebar"] {background:#e8dcff;border-right:3px solid #171329}
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {color:#171329}
h1, h2, h3, h4 {color:#171329;letter-spacing:-.02em}
.gp-hero {background:linear-gradient(120deg,#6c2bff,#ff2e93 55%,#ff8a1f);border:3px solid #171329;border-radius:22px;box-shadow:8px 8px 0 #171329;padding:24px 30px;margin-bottom:20px}
.gp-eyebrow {color:#fff;font-weight:700;font-size:13px;letter-spacing:.08em;text-transform:uppercase}
.gp-title {color:#fff;font-weight:700;font-size:clamp(30px,4.2vw,54px);line-height:1.05;margin:6px 0 8px}
.gp-title mark {background:#d4ff3f;color:#171329;padding:0 10px;display:inline-block;transform:rotate(-2deg)}
.gp-sub {color:#fff;font-size:15px;margin:0}
.gp-kpi {border:2.5px solid #171329;border-radius:18px;box-shadow:5px 5px 0 #171329;padding:14px 16px;margin-bottom:14px;color:#171329}
.gp-kpi span {display:block;font-size:12px;font-weight:700}
.gp-kpi b {display:block;font-size:30px;line-height:1.2}
.gp-kpi small {font-size:11px}
.stTabs [data-baseweb="tab-list"] {gap:8px;flex-wrap:wrap}
.stTabs [data-baseweb="tab"] {background:#fff;border:2.5px solid #171329;border-radius:12px;padding:6px 14px;font-weight:700;color:#171329;height:auto}
.stTabs [aria-selected="true"] {background:#171329;color:#d4ff3f}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display:none}
.stButton > button, .stDownloadButton > button {border:2px solid #171329;border-radius:12px;box-shadow:3px 3px 0 #171329;font-weight:700;background:#fff;color:#171329}
.stButton > button:hover, .stDownloadButton > button:hover {background:#ff2e93;color:#fff;border-color:#171329}
iframe[title="streamlit_folium.st_folium"] {border:2.5px solid #171329;border-radius:18px;box-shadow:5px 5px 0 #171329}
[data-testid="stDataFrame"] {border:2.5px solid #171329;border-radius:14px;overflow:hidden}
[data-testid="stMetric"] {background:#fff;border:2.5px solid #171329;border-radius:16px;box-shadow:4px 4px 0 #171329;padding:10px 14px}

[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"] {border:3px solid #171329;border-radius:22px;box-shadow:5px 5px 0 #171329;padding:6px 8px}
[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"]:has(.kartu-lime) {background:#e4ff6a}
[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"]:has(.kartu-ungu) {background:#efe6ff}
[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"]:has(.kartu-pink) {background:#ffe3f1}
.gp-tag {display:inline-block;background:#171329;color:#fff;font-weight:700;font-size:12px;padding:4px 10px;border-radius:10px;margin:2px 0 8px;transform:rotate(-1.5deg)}
.gp-tag small {color:#d4ff3f;margin-left:6px}
.gp-side-eyebrow {font-size:11px;font-weight:700;letter-spacing:.12em;color:#6c2bff;text-transform:uppercase;margin:0}
.gp-side-title {font-size:26px;font-weight:700;color:#171329;margin:0 0 6px;line-height:1.1}
[data-baseweb="select"] > div {background:#fff!important;border:2.5px solid #171329!important;border-radius:12px!important}
[data-baseweb="select"] * {color:#171329!important}
[data-testid="stCheckbox"] label p {font-weight:700;font-size:14px;color:#171329}
.stApp label, .stApp label p {color:#171329}
.stTabs [data-baseweb="tab-list"] {border-bottom:0}
</style>""", unsafe_allow_html=True)

st.markdown("""<div class="gp-hero"><div class="gp-eyebrow">⌖ Surabaya Spatial · Geospatial data portal</div>
<div class="gp-title">Aset tanah Surabaya, <mark>tapi versi peta.</mark></div>
<p class="gp-sub">Telusuri aset tanah, kepadatan kecamatan, dan fasilitas publik.</p></div>""", unsafe_allow_html=True)

# ---------- data ----------
@st.cache_data(ttl=600)
def gdf(sql, p=None):
    return gpd.read_postgis(text(sql), engine, geom_col="geom", params=p)
@st.cache_data(ttl=600)
def tabel(sql):
    return pd.read_sql(text(sql), engine)

# ---------- gaya peta (sama dengan peta web 8001) ----------
PLAIN = "Wilayah (warna per kecamatan)"
TEMA = {
    "Kepadatan penduduk": ("kepadatan", ["#fff1e0", "#ffc98a", "#ff9a3d", "#e8590c", "#8f2d00"], "Kepadatan penduduk 2024 (jiwa/km²)"),
    "Jumlah aset tanah": ("aset_filter", ["#f4eaff", "#d9b8ff", "#b57bff", "#8a3dff", "#4a14a8"], "Jumlah aset tanah"),
    "Jumlah fasilitas publik": ("n_fas", ["#e0fbf6", "#9eeedd", "#3fd5b8", "#0f9e86", "#06584d"], "Jumlah fasilitas publik"),
}
TEMA_KEY = {"Kepadatan penduduk": "kepadatan", "Jumlah aset tanah": "aset", "Jumlah fasilitas publik": "fasilitas", PLAIN: "polos"}
GS_WMS = os.getenv("GS_URL", "http://localhost:8080/geoserver") + "/sby/wms"
aneka = lambda i: f"hsl({(i * 137) % 360},85%,58%)"
WARNA_FAS = {"Pendidikan": "#3276d2", "Kesehatan": "#e45d72", "Tempat ibadah": "#8b6bd6", "Taman & olahraga": "#2eaa78",
             "Transportasi": "#e6a33e", "Layanan publik": "#667985", "Ekonomi": "#cf6ba6"}
IKON_FAS = {"Pendidikan": "🎓", "Kesehatan": "🏥", "Tempat ibadah": "🕌", "Taman & olahraga": "🌳",
            "Transportasi": "🚌", "Layanan publik": "🏛️", "Ekonomi": "🛒"}
MAP_CSS = """<style>
.leaflet-popup-content-wrapper{padding:0;border:2.5px solid #171329;border-radius:18px;box-shadow:5px 5px 0 #171329;overflow:hidden}
.leaflet-popup-content{margin:0!important;width:260px!important;font:12px 'Space Grotesk',Arial,sans-serif}
.leaflet-popup-tip{background:#171329}
.leaflet-tooltip{font:700 11px 'Space Grotesk',Arial,sans-serif;border:2px solid #171329;border-radius:8px;color:#171329}
.gp-img{height:68px;display:grid;place-items:center;font-size:32px}
.gp-body{padding:10px 14px 14px}
.gp-body h4{margin:6px 0 8px;font-size:16px;line-height:1.15;font-weight:700}
.gp-pill{display:inline-flex;background:#e8f5f2;color:#087e75;border-radius:30px;padding:3px 9px;font-size:10px;font-weight:800}
.gp-row{display:flex;justify-content:space-between;gap:10px;padding:5px 0;border-bottom:1.5px dashed #17132933}
.gp-row b{text-align:right}
.gp-act{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.gp-act a{border:2px solid #171329;border-radius:9px;padding:3px 8px;font-weight:700;font-size:11px;color:#171329;text-decoration:none;background:#fff}
.gp-act a:hover{background:#ff2e93;color:#fff}
.gp-legend{position:absolute;bottom:22px;left:12px;z-index:9999;background:#fff;border:2.5px solid #171329;border-radius:12px;box-shadow:4px 4px 0 #171329;padding:8px 12px;font:12px 'Space Grotesk',Arial,sans-serif;color:#171329}
.gp-legend i{display:inline-block;width:24px;height:14px;border:1.5px solid #171329;margin-right:7px;vertical-align:-3px}
</style>"""

def esc(v): return html.escape(str(v))
def ada(v):
    if v is None: return False
    try:
        if pd.isna(v): return False
    except (TypeError, ValueError): pass
    return str(v).strip() not in ("", "None", "NaT", "nan")
def angka(v, nd=0):
    if not ada(v): return None
    try: return f"{float(v):,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError): return str(v)
def tahun(v):
    try: return str(int(float(v))) if ada(v) else None
    except (TypeError, ValueError): return str(v)

def kartu(warna, judul, nilai, ket=""):
    return f'<div class="gp-kpi" style="background:{warna}"><span>{esc(judul)}</span><b>{esc(nilai)}</b><small>{esc(ket)}</small></div>'

def popup_html(warna, ikon, judul, pill, baris, tombol=""):
    rows = "".join(f'<div class="gp-row"><span>{esc(a)}</span><b>{esc(b)}</b></div>' for a, b in baris if ada(b))
    return (f'<div><div class="gp-img" style="background:linear-gradient(135deg,{warna},#171329)">{ikon}</div>'
            f'<div class="gp-body"><span class="gp-pill">{esc(pill)}</span><h4>{esc(judul)}</h4>{rows}<div class="gp-act">{tombol}</div></div></div>')

def tautan(lat, lon, nama):
    q = urllib.parse.quote(f"{nama} Surabaya")
    return (f'<a target="_blank" href="https://www.google.com/maps/dir/?api=1&amp;destination={lat},{lon}">Rute ↗</a>'
            f'<a target="_blank" href="https://www.google.com/maps/@?api=1&amp;map_action=pano&amp;viewpoint={lat},{lon}">Street View ↗</a>'
            f'<a target="_blank" href="https://www.google.com/search?tbm=isch&amp;q={q}">Foto ↗</a>')

def batas(seri):
    v = sorted(float(x) for x in pd.to_numeric(seri, errors="coerce").dropna())
    return [v[round(i * (len(v) - 1) / 5)] for i in range(6)] if v else [0] * 6
def kelas(v, b):
    if v is None or pd.isna(v): return None
    i = 0
    while i < 4 and v > b[i + 1]: i += 1
    return i

def peta_dasar(pusat=(-7.275, 112.74), zoom=11):
    m = folium.Map(pusat, zoom_start=zoom, tiles=None, control_scale=True)
    folium.TileLayer("OpenStreetMap", name="Peta jalan", overlay=False).add_to(m)
    folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                     attr="Tiles © Esri", name="Satelit", overlay=False, show=False).add_to(m)
    m.get_root().header.add_child(folium.Element(MAP_CSS))
    return m

def _q(v): return str(v).replace("'", "''")
def _kond(*kk): return " AND ".join(kk)

def susun_wms(tema, l_kec, l_kel, l_aset, kat, fk, fl, fg):
    """Daftar layer WMS (urut dari bawah ke atas) + style + filter CQL per layer. fk/fl/fg = None bila tidak difilter."""
    tk = TEMA_KEY[tema]; keg_t = "Semua" if fg is None else fg
    L, S, C = [], [], []
    if l_kec:
        L.append("sby:tema_kec"); S.append(f"tema_kec_{tk}")
        C.append(_kond(f"kegiatan='{_q(keg_t)}'", *([f"nama='{_q(fk)}'"] if fk else [])))
    if l_kel:
        L.append("sby:tema_kel"); S.append(f"tema_kel_{tk}")
        C.append(_kond(f"kegiatan='{_q(keg_t)}'", *([f"kecamatan='{_q(fk)}'"] if fk else []), *([f"nama='{_q(fl)}'"] if fl else [])))
    if l_aset:
        c = []
        if fg is not None: c.append("(kegiatan='' OR kegiatan IS NULL)" if fg == "" else f"kegiatan='{_q(fg)}'")
        if fk: c.append(f"kecamatan='{_q(fk)}'")
        if fl: c.append(f"kelurahan='{_q(fl)}'")
        L.append("sby:v_aset"); S.append("aset_garis"); C.append(_kond(*c) or "INCLUDE")
    if kat:
        c = ["kategori IN (" + ",".join(f"'{_q(k)}'" for k in kat) + ")"]
        if fk: c.append(f"kecamatan='{_q(fk)}'")
        if fl: c.append(f"kelurahan='{_q(fl)}'")
        L.append("sby:fasilitas_wilayah"); S.append("fasilitas_titik"); C.append(_kond(*c))
    return ",".join(L), ",".join(S), ";".join(C)

def lapis_wms(m, layers, styles, cql):
    folium.WmsTileLayer(GS_WMS + "?CQL_FILTER=" + urllib.parse.quote(cql, safe=""), layers=layers, styles=styles, fmt="image/png",
                        transparent=True, version="1.1.1", opacity=.9, attr="GeoServer WMS", name="Peta (GeoServer WMS)", control=False,
                        z_index=10).add_to(m)

@st.cache_data(ttl=20)
def cek_wms(layers, styles, cql):
    """Satu GetMap kecil dari server; bila GeoServer menolak, pesan aslinya ditampilkan di aplikasi."""
    try:
        r = requests.get(GS_WMS, timeout=40, params={
            "service": "WMS", "version": "1.1.1", "request": "GetMap", "layers": layers, "styles": styles, "srs": "EPSG:4326",
            "bbox": "112.6,-7.4,112.9,-7.1", "width": 256, "height": 256, "format": "image/png", "transparent": "true", "CQL_FILTER": cql})
    except requests.exceptions.ReadTimeout:
        return "GeoServer menyala tetapi terlalu lama merespons (>40 detik). Permintaan pertama biasanya lambat; muat ulang halaman sekali lagi."
    except Exception as e:
        return f"GeoServer tidak bisa dihubungi ({type(e).__name__}). Pastikan GeoServer menyala."
    if r.headers.get("content-type", "").startswith("image"): return None
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text)).strip()[:500]

@st.cache_data(ttl=600)
def batas_db(level, tema, keg):
    d = pd.read_sql(text("SELECT b0,b1,b2,b3,b4,b5 FROM tema_batas WHERE level=:l AND tema=:t AND kegiatan=:k"), engine,
                    params={"l": level, "t": tema, "k": keg})
    return None if d.empty else [float(x) for x in d.iloc[0]]

def legenda_wms(m, tema, level, fg, fk):
    """Legenda dari tabel tema_batas, yaitu batas kelas yang sama dengan yang dipakai style di GeoServer."""
    spec = TEMA.get(tema)
    if not spec:
        isi = '<b>Wilayah ' + ("kelurahan" if level == "kel" else "kecamatan") + '</b><div><i style="background:linear-gradient(90deg,#f33,#3d3,#33f)"></i>Satu warna untuk tiap kecamatan</div>'
    else:
        tk = TEMA_KEY[tema]
        B = batas_db(level, tk, ("Semua" if fg is None else fg) if tk == "aset" else "Semua")
        if not B: return
        baris = ""
        for i, c in enumerate(spec[1]):
            lo, hi = B[i], B[i + 1]
            if (1 <= i <= 3 and lo == hi) or (i == 4 and B[4] == B[5]): continue   # kelas kosong tidak ditampilkan
            teks = (angka(lo) if lo == hi else f"{angka(lo)} – {angka(hi)}") if i == 0 else f"&gt; {angka(lo)} – {angka(hi)}"
            baris += f'<div><i style="background:{c}"></i>{teks}</div>'
        sub = "per kelurahan" if level == "kel" else "per kecamatan"
        if tk == "kepadatan" and level == "kel": sub = "per kelurahan (nilai kecamatan induk)"
        if tk == "aset" and fg is not None: sub += " · " + (fg or "tanpa keterangan")
        isi = f'<b>{esc(spec[2])}</b><div style="font-size:10px;margin:0 0 3px">{esc(sub)}</div>{baris}'
    m.get_root().html.add_child(folium.Element(f'<div class="gp-legend">{isi}</div>'))

class InfoWMS(MacroElement):
    """Hover (nama) dan klik (popup lengkap) untuk layer WMS lewat GetFeatureInfo."""
    _template = Template(r"""{% macro script(this, kwargs) %}
(function(){
 var map={{ this._parent.get_name() }}, URL={{ this.url|tojson }}, CQL={{ this.cql|tojson }}, LY={{ this.layers|tojson }};
 var LBL={kecamatan:"Kecamatan",kelurahan:"Kelurahan",kepadatan:"Kepadatan (jiwa/km²)",luas_km2:"Luas (km²)",jumlah_aset:"Aset tanah",aset_per_km2:"Aset per km²",
  jumlah_fasilitas:"Fasilitas publik",kegiatan:"Kegiatan",tahun:"Tahun",luas_sbd_m2:"Luas SBD (m²)",luas_sert_m2:"Luas sertifikat (m²)",
  terbit_sert:"Terbit sertifikat",keliling_garis_m:"Panjang garis (m)",kategori:"Kategori",jenis:"Jenis"};
 var TIPE={tema_kec:{n:"Kecamatan",w:"#ff9a3d",i:"🏙️"},tema_kel:{n:"Kelurahan",w:"#7c5cff",i:"🏘️"},v_aset:{n:"Aset tanah",w:"#0050ff",i:"📐"},fasilitas_wilayah:{n:"Fasilitas publik",w:"#2eaa78",i:"📍"}};
 var URUT={fasilitas_wilayah:0,v_aset:1,tema_kel:2,tema_kec:3};
 function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
 function tipe(f){return String(f.id||"").split(".")[0]}
 function fmt(k,v){return (typeof v==="number"&&k!=="tahun")?v.toLocaleString("id-ID",{maximumFractionDigits:2}):String(v)}
 function q(ll,n){
  var b=map.getBounds(),c=map.options.crs,sw=c.project(b.getSouthWest()),ne=c.project(b.getNorthEast()),sz=map.getSize(),pt=map.latLngToContainerPoint(ll);
  var p=new URLSearchParams({service:"WMS",version:"1.1.1",request:"GetFeatureInfo",layers:LY,query_layers:LY,styles:"",srs:"EPSG:3857",
   bbox:[sw.x,sw.y,ne.x,ne.y].join(","),width:sz.x,height:sz.y,x:Math.round(pt.x),y:Math.round(pt.y),info_format:"application/json",feature_count:n,CQL_FILTER:CQL});
  return fetch(URL+"?"+p).then(function(r){if(!r.ok)throw new Error(r.status);return r.json()});
 }
 function urut(j){return (j.features||[]).slice().sort(function(a,b){return (URUT[tipe(a)]||9)-(URUT[tipe(b)]||9)})}
 function judul(f){var p=f.properties||{},t=tipe(f);
  if(t==="v_aset")return "Aset #"+p.id+(p.kegiatan?" · "+p.kegiatan:"");
  if(t==="fasilitas_wilayah")return p.nama||p.kategori||"Fasilitas";
  if(t==="tema_kel")return "Kel. "+(p.nama||"");
  return "Kec. "+(p.nama||"")}
 function kartu(f){
  var p=f.properties||{},t=tipe(f),m=TIPE[t]||{n:t,w:"#667985",i:"📍"},skip={fid:1,id:1,nama:1,geom:1};
  var rows=Object.keys(p).filter(function(k){return !skip[k]&&k.indexOf("kelas_")!==0&&p[k]!==null&&p[k]!==""&&!(k==="kegiatan"&&p[k]==="Semua")}).map(function(k){
   var lb=LBL[k]||k; if(k==="kepadatan"&&t==="tema_kel")lb="Kepadatan (kec. induk)";
   return '<div class="gp-row"><span>'+esc(lb)+'</span><b>'+esc(fmt(k,p[k]))+'</b></div>'}).join("");
  var nm=(t==="v_aset")?("Aset #"+p.id):(t==="fasilitas_wilayah"?(p.nama||p.kategori||m.n):(p.nama||m.n));
  return '<div class="gp-img" style="background:linear-gradient(135deg,'+m.w+',#171329)">'+m.i+'</div>'+
   '<div class="gp-body"><span class="gp-pill">'+m.n+'</span><h4>'+esc(nm)+'</h4>'+rows+'</div>';
 }
 map.on("click",function(e){
  q(e.latlng,6).then(function(j){
   var f=urut(j).slice(0,2); if(!f.length) return;
   L.popup({maxWidth:300}).setLatLng(e.latlng).setContent(f.map(kartu).join("")).openOn(map);
  }).catch(function(){
   L.popup().setLatLng(e.latlng).setContent('<div style="padding:10px;font:12px Arial">Tidak bisa membaca GetFeatureInfo dari GeoServer. Aktifkan filter CORS di web.xml GeoServer, lalu restart.</div>').openOn(map);
  });
 });
 var tip=L.tooltip({direction:"top",offset:[0,-6]}),seq=0,tm=null;
 map.on("mousemove",function(e){clearTimeout(tm);var my=++seq;
  tm=setTimeout(function(){q(e.latlng,4).then(function(j){if(my!==seq)return;var f=urut(j).map(judul);
   if(f.length)map.openTooltip(tip.setContent(esc(f[0])).setLatLng(e.latlng));else map.closeTooltip(tip)}).catch(function(){})},180)});
 map.on("mouseout",function(){seq++;map.closeTooltip(tip)});
})();
{% endmacro %}""")
    def __init__(self, url, layers, cql):
        super().__init__(); self._name = "InfoWMS"; self.url = url; self.layers = layers; self.cql = cql

def lapis_kecamatan(m, kec, tema):
    spec = TEMA.get(tema)
    kol, warna = (spec[0], spec[1]) if spec else (None, None)
    b = batas(kec[kol]) if spec else None
    fg = folium.FeatureGroup("Kecamatan (warna tematik)", show=True, control=False)
    for n, r in enumerate(kec.itertuples()):
        if spec:
            i = kelas(getattr(r, kol), b)
            isi = warna[i] if i is not None else "#bbbbbb"
        else:
            isi = aneka(n)
        p = r.geom.representative_point()
        h = popup_html("#ff9a3d", "🏙️", r.nama, "Kecamatan",
                       [("Kepadatan", f"{angka(r.kepadatan)} jiwa/km²" if ada(r.kepadatan) else None),
                        ("Luas", f"{angka(r.luas_km2, 2)} km²" if ada(r.luas_km2) else None),
                        ("Aset tanah", angka(r.jumlah_aset)), ("Aset per km²", angka(r.aset_per_km2, 2)),
                        ("Fasilitas publik", angka(r.n_fas))],
                       tautan(p.y, p.x, f"{r.nama} kecamatan"))
        folium.GeoJson(r.geom.__geo_interface__, style_function=lambda _, c=isi: {"color": "#171329", "weight": 1.5, "fillColor": c, "fillOpacity": .82},
                       highlight_function=lambda _: {"weight": 3, "fillOpacity": .95},
                       tooltip=folium.Tooltip(esc(r.nama), sticky=True), popup=folium.Popup(h, max_width=280)).add_to(fg)
    fg.add_to(m)

def legenda(m, kec, tema, catatan="", wms=False):
    spec = TEMA.get(tema)
    if wms and spec and spec[0] == "aset_filter":  # WMS menghitung semua aset, tidak ikut filter
        spec = ("jumlah_aset", spec[1], "Jumlah aset tanah (semua aset)")
    if not spec:
        isi = '<b>Wilayah kecamatan</b><div><i style="background:linear-gradient(90deg,#f33,#3d3,#33f)"></i>Satu warna untuk tiap kecamatan</div>'
    else:
        kol, warna, judul = spec; b = batas(kec[kol])
        baris = "".join(f'<div><i style="background:{c}"></i>{(angka(b[0]) + " – " + angka(b[1])) if k == 0 else "&gt; " + angka(b[k]) + " – " + angka(b[k + 1])}</div>'
                        for k, c in enumerate(warna))
        isi = f"<b>{esc(judul)}</b>{baris}"
    if catatan: isi += f'<div style="margin-top:6px;font-size:10px;max-width:230px">{esc(catatan)}</div>'
    m.get_root().html.add_child(folium.Element(f'<div class="gp-legend">{isi}</div>'))

def lapis_kelurahan(m, kel, kec, tema, jml):
    # Warna kelurahan mengikuti nilai kecamatan induknya (data kepadatan hanya ada per kecamatan), sama seperti peta web.
    spec = TEMA.get(tema)
    kd = kec.set_index("nama")
    urut = {n: i for i, n in enumerate(kec.nama)}
    bt = batas(kec[spec[0]]) if spec else None
    fg = folium.FeatureGroup("Batas kelurahan", show=True, control=False)
    for r in kel.itertuples():
        if r.kecamatan in kd.index and spec:
            i = kelas(kd.at[r.kecamatan, spec[0]], bt)
            isi = spec[1][i] if i is not None else "#bbbbbb"
        elif spec:
            isi = "#bbbbbb"
        else:
            isi = aneka(urut.get(r.kecamatan, 0))
        n = int(jml.get((r.nama, r.kecamatan), 0))
        luas = float(r.luas_km2) if ada(r.luas_km2) else None
        pad = kd.at[r.kecamatan, "kepadatan"] if r.kecamatan in kd.index else None
        p = r.geom.representative_point()
        h = popup_html("#7c5cff", "🏘️", r.nama, "Kelurahan",
                       [("Kecamatan", r.kecamatan),
                        ("Kepadatan (kec. induk)", f"{angka(pad)} jiwa/km²" if ada(pad) else None),
                        ("Luas", f"{angka(luas, 2)} km²" if luas else None),
                        ("Aset tanah", angka(n)),
                        ("Aset per km²", angka(n / luas, 2) if luas else None),
                        ("Fasilitas publik", angka(r.n_fas))],
                       tautan(p.y, p.x, f"Kelurahan {r.nama}"))
        folium.GeoJson(r.geom.__geo_interface__, style_function=lambda _, c=isi: {"color": "#1b1340", "weight": 1.2, "fillColor": c, "fillOpacity": .75},
                       highlight_function=lambda _: {"weight": 3, "fillOpacity": .95},
                       tooltip=folium.Tooltip(f"{esc(r.nama)} · Kec. {esc(r.kecamatan)}", sticky=True),
                       popup=folium.Popup(h, max_width=280)).add_to(fg)
    fg.add_to(m)

def lapis_aset(m, g, nama="Bidang / aset tanah"):
    fg = folium.FeatureGroup(nama, show=True, control=False)
    for r in g.itertuples():
        p = r.geom.representative_point()
        h = popup_html("#0050ff", "📐", f"Aset #{r.id}", "Aset tanah",
                       [("Kegiatan", r.kegiatan), ("Tahun", tahun(r.tahun)), ("Kelurahan", r.kelurahan), ("Kecamatan", r.kecamatan),
                        ("Luas SBD", f"{angka(r.luas_sbd_m2)} m²" if ada(r.luas_sbd_m2) else None),
                        ("Luas sertifikat", f"{angka(r.luas_sert_m2)} m²" if ada(r.luas_sert_m2) else None), ("Terbit", r.terbit_sert)],
                       tautan(p.y, p.x, f"aset tanah {r.kecamatan}"))
        folium.GeoJson(r.geom.__geo_interface__, style_function=lambda _: {"color": "#0050ff", "weight": 3.5, "opacity": 1, "fillOpacity": .3},
                       highlight_function=lambda _: {"weight": 6, "color": "#ff2e93"},
                       tooltip=folium.Tooltip(f"Aset #{r.id} · {esc(r.kegiatan)}", sticky=True),
                       popup=folium.Popup(h, max_width=280)).add_to(fg)
    fg.add_to(m)

def lapis_fasilitas(m, fas):
    fg = folium.FeatureGroup("Fasilitas publik (OSM)", show=True, control=False)
    mc = MarkerCluster(showCoverageOnHover=False).add_to(fg)
    for r in fas.itertuples():
        nm = r.nama if ada(r.nama) else "Fasilitas tanpa nama"
        h = popup_html(WARNA_FAS.get(r.kategori, "#667985"), IKON_FAS.get(r.kategori, "📍"), nm, r.kategori,
                       [("Jenis", r.jenis)], tautan(r.geom.y, r.geom.x, nm))
        folium.CircleMarker([r.geom.y, r.geom.x], radius=7, color="#fff", weight=2, fill=True, fill_color=WARNA_FAS.get(r.kategori, "#667985"),
                            fill_opacity=1, tooltip=folium.Tooltip(esc(nm), sticky=True), popup=folium.Popup(h, max_width=280)).add_to(mc)
    fg.add_to(m)

def unduh(g, nama):
    if g.empty: return st.info("Tidak ada data.")
    g = g.copy(); g["terbit_sert"] = g.terbit_sert.astype(str)
    a, b, c = st.columns(3)
    a.download_button("CSV (atribut)", g.drop(columns="geom").to_csv(index=False).encode("utf-8-sig"), nama + ".csv", key=nama + "c")
    b.download_button("GeoJSON (WGS84)", g.to_crs(4326).to_json(), nama + ".geojson", key=nama + "g")
    with tempfile.TemporaryDirectory() as d:
        g.to_file(f"{d}/{nama}.shp", encoding="utf-8")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for f in pathlib.Path(d).iterdir(): z.write(f, f.name)
    c.download_button("Shapefile (UTM 49S)", buf.getvalue(), nama + ".zip", key=nama + "s")

# ---------- data dari PostGIS ----------
semua = gdf("SELECT * FROM v_aset")
semua["kegiatan"] = semua.kegiatan.fillna("")
kec = gdf("""SELECT id, nama, kepadatan::float8 AS kepadatan, jumlah_aset::float8 AS jumlah_aset, aset_per_km2::float8 AS aset_per_km2,
             round((ST_Area(geom)/1e6)::numeric, 2)::float8 AS luas_km2, ST_SimplifyPreserveTopology(geom, 15) AS geom
             FROM v_ringkasan_kecamatan ORDER BY id""").to_crs(4326)
kel = gdf("""SELECT id, nama, kecamatan, round((ST_Area(geom)/1e6)::numeric, 2)::float8 AS luas_km2,
             ST_SimplifyPreserveTopology(geom, 10) AS geom FROM batas_kelurahan""").to_crs(4326)
try:
    nfk = tabel("""SELECT k.id, count(f.geom) AS n FROM batas_kelurahan k
                   LEFT JOIN fasilitas_osm f ON ST_Intersects(k.geom, f.geom) GROUP BY k.id""").set_index("id").n
except Exception:
    nfk = pd.Series(dtype=float)
kel["n_fas"] = kel.id.map(nfk).fillna(0).astype(float)
try:
    nf = tabel("""SELECT k.nama, count(f.geom) AS n_fas FROM batas_kecamatan k
                  LEFT JOIN fasilitas_osm f ON ST_Intersects(k.geom, f.geom) GROUP BY k.nama""").set_index("nama").n_fas
except Exception:
    nf = pd.Series(dtype=float)
kec["n_fas"] = kec.nama.map(nf).fillna(0).astype(float)

# ---------- panel kontrol (sidebar) ----------
try:
    kel_opt = tabel("SELECT nama, kecamatan FROM tema_kel WHERE kegiatan = 'Semua' ORDER BY nama")
    tema_ok = True
except Exception:   # 07_tema_wms.py belum dijalankan
    kel_opt = pd.DataFrame({"nama": kel.nama, "kecamatan": kel.kecamatan}); tema_ok = False
KEC0, KEL0, KEG0 = "Semua kecamatan", "Semua kelurahan", "Semua kegiatan"
DEFAULT = dict(tema=PLAIN, l_kec=True, l_kel=False, l_aset=False, f_kec=KEC0, f_kel=KEL0, f_keg=KEG0)
DOT = {"Pendidikan": "🔵", "Kesehatan": "🔴", "Tempat ibadah": "🟣", "Taman & olahraga": "🟢",
       "Transportasi": "🟠", "Layanan publik": "⚪", "Ekonomi": "🩷"}
def _reset():
    st.session_state.update(DEFAULT)
    for k in WARNA_FAS: st.session_state["fas_" + k] = False
for k, v in DEFAULT.items(): st.session_state.setdefault(k, v)

sb = st.sidebar
a, b = sb.columns([3, 2])
a.markdown('<p class="gp-side-eyebrow">Map explorer</p>', unsafe_allow_html=True)
b.button("Reset", on_click=_reset)

with sb.container(border=True):
    st.markdown('<span class="kartu-lime"></span><span class="gp-tag">🎨 Tampilan tematik</span>', unsafe_allow_html=True)
    tema = st.selectbox("Tampilan tematik", list(TEMA) + [PLAIN], key="tema", label_visibility="collapsed")
    st.markdown('<span class="gp-tag">🗺️ Layer peta</span>', unsafe_allow_html=True)
    l_kec = st.checkbox("Batas kecamatan", key="l_kec")
    l_kel = st.checkbox("Batas kelurahan", key="l_kel")
    l_aset = st.checkbox("Bidang / aset tanah", key="l_aset")

with sb.container(border=True):
    st.markdown('<span class="kartu-ungu"></span>', unsafe_allow_html=True)
    ph = st.empty()
    f_kec = st.selectbox("Kecamatan", [KEC0] + sorted(kec.nama), key="f_kec", label_visibility="collapsed")
    kel_opt["label"] = kel_opt.nama + " (Kec. " + kel_opt.kecamatan + ")"
    opsi_kel = [KEL0] + sorted(kel_opt[kel_opt.kecamatan == f_kec].label if f_kec != KEC0 else kel_opt.label)
    if st.session_state.get("f_kel") not in opsi_kel: st.session_state["f_kel"] = KEL0
    f_kel = st.selectbox("Kelurahan", opsi_kel, key="f_kel", label_visibility="collapsed")
    f_keg = st.selectbox("Kegiatan", [KEG0] + sorted(semua.kegiatan.unique()), key="f_keg", label_visibility="collapsed",
                         format_func=lambda v: v if v == KEG0 else (v or "(tanpa keterangan)"))

with sb.container(border=True):
    st.markdown('<span class="kartu-pink"></span><span class="gp-tag">📍 Fasilitas publik <small>OpenStreetMap</small></span>', unsafe_allow_html=True)
    kat = [k for k in WARNA_FAS if st.checkbox(f"{DOT[k]} {k}", key="fas_" + k)]

kel_nama = kel_kec = None
if f_kel != KEL0:
    _r = kel_opt[kel_opt.label == f_kel].iloc[0]; kel_nama, kel_kec = _r.nama, _r.kecamatan
fk_eff = f_kec if f_kec != KEC0 else kel_kec
f = semua
if fk_eff: f = f[f.kecamatan == fk_eff]
if kel_nama: f = f[f.kelurahan == kel_nama]
if f_keg != KEG0: f = f[f.kegiatan == f_keg]
ph.markdown(f'<span class="gp-tag">🔎 Filter aset <small>{len(f)} fitur</small></span>', unsafe_allow_html=True)
kec["aset_filter"] = kec.nama.map(f.groupby("kecamatan").size()).fillna(0).astype(float)
kec_tab = pd.DataFrame(kec.drop(columns="geom"))
sb.caption("Data: Pemerintah Kota Surabaya. Fasilitas dan basemap: © OpenStreetMap contributors. Layer WMS: GeoServer.")

t1, t2, t3, t4 = st.tabs(["Beranda", "Jelajahi Peta", "Analisis", "Data & Metadata"])

with t1:
    dens = pd.to_numeric(kec_tab.kepadatan, errors="coerce").mean()
    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(kartu("#d4ff3f", "Aset tanah", angka(len(f))), unsafe_allow_html=True)
    k2.markdown(kartu("#7ee8ff", "Kecamatan", angka(len(kec)), "batas administrasi"), unsafe_allow_html=True)
    k3.markdown(kartu("#ffb3d9", "Kelurahan", angka(len(kel)), "batas administrasi"), unsafe_allow_html=True)
    k4.markdown(kartu("#ffd84d", "Rata-rata kepadatan", angka(dens), "jiwa/km² per kecamatan"), unsafe_allow_html=True)
    x, y = st.columns(2)
    with x:
        st.markdown("#### 10 kecamatan terpadat (jiwa/km²)")
        st.bar_chart(kec_tab.sort_values("kepadatan", ascending=False).head(10).set_index("nama").kepadatan, color="#e8590c")
    with y:
        st.markdown("#### Aset per km² menurut kecamatan")
        st.bar_chart(kec_tab.set_index("nama").aset_per_km2, color="#6c2bff")

with t2:
    cari_ph = st.empty()
    fas = None
    fk, fl = fk_eff, kel_nama
    fg = None if f_keg == KEG0 else f_keg
    m = peta_dasar()
    # zoom ke wilayah yang dipilih; bila tidak ada filter wilayah, seluruh kota
    sasaran = kel[kel.nama == fl] if fl else (kec[kec.nama == fk] if fk else kec)
    bb = (sasaran if len(sasaran) else kec).total_bounds
    m.fit_bounds([[bb[1], bb[0]], [bb[3], bb[2]]])
    if not tema_ok:
        st.error("Tabel tema untuk layer GeoServer belum ada. Jalankan: python 07_tema_wms.py")
    if kat:   # data fasilitas dimuat hanya untuk kotak pencarian; gambarnya dari GeoServer
        try:
            sql = """SELECT kategori, props->>'name' AS nama, ST_Transform(geom, 4326) AS geom FROM fasilitas_osm WHERE kategori = ANY(:k)"""
            p = {"k": list(kat)}
            if fk:
                sql += " AND ST_Intersects(geom, (SELECT geom FROM batas_kecamatan WHERE nama = :kc LIMIT 1))"; p["kc"] = fk
            fas = gdf(sql, p).head(3000)
        except Exception:
            fas = None
    layers, styles, cql = susun_wms(tema, l_kec, l_kel, l_aset, kat, fk, fl, fg)
    if layers and tema_ok:
        lapis_wms(m, layers, styles, cql)
        err = cek_wms(layers, styles, cql)
        if err: st.error("Layer GeoServer (WMS) tidak bisa dimuat: " + err)
        m.add_child(InfoWMS(GS_WMS, layers, cql))
        if l_kec or l_kel: legenda_wms(m, tema, "kel" if l_kel else "kec", fg, fk)
    opsi = {}
    for r in kec.itertuples(): opsi[f"Kecamatan {r.nama}"] = r.geom
    for r in kel.itertuples(): opsi[f"Kelurahan {r.nama} · Kec. {r.kecamatan}"] = r.geom
    for r in f.to_crs(4326).itertuples(): opsi[f"Aset #{r.id} · {r.kegiatan or 'tanpa keterangan'} · {r.kelurahan}"] = r.geom
    if fas is not None:
        for r in fas.itertuples():
            if ada(r.nama): opsi[f"{r.kategori}: {r.nama}"] = r.geom
    with cari_ph:
        pilih_cari = st.selectbox("Cari", list(opsi), index=None, key="cari", label_visibility="collapsed",
                                  placeholder="⌕  Cari kecamatan, kelurahan, aset, atau fasilitas…")
    if pilih_cari:
        g = opsi[pilih_cari]
        x0, y0, x1, y1 = g.bounds
        m.fit_bounds([[y0, x0], [y1, x1]], max_zoom=17)
        folium.GeoJson(g.__geo_interface__, style_function=lambda _: {"color": "#ff2e93", "weight": 5, "fillOpacity": .1}, control=False).add_to(m)
    folium.LayerControl(position="topright", collapsed=False).add_to(m)
    st_folium(m, height=700, use_container_width=True, returned_objects=[], key="m1")

with t3:
    s1, s2, s3 = st.tabs(["Radius", "Analisis Wilayah", "Ringkasan"])
    with s1:
        r = st.slider("Radius (m)", 100, 3000, 500, 100)
        st.caption("Klik peta untuk menentukan titik pusat.")
        lon, lat = st.session_state.get("titik", (112.74, -7.275))
        h = gdf("SELECT * FROM fn_aset_radius(:x,:y,:r)", {"x": lon, "y": lat, "r": float(r)})
        m2 = peta_dasar((lat, lon), 14 if "titik" in st.session_state else 12)
        folium.Circle((lat, lon), radius=r, color="#ed9d35", weight=2, fill=True, fill_color="#f5b95e", fill_opacity=.15).add_to(m2)
        folium.Marker((lat, lon), tooltip="Titik pusat", icon=folium.Icon(color="orange", icon="crosshairs", prefix="fa")).add_to(m2)
        if len(h): lapis_aset(m2, h.to_crs(4326), "Aset dalam radius")
        k = st_folium(m2, height=520, use_container_width=True, returned_objects=["last_clicked"], key="m2").get("last_clicked")
        if k and (k["lng"], k["lat"]) != (lon, lat):
            st.session_state.titik = (k["lng"], k["lat"]); st.rerun()
        st.metric("Aset dalam radius", len(h))
        if len(h): st.dataframe(h.drop(columns="geom"), hide_index=True)
        unduh(h, "aset_radius")
    with s2:
        a, b = st.columns(2)
        with a:
            st.markdown("#### Aset per km² menurut kecamatan")
            st.bar_chart(kec_tab.set_index("nama").aset_per_km2, color="#6c2bff")
        with b:
            st.markdown("#### Kepadatan penduduk vs aset per km²")
            st.scatter_chart(kec_tab, x="kepadatan", y="aset_per_km2", color="#ff2e93")
    with s3:
        st.dataframe(kec_tab.drop(columns=["id", "aset_filter"]), hide_index=True)

with t4:
    st.markdown("#### Katalog metadata")
    st.dataframe(tabel("SELECT * FROM dataset_metadata"), hide_index=True)
    st.markdown("#### Unduh aset (hasil filter di panel kiri)")
    st.metric("Aset sesuai filter", len(f))
    unduh(f, "aset_tanah")
