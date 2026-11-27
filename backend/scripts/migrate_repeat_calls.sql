-- 판정 생성 프로세스를 중지한 상태에서 새 서버 코드를 시작하기 전에 실행한다.
BEGIN;
ALTER TABLE supervisor_call ALTER COLUMN requested_by DROP NOT NULL;
ALTER TABLE supervisor_call ADD COLUMN IF NOT EXISTS bead_no SMALLINT;
ALTER TABLE supervisor_call ADD COLUMN IF NOT EXISTS defect_code VARCHAR(3);
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'supervisor_call'::regclass
                   AND conname = 'ck_call_request_origin') THEN
        ALTER TABLE supervisor_call ADD CONSTRAINT ck_call_request_origin CHECK (
            (requested_by IS NOT NULL AND bead_no IS NULL AND defect_code IS NULL)
            OR (requested_by IS NULL AND inspection_id IS NOT NULL
                AND bead_no IS NOT NULL AND defect_code IS NOT NULL)
        );
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS daily_bead_defect (
    work_date DATE NOT NULL,
    process_id BIGINT NOT NULL REFERENCES process(process_id),
    bead_no SMALLINT NOT NULL,
    defect_code VARCHAR(3) NOT NULL,
    sample_id VARCHAR(128) NOT NULL,
    inspection_id BIGINT NOT NULL REFERENCES inspection(inspection_id) ON DELETE CASCADE,
    PRIMARY KEY (work_date, process_id, bead_no, defect_code, sample_id)
);

-- 적용 전 오늘 발생한 건도 다음 5건 경계에 포함한다. 과거 호출을 소급 생성하지 않는다.
WITH bounds AS (
    SELECT (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Seoul')::date AS work_date
), today AS (
    SELECT b.work_date, i.process_id, i.sample_id, i.inspection_id, i.beads, i.image_no
    FROM inspection i CROSS JOIN bounds b
    WHERE i.inspected_at >= (b.work_date::timestamp AT TIME ZONE 'Asia/Seoul')
      AND i.inspected_at < ((b.work_date + 1)::timestamp AT TIME ZONE 'Asia/Seoul')
      AND NOT i.image_missing
      AND COALESCE(i.env_note, '') NOT IN ('DEMO_SITE', 'DEMO_GENERATED')
), hits AS (
    SELECT t.work_date, t.process_id, b.bead_no, d.defect_code, t.sample_id, t.inspection_id
    FROM today t
    CROSS JOIN LATERAL jsonb_to_recordset(
        CASE WHEN jsonb_typeof(t.beads) = 'array' THEN t.beads ELSE '[]'::jsonb END
    ) AS b(bead_no smallint, defects jsonb)
    CROSS JOIN LATERAL jsonb_to_recordset(
        CASE WHEN jsonb_typeof(b.defects) = 'array' THEN b.defects ELSE '[]'::jsonb END
    ) AS d(defect_code text, is_over_threshold boolean)
    WHERE d.is_over_threshold AND b.bead_no IS NOT NULL AND d.defect_code IS NOT NULL
    UNION ALL
    SELECT t.work_date, t.process_id, t.image_no + 1, d.defect_code, t.sample_id, t.inspection_id
    FROM today t JOIN inspection_defect d USING (inspection_id)
    WHERE t.image_no IS NOT NULL AND jsonb_typeof(t.beads) IS DISTINCT FROM 'array'
      AND d.is_over_threshold
)
INSERT INTO daily_bead_defect (work_date, process_id, bead_no, defect_code, sample_id, inspection_id)
SELECT work_date, process_id, bead_no, defect_code, sample_id, min(inspection_id)
FROM hits GROUP BY work_date, process_id, bead_no, defect_code, sample_id
ON CONFLICT DO NOTHING;
COMMIT;
