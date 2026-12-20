-- Menyelaraskan tabel dataset_metadata dengan qa_akhir.sql milik dosen (butuh kolom dataset_id dan tipe_geometri).
-- Aman dijalankan berulang.  psql -U postgres -d geoportal_aset -f uji/selaraskan_metadata.sql
ALTER TABLE dataset_metadata ADD COLUMN IF NOT EXISTS dataset_id varchar(10);
ALTER TABLE dataset_metadata ADD COLUMN IF NOT EXISTS tipe_geometri varchar(20);

WITH baru AS (SELECT nama_tabel, row_number() OVER (ORDER BY nama_tabel) AS r FROM dataset_metadata WHERE dataset_id IS NULL),
     awal AS (SELECT coalesce(max(substr(dataset_id, 3)::int), 0) AS m FROM dataset_metadata WHERE dataset_id ~ '^DS[0-9]+$')
UPDATE dataset_metadata d SET dataset_id = 'DS' || lpad((baru.r + awal.m)::text, 2, '0')
FROM baru, awal WHERE d.nama_tabel = baru.nama_tabel;

UPDATE dataset_metadata m SET tipe_geometri = coalesce(
  (SELECT g.type FROM geometry_columns g WHERE g.f_table_schema = 'public' AND g.f_table_name = m.nama_tabel LIMIT 1), 'TANPA GEOMETRI')
WHERE tipe_geometri IS NULL;

SELECT dataset_id, nama_tabel, tipe_geometri, layanan_wms IS NOT NULL AS ada_wms FROM dataset_metadata ORDER BY 1;
