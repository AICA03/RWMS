-- 눈으로 확인하는 용도. DB 편집기에서 한 덩어리씩 실행한다.
--
-- 접속: 127.0.0.1:5432 / fp / fp / fp
--       localhost 를 쓰면 ::1 때문에 16초씩 멈춘다 (backend/README.md)
--
-- inspection.env_note = 'DEMO_GENERATED' 인 행은 모델 결과가 아니라
-- 정답 라벨에서 지어낸 시연 데이터다. 성능 근거로 쓰지 않는다 (BR-13).


-- ════════════════════════════════════════════════════════════════
-- 1. 진짜 Intel 데이터 — weld_sample
-- ════════════════════════════════════════════════════════════════

-- 샘플 한 건. image_paths 가 5장 배열인 것을 본다.
SELECT sample_id, batch_id, category, split,
       current_a, voltage_v, gas_bar, weld_type, steel_type, thickness_mm,
       jsonb_array_length(image_paths) AS 이미지장수,
       image_paths, audio_path, sensor_path
FROM weld_sample
LIMIT 5;

-- 문서 기록과 맞는지: 4,040 샘플 / 배치 236 / 이미지 20,185장
SELECT count(*)                                   AS 샘플,
       count(DISTINCT batch_id)                   AS 배치,
       sum(jsonb_array_length(image_paths))       AS 이미지총계,
       count(*) FILTER (WHERE jsonb_array_length(image_paths) = 0) AS 이미지없는샘플
FROM weld_sample;

-- 클래스 분포. Porosity_w_Excessive_Penetration 이 복합 클래스다.
SELECT category AS 클래스, count(*) AS 건수
FROM weld_sample GROUP BY category ORDER BY count(*) DESC;

-- BR-02 확인 — 한 배치가 여러 분할에 걸쳐 있으면 누수다. 0행이어야 한다.
--
-- 지금은 팀 분할 파일(v2_661717_s42.json, 배치 단위 66/17/17)로 적재해
-- 0행이다. 원본 manifest.csv 의 SPLIT 으로 적재하면 236개 중 216개가
-- 걸린다 — 비지도용이라 배치를 고려하지 않기 때문이다.
--
-- 그대로 학습에 쓰면 성능이 부풀려진다. 검출 실험에서 mAP50 이 0.872 로
-- 나왔다가 배치 단위로 고치니 0.709 가 진짜 값이었다.
SELECT batch_id, count(DISTINCT split) AS 분할수, array_agg(DISTINCT split) AS 분할
FROM weld_sample GROUP BY batch_id HAVING count(DISTINCT split) > 1;


-- ════════════════════════════════════════════════════════════════
-- 2. 판정 — inspection (채널 3개가 컬럼으로 나란히)
-- ════════════════════════════════════════════════════════════════

SELECT i.inspection_id, p.line_code || p.process_no AS 공정, i.status AS 판정,
       i.image_score AS 이미지, i.audio_score AS 오디오, i.sensor_score AS 센서,
       i.is_conflict AS 채널불일치,
       i.severity_grade AS 심각도,          -- NULL = 아직 사람이 판단 안 함
       i.inspected_at
FROM inspection i JOIN process p ON p.process_id = i.process_id
ORDER BY i.inspected_at DESC
LIMIT 20;

-- 판단 보류만. 채널이 서로 어긋난 것들이다 (화면 S-04 의 재료).
SELECT inspection_id, image_score AS 이미지, audio_score AS 오디오, sensor_score AS 센서
FROM inspection WHERE status = 'HOLD'
ORDER BY abs(image_score - audio_score) DESC
LIMIT 10;


-- ════════════════════════════════════════════════════════════════
-- 3. 다중 라벨 — 복합 결함이 두 행으로 동시에 참이 되는지
-- ════════════════════════════════════════════════════════════════

-- 기공(C01) + 과용입(C06) 이 함께 임계를 넘은 판정
SELECT i.inspection_id, s.category AS 원본라벨,
       string_agg(d.defect_code || ' ' || round(d.probability * 100) || '%',
                  ' · ' ORDER BY d.defect_code) AS 초과결함
FROM inspection i
JOIN weld_sample s      ON s.sample_id = i.sample_id
JOIN inspection_defect d ON d.inspection_id = i.inspection_id AND d.is_over_threshold
WHERE s.category = 'Porosity_w_Excessive_Penetration'
GROUP BY i.inspection_id, s.category
LIMIT 10;

-- 판정 한 건의 결함 9종 전체 (C01~C09). 임계값 미만도 저장하는 것을 본다.
SELECT defect_code AS 코드, probability AS 확률, is_over_threshold AS 초과
FROM inspection_defect
WHERE inspection_id = (SELECT inspection_id FROM inspection WHERE status = 'DEFECT' LIMIT 1)
ORDER BY probability DESC;


-- ════════════════════════════════════════════════════════════════
-- 4. TASK — 확인 축과 조치 축이 다른 것
-- ════════════════════════════════════════════════════════════════

SELECT t.status AS 확인상태,
       count(*)                                        AS 전체,
       count(*) FILTER (WHERE t.completed_at IS NULL)  AS 미처리,
       count(*) FILTER (WHERE t.completed_at IS NOT NULL) AS 완료
FROM task t GROUP BY t.status;
-- ACKNOWLEDGED 인데 미처리인 행이 있다. 확인 != 완료 (B-8.5).

-- 공정별 미처리 목록 (화면 S-10, 교대 승계)
SELECT t.task_id, t.status, t.ack_source AS 확인경로,
       u.name AS 확인자, i.status AS 판정, i.sample_id
FROM task t
JOIN inspection i ON i.inspection_id = t.inspection_id
JOIN process p    ON p.process_id = i.process_id
LEFT JOIN app_user u ON u.user_id = t.acknowledged_by
WHERE p.line_code = 'A' AND p.process_no = 1
  AND t.completed_at IS NULL
ORDER BY t.created_at
LIMIT 15;


-- ════════════════════════════════════════════════════════════════
-- 5. 접근 제어 — 작업자와 관리자가 다르게 보이는지
-- ════════════════════════════════════════════════════════════════

-- 계정과 담당 공정
SELECT u.login_id AS 사번, u.name AS 이름, u.role AS 역할,
       coalesce(string_agg(p.line_code || p.process_no, ', ' ORDER BY p.process_id), '전체') AS 담당
FROM app_user u
LEFT JOIN process p ON p.process_id = ANY(u.process_ids)
GROUP BY u.user_id ORDER BY u.login_id;

-- 김길동(20240001, A1·A2 담당) 이 볼 수 있는 판정만
SELECT count(*) AS 김길동이_보는_판정
FROM inspection i
WHERE i.process_id = ANY(
  (SELECT process_ids FROM app_user WHERE login_id = '20240001')::bigint[]
);

-- 관리자는 전부
SELECT count(*) AS 관리자가_보는_판정 FROM inspection;

-- 통계는 라인 단위라 범위가 다르다. A라인 전체 = A1+A2+A3
SELECT count(*) AS A라인_통계_범위
FROM inspection i JOIN process p ON p.process_id = i.process_id
WHERE p.line_code = 'A';


-- ════════════════════════════════════════════════════════════════
-- 6. 통계 화면 재료 (S-01)
-- ════════════════════════════════════════════════════════════════

SELECT p.line_code || p.process_no AS 공정,
       count(*) FILTER (WHERE i.status = 'NORMAL') AS 정상,
       count(*) FILTER (WHERE i.status = 'DEFECT') AS 결함,
       count(*) FILTER (WHERE i.status = 'HOLD')   AS 보류,
       round(100.0 * count(*) FILTER (WHERE i.status <> 'NORMAL') / count(*), 1) AS 불량률
FROM inspection i JOIN process p ON p.process_id = i.process_id
GROUP BY p.process_id, p.line_code, p.process_no
ORDER BY p.process_id;

-- 일자별 추세
SELECT date(i.inspected_at) AS 날짜,
       count(*) AS 전체,
       count(*) FILTER (WHERE i.status = 'DEFECT') AS 결함
FROM inspection i
GROUP BY date(i.inspected_at) ORDER BY 1 DESC
LIMIT 14;


-- ════════════════════════════════════════════════════════════════
-- 7. 시연 데이터 구분
-- ════════════════════════════════════════════════════════════════

SELECT coalesce(env_note, '(없음)') AS 표시, count(*) AS 건수
FROM inspection GROUP BY env_note;
-- DEMO_GENERATED = 지어낸 데이터.
-- 지우려면: python scripts/make_demo_inspections.py --clear
