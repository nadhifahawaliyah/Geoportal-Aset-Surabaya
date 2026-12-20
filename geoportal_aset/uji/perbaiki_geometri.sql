-- Memperbaiki tipe geometri batas_kecamatan dan batas_kelurahan (dari GEOMETRY umum menjadi MultiPolygon, SRID 32749),
-- supaya pemeriksaan QA #4 lolos. Kolom yang dipakai view tidak bisa diubah tipenya, jadi view dan fungsi dilepas lalu dibuat ulang
-- (definisinya salinan dari 02_database.sql). Jalankan:  psql -d geoportal_aset -f uji/perbaiki_geometri.sql
BEGIN;
DROP FUNCTION IF EXISTS fn_aset_radius(float8, float8, float8);
DROP VIEW IF EXISTS v_ringkasan_kecamatan;
DROP VIEW IF EXISTS v_aset;
ALTER TABLE batas_kecamatan ALTER COLUMN geom TYPE geometry(MultiPolygon,32749) USING ST_Multi(ST_SetSRID(geom,32749));
ALTER TABLE batas_kelurahan ALTER COLUMN geom TYPE geometry(MultiPolygon,32749) USING ST_Multi(ST_SetSRID(geom,32749));

CREATE VIEW v_aset AS
SELECT a.id, a.kegiatan, a.tahun, a.luas_sbd_m2, a.luas_sert_m2, a.terbit_sert,
       k.nama AS kecamatan, l.nama AS kelurahan,
       round(ST_Length(a.geom)::numeric,2) AS keliling_garis_m, a.geom
FROM aset_tanah a
LEFT JOIN batas_kelurahan l ON ST_Intersects(l.geom, ST_PointOnSurface(a.geom))
LEFT JOIN batas_kecamatan k ON ST_Intersects(k.geom, ST_PointOnSurface(a.geom));

CREATE VIEW v_ringkasan_kecamatan AS
SELECT k.id, k.nama, k.kepadatan, count(v.id) AS jumlah_aset,
       round((count(v.id)/(ST_Area(k.geom)/1e6))::numeric,2) AS aset_per_km2, k.geom
FROM batas_kecamatan k LEFT JOIN v_aset v ON v.kecamatan = k.nama
GROUP BY k.id;

CREATE FUNCTION fn_aset_radius(p_lon float8, p_lat float8, p_r float8)
RETURNS SETOF v_aset LANGUAGE sql STABLE AS $$
 SELECT * FROM v_aset WHERE ST_DWithin(geom,
   ST_Transform(ST_SetSRID(ST_MakePoint(p_lon,p_lat),4326),32749), p_r) $$;
COMMIT;
