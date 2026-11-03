# -*- coding: utf-8 -*-
"""현장 분류 공통 라벨 정의 — 매니페스트 한글 라벨 ↔ 클래스 폴더명 매핑.

train/eval/빌드가 같은 매핑을 쓰도록 한 파일에 둔다. 매핑에 없는 라벨(기타 등)은
학습에서 제외하고 건수를 보고한다.
"""
from __future__ import annotations

# 폴더명은 ASCII — 파드/윈도우 혼용 환경에서 한글 경로 사고를 피한다
LABEL_TO_CLASS = {
    "정상": "good",
    "기공": "porosity",
    "크레이터 크랙": "crack",
    "용락": "burnthrough",
    "과볼록": "overconvex",
    "작업 누락": "missing",
    "편용접": "offweld",   # ⚠️ 제외 확정(11/3 팀장: 누적 15장·측정 불가·F1 0)이나 **적용은 v7 편입부터**(11/3 밤 재결정 —
    #                        3×3·버전×스케일 격자와의 비교 일관성 유지, 클래스 개편은 전수조사 후 데이터 개편과 함께 한 번에).
    #                        v7 편입 시 이 줄을 제거한다.
    "오버랩": "overlap",   # v5(10/27 수집)부터 — 신규 결함, 한 공정 한정(아이폰만). v2~v4 엔 없음
}
CLASS_TO_LABEL = {v: k for k, v in LABEL_TO_CLASS.items()}
GOOD = "good"
