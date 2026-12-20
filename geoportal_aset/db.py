# Koneksi PostgreSQL. Setelan dibaca dari variabel lingkungan atau berkas .env (lihat .env.example).
# Tidak ada kata sandi di dalam kode.
import os, pathlib
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

def _muat_env():
    p = pathlib.Path(__file__).with_name(".env")
    if p.is_file():
        for b in p.read_text(encoding="utf-8-sig").splitlines():
            b = b.strip()
            if b and not b.startswith("#") and "=" in b:
                k, v = b.split("=", 1)
                os.environ[k.strip()] = v.strip().strip("\"'")  # .env menang atas variabel lama di Windows
_muat_env()

if "PGPASSWORD" not in os.environ:
    raise SystemExit("PGPASSWORD belum diatur. Salin .env.example menjadi .env lalu isi sandi PostgreSQL Anda "
                     "(atau: set PGPASSWORD=... di Command Prompt).")

PG = dict(host=os.getenv("PGHOST", "localhost"), port=int(os.getenv("PGPORT", "5432")),
          user=os.getenv("PGUSER", "postgres"), password=os.environ["PGPASSWORD"],
          database=os.getenv("PGDATABASE", "geoportal_aset"))
engine = create_engine(URL.create("postgresql+psycopg", username=PG["user"], password=PG["password"],
                                  host=PG["host"], port=PG["port"], database=PG["database"]))
