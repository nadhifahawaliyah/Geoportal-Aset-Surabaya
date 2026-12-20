import glob, re, pandas as pd, geopandas as gpd, shapely
from db import engine

def luas(v):
    s = "" if pd.isna(v) else str(v).strip()
    if "," in s: s = s.replace(",", "")                      # 23,818.80
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s): s = s.replace(".", "")  # 2.586 = 2586
    elif not re.fullmatch(r"\d+(\.0+)?", s): return None     # ambigu, cek manual
    try: return float(s)
    except ValueError: return None

def pick(g, *names):
    out = pd.Series(None, index=g.index, dtype=object)
    for n in names:
        if n in g: out = out.fillna(g[n])
    return out

rows = []
for f in glob.glob("raw/2023/*.shp"):
    g = gpd.read_file(f)
    sbd, sert = pick(g, "L_SBD_M2", "L_SBD_M²"), pick(g, "L_Sert_M2", "L_Sert_M²")
    # Kolom pribadi (nama, alamat, NIB, nomor hak) sengaja TIDAK dimuat
    rows.append(gpd.GeoDataFrame({
        "kelurahan_atribut": g.Kelurahan, "kecamatan_atribut": g.Kecamatan,
        "tahun": pd.to_numeric(g.Tahun, errors="coerce").replace(0, float("nan")),
        "kegiatan": g.Keg_Tanah, "luas_sbd_teks": sbd, "luas_sert_teks": sert,
        "luas_sbd_m2": sbd.map(luas), "luas_sert_m2": sert.map(luas),
        "terbit_sert": g.TerbitSert, "sumber_file": f.replace("\\", "/").split("/")[-1],
    }, geometry=g.geometry, crs=g.crs))
aset = pd.concat(rows, ignore_index=True)
aset.insert(0, "id", range(1, len(aset) + 1))

def save(g, name):
    g = g.rename_geometry("geom")
    g["geom"] = shapely.force_2d(g.geom.values)
    g.to_postgis(name, engine, if_exists="replace", index=False)
    print(name, len(g))

d = "raw/Batas Surabaya 2026/"
key = lambda s: re.sub("[^A-Z]", "", str(s).upper())
kec = gpd.read_file(d + "_03_Batas_Administrasi_Kec_Ar.shp")
pdt = pd.read_csv("raw/kepadatan_kecamatan_2024.csv", sep=";", encoding="utf-8-sig").dropna()
pdt.columns = ["nama", "kepadatan"]
kec["kepadatan"] = kec.K.map(key).map(dict(zip(pdt.nama.map(key), pdt.kepadatan)))
kec = kec.assign(id=range(1, len(kec) + 1), nama=kec.K.str.title())
kel = gpd.read_file(d + "_02_Batas_Administrasi_Kel_Ar.shp")
kel = kel.assign(id=range(1, len(kel) + 1), nama=kel.DESA, kecamatan=kel.KECAMATAN)
save(aset, "aset_tanah")
save(kec[["id", "nama", "kepadatan", "geometry"]], "batas_kecamatan")
save(kel[["id", "nama", "kecamatan", "geometry"]], "batas_kelurahan")
