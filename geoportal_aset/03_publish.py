import os, requests
import db  # memuat .env (GS_PASSWORD, PG*)
U = os.getenv("GS_URL", "http://localhost:8080/geoserver") + "/rest"
A = ("admin", os.environ["GS_PASSWORD"])
def post(path, body):
    r = requests.post(U + path, json=body, auth=A)
    print(path, body, r.status_code, "" if r.ok else r.text)
post("/workspaces", {"workspace": {"name": "sby"}})
conn = dict(dbtype="postgis", host=db.PG["host"], port=str(db.PG["port"]), database=db.PG["database"],
            schema="public", user=db.PG["user"], passwd=db.PG["password"])
post("/workspaces/sby/datastores", {"dataStore": {"name": "postgis_aset",
     "connectionParameters": {"entry": [{"@key": k, "$": v} for k, v in conn.items()]}}})
for n in ["batas_kecamatan", "batas_kelurahan", "v_aset", "v_ringkasan_kecamatan"]:
    post("/workspaces/sby/datastores/postgis_aset/featuretypes",
         {"featureType": {"name": n, "nativeName": n, "srs": "EPSG:32749"}})
