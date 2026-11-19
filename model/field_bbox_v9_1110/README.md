# 비드 바운딩 박스 검출 가중치 — v9 (2026-11-10 채택, 11-11 프리필 교체 확정)

**`v9_11n_s480_e30_seed2026_last.pt`** — yolo11n · 입력 480 · 30에폭 · 시드 2026 · 2~9차 수집분 학습(train 8,303장).
원본은 `feature/ml-split` 의 `ml/field_bbox/weights/` (커밋 e36c976, 김대호). 여기는 서버가 바로 쓰도록 둔 사본이다.

- SHA256 `459C4AF4C9889D172DEB257BB4670F2A688E13942F1B07B1428DAAA0606DEABD` (노션 11/10 📦 토글과 일치 확인)
- 쓰는 규칙은 v4 와 같다 — `imgsz 480 · conf 0.01` 풀에서 **사진 중심에 가장 가까운 박스 1개**
  (`backend/app/services/ml_bridge.select_bead_box`). 박스 → 폭 ×1.047 · 4:3 크롭 → 분류 모델 입력.
- 근거·수치는 노션 아카이빙 11/10 「📦 비드 박스(BB) 모델 v5」 토글과 `ml/field_bbox/RESULTS.md`.

`.env` 의 `BBOX_WEIGHTS=model/field_bbox_v9_1110/v9_11n_s480_e30_seed2026_last.pt` 로 가리킨다.
Drive 수신함(휴대폰 원본 사진)은 이 가중치가 있어야 켜진다.
