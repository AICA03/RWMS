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
    # "작업 누락": "missing",  # v7부터 클래스 제외(11/5 팀장 확정 — 분할에서도 제외). v23456 이하 7클래스 재현 시 복원
    # "편용접": "offweld",     # 동상 (11/3 제외 확정 → 11/5 작업 누락과 함께 적용). 라벨 기록 자체는 정본에 유지
    # "오버랩": "overlap",   # 10/30 클래스 소멸. v23456 이하 재현·옛 모델 평가 시 이 줄 복원
    #                          (주의: 매핑에 있으면 build_cls_dataset 이 빈 폴더를 만들어 nc 가 어긋난다 — 10/30 사고)
}
CLASS_TO_LABEL = {v: k for k, v in LABEL_TO_CLASS.items()}
GOOD = "good"
