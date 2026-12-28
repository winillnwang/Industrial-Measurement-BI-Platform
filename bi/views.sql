-- PostgreSQL：以台灣時區彙總日期；僅提供 BI 使用的唯讀資料視圖。
CREATE OR REPLACE VIEW bi_measurement_fact AS
SELECT m.source_id, d.code AS device_code, p.code AS product_code,
       m.metric, m.unit, m.lot, m.measured_at,
       (m.measured_at AT TIME ZONE 'Asia/Taipei')::date AS local_date,
       m.value, m.lower AS lsl, m.upper AS usl, m.passed,
       CASE WHEN m.passed THEN 'PASS' WHEN m.value < m.lower THEN 'Below LSL' ELSE 'Above USL' END AS result
FROM measurements_measurement m
JOIN measurements_device d ON d.id = m.device_id
JOIN measurements_product p ON p.id = m.product_id;

CREATE OR REPLACE VIEW bi_import_quality AS
SELECT id, source, started_at, accepted, duplicates, rejected FROM measurements_importbatch;
