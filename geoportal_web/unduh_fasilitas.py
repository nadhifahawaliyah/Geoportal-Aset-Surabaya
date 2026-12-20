# Jalankan sekali dari folder website:  python unduh_fasilitas.py
import json, os, time, urllib.request, urllib.parse
BBOX = "-7.36,112.59,-7.18,112.86"
KATEGORI = {
 "Pendidikan": '[amenity~"^(kindergarten|school|college|university|library)$"]',
 "Kesehatan": '[amenity~"^(hospital|clinic|doctors|dentist|pharmacy)$"]',
 "Tempat ibadah": '[amenity=place_of_worship]',
 "Taman & olahraga": '[leisure~"^(park|playground|pitch|sports_centre|stadium)$"]',
 "Transportasi": ['[amenity~"^(bus_station|parking|fuel)$"]', '[highway=bus_stop]', '[railway=station]'],
 "Layanan publik": '[amenity~"^(police|fire_station|townhall|community_centre)$"]',
 "Ekonomi": ['[amenity~"^(marketplace|bank|atm)$"]', '[shop~"^(supermarket|mall)$"]'],
}
SERVER = ["https://overpass-api.de/api/interpreter",
          "https://overpass.private.coffee/api/interpreter",
          "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
          "https://overpass.kumi.systems/api/interpreter"]

def ambil(q):
    for i in range(12):
        url = SERVER[i % len(SERVER)]
        try:
            req = urllib.request.Request(url, urllib.parse.urlencode({"data": q}).encode(),
                                         {"User-Agent": "SurabayaSpatial/1.0 (tugas kuliah)"})
            data = json.load(urllib.request.urlopen(req, timeout=120))
            if "remark" in data:  # hasil terpotong
                raise ValueError(data["remark"])
            return data["elements"]
        except Exception as e:
            print("  gagal di", url.split("/")[2], "-", e); time.sleep(10 + 5 * i)
    raise SystemExit("Server masih sibuk. Jalankan lagi nanti, yang sudah berhasil tidak diulang.")

os.makedirs("data/cache", exist_ok=True)
fitur = []
for nama, tag in KATEGORI.items():
    cache = f"data/cache/{nama}.json"
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as f:
            hasil = json.load(f)
        if isinstance(hasil, dict):  # unduhan dari Overpass Turbo
            hasil = hasil["elements"]
    else:
        daftar = tag if isinstance(tag, list) else [tag]
        isi = "".join(f"nwr{t}({BBOX});" for t in daftar)
        hasil = ambil(f"[out:json][timeout:90];({isi});out center tags;")
        with open(cache, "w", encoding="utf-8") as f:
            json.dump(hasil, f)
        time.sleep(5)
    for e in hasil:
        c = e.get("center", e)
        fitur.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [c["lon"], c["lat"]]},
                      "properties": {**e.get("tags", {}), "kategori": nama, "osm_id": f'{e["type"]}/{e["id"]}'}})
    print(nama, len(hasil))

with open("data/fasilitas.geojson", "w", encoding="utf-8") as f:
    json.dump({"type": "FeatureCollection", "features": fitur}, f, ensure_ascii=False)
print("Tersimpan:", len(fitur), "objek")
