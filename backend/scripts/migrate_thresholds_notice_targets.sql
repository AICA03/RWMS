-- 11-27 · 공정별 결함 임계값 표 + 공지 대상 공정 열. 새 서버 코드를 올리기 **전에** 실행한다
-- (없으면 판정 목록·공지 조회가 500). 여러 번 돌려도 된다. 있는 데이터는 건드리지 않는다.
BEGIN;
CREATE TABLE IF NOT EXISTS process_defect_threshold (
    process_id BIGINT NOT NULL REFERENCES process (process_id),
    defect_code VARCHAR(3) NOT NULL,
    threshold NUMERIC(5, 4) NOT NULL,
    updated_by BIGINT REFERENCES app_user (user_id),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (process_id, defect_code),
    CONSTRAINT ck_process_defect_threshold_code CHECK (
        defect_code IN ('C01','C02','C03','C04','C05','C06','C07','C08','C09','C10','C11')
    ),
    CONSTRAINT ck_process_defect_threshold_range CHECK (threshold >= 0 AND threshold <= 1)
);
-- NULL = 전체 공지, 배열 = 그 공정 담당자만. 옛 공지는 NULL(전체)로 남는다
ALTER TABLE notice ADD COLUMN IF NOT EXISTS target_process_ids BIGINT[];
COMMIT;
