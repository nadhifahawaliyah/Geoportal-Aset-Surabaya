ALTER TABLE aset_tanah ADD PRIMARY KEY (id);
ALTER TABLE batas_kecamatan ADD PRIMARY KEY (id);
ALTER TABLE batas_kelurahan ADD PRIMARY KEY (id);
CREATE INDEX ON aset_tanah USING gist(geom);
CREATE INDEX ON batas_kecamatan USING gist(geom);
CREATE INDEX ON batas_kelurahan USING gist(geom);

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

CREATE TABLE dataset_metadata (
 nama_tabel text PRIMARY KEY, judul text, produsen text, tahun_data int,
 crs_epsg int, lisensi text, atribusi text, layanan_wms text, layanan_wfs text);
INSERT INTO dataset_metadata VALUES
('aset_tanah','Aset tanah (garis bidang) Kota Surabaya','Pemerintah Kota Surabaya',2023,32749,
 'Tidak dinyatakan; digunakan terbatas untuk keperluan akademik',
 'Sumber data: Pemerintah Kota Surabaya',NULL,NULL),
('batas_kecamatan','Batas Administrasi Kecamatan Kota Surabaya','Pemerintah Kota Surabaya',2026,32749,
 'Tidak dinyatakan; digunakan terbatas untuk keperluan akademik',
 'Sumber: Peraturan Wali Kota Surabaya tentang batas wilayah',NULL,NULL),
('batas_kelurahan','Batas Administrasi Kelurahan Kota Surabaya','Pemerintah Kota Surabaya',2026,32749,
 'Tidak dinyatakan; digunakan terbatas untuk keperluan akademik',
 'Sumber: Peraturan Wali Kota Surabaya tentang batas wilayah',NULL,NULL);
UPDATE dataset_metadata SET
 layanan_wms='http://localhost:8080/geoserver/sby/wms',
 layanan_wfs='http://localhost:8080/geoserver/sby/wfs';
