# -*- coding: utf-8 -*-
"""성우 아이폰 패키지 — EXIF 시각 기반 부품 그룹표 생성.

1부품 = 비드 5장 작업 관행(팀 확인, 10-17)을 전제로:
- 15초 이상 간격에서 1차 분할
- 실사용 10·15장 그룹은 내부의 큰 간격에서 5장 단위로 세분
- 신뢰 판정: 실사용 5장 + 내부 최대 간격 ≤10s + 양쪽 경계 ≥15s → '확정', 아니면 '확인 필요'

산출: part_groups.csv (부품번호, 사진 id, 라벨 요약, 간격 근거, 판정)
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261015"
SRC = os.path.join(ROOT, "아이폰13pro_성우")
PKG = "labeling_iphone13pro_sungwoo"
SPLIT_GAP = 15      # 1차 분할 간격(초)
TIGHT_GAP = 10      # '확정' 판정에 허용하는 그룹 내부 최대 간격(초)

rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "merged_labels.csv"), encoding="utf-8-sig"))
        if r["package"] == PKG]
rows.sort(key=lambda r: int(r["id"]))
seq = []
for r in rows:
    ex = Image.open(os.path.join(SRC, r["file"]))._getexif()
    t = datetime.strptime(ex.get(36867) or ex.get(306), "%Y:%m:%d %H:%M:%S")
    seq.append({"id": int(r["id"]), "file": r["file"], "label": r["label"], "t": t})

def usable(p):
    return p["label"] not in ("라벨", "삭제 요망")

# 1차: 15초 분할
groups = [[seq[0]]]
for a, b in zip(seq, seq[1:]):
    if (b["t"] - a["t"]).total_seconds() >= SPLIT_GAP:
        groups.append([])
    groups[-1].append(b)

# 2차: 실사용 5의 배수(10·15…) 그룹은 내부 최대 간격에서 세분
final = []
for g in groups:
    n = sum(1 for p in g if usable(p))
    if n > 5 and n % 5 == 0:
        k = n // 5
        gaps = sorted(range(1, len(g)), key=lambda i: (g[i]["t"] - g[i - 1]["t"]).total_seconds(), reverse=True)
        cuts = sorted(gaps[:k - 1])
        parts, prev = [], 0
        for c in cuts + [len(g)]:
            parts.append(g[prev:c]); prev = c
        if all(sum(1 for p in part if usable(p)) == 5 for part in parts):
            final.extend(parts); continue
    final.append(g)

# ── 수동 보정 (10-17 사용자 검수) ──
FORCE_MERGE = [(47, 49),   # 부품9+10은 같은 부품 (9의 사진은 같은 부위를 뒤집어 찍은 것, #48은 중복이라 삭제 처리)
               (98, 99),   # 부품19+20 (10-17 사용자: #100은 #99의 뒤집은 중복 → 삭제)
               (112, 114), # 부품22+23 (10-17 사용자: #115는 #114의 뒤집은 중복 → 삭제)
               # 10-17 사용자: 남은 조각들은 인접 번호끼리 병합 (전부 실사용 합 5장 확인, 67+68·52+53은 육안 검증)
               (231, 233), (271, 272), (300, 302), (327, 329), (338, 339), (379, 380)]
USER_OK_MAX_ID = 188       # 부품 35까지 사용자 검수 완료(10-17) → 확정
USER_OK_PARTS = {"40", "41", "42",   # 개별 확정(10-17): 연속 촬영이라 경계만 짧았음, 묶음은 맞음
                 "47", "48", "51", "56",   # 단독 샘플 확정(10-17)
                 "44+45", "52+53", "58+59", "64+65", "67+68", "75+76"}  # 병합 확정(10-17)
HOLD_IDS = {194}   # 보류(10-17): 다른 샘플 소속은 아니지만 팀 상의 전 사용 금지 — 부품으로 세지 않고 시험셋 제외
DUP_EXCLUDE = {"19+20": "제외(중복 — 부품47과 동일 부품, 47 유지)"}   # 10-17 확인: 용락 구멍·자국 일치
names = [str(n) for n in range(1, len(final) + 1)]
for a_id, b_id in FORCE_MERGE:
    ia = next(i for i, g in enumerate(final) if any(p["id"] == a_id for p in g))
    ib = next(i for i, g in enumerate(final) if any(p["id"] == b_id for p in g))
    ia, ib = min(ia, ib), max(ia, ib)
    merged_g = []
    for g in final[ia:ib + 1]:
        merged_g.extend(g)
    names[ia] = "+".join(names[ia:ib + 1])
    final[ia] = merged_g
    del final[ia + 1:ib + 1]
    del names[ia + 1:ib + 1]

# 판정 + 표
out = os.path.join(ROOT, "part_groups.csv")
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["part_no", "판정", "사유", "실사용_장수", "사진_id(전체)", "실사용_id", "라벨요약",
                "시작시각", "내부최대간격_s", "앞경계_s", "뒤경계_s"])
    n_sure = 0
    for i, g in enumerate(final, 1):
        us = [p for p in g if usable(p)]
        internal = max(((g[j]["t"] - g[j - 1]["t"]).total_seconds() for j in range(1, len(g))), default=0)
        prev_gap = (g[0]["t"] - final[i - 2][-1]["t"]).total_seconds() if i > 1 else 9999
        next_gap = (final[i][0]["t"] - g[-1]["t"]).total_seconds() if i < len(final) else 9999
        reasons = []
        if len(us) != 5:
            reasons.append("실사용 %d장" % len(us))
        if internal > TIGHT_GAP:
            reasons.append("내부 간격 %.0fs" % internal)
        if min(prev_gap, next_gap) < SPLIT_GAP:
            reasons.append("경계 %.0fs" % min(prev_gap, next_gap))
        verdict = "확정" if not reasons else "확인 필요"
        if all(p["id"] <= USER_OK_MAX_ID for p in g) or names[i - 1] in USER_OK_PARTS:
            verdict = "확정(검수)"            # 10-17 사용자 육안 검수 완료 구간
        if all(p["id"] in HOLD_IDS for p in g):
            verdict = "보류(팀 상의)"          # 부품 아님 · 시험셋 제외
        if names[i - 1] in DUP_EXCLUDE:
            verdict = DUP_EXCLUDE[names[i - 1]]
        n_sure += verdict.startswith("확정")
        lab = ", ".join("%s %d" % kv for kv in Counter(p["label"] for p in us).most_common())
        w.writerow([names[i - 1], verdict, "; ".join(reasons), len(us),
                    " ".join(str(p["id"]) for p in g), " ".join(str(p["id"]) for p in us), lab,
                    g[0]["t"].strftime("%H:%M:%S"), "%.0f" % internal,
                    "%.0f" % prev_gap if prev_gap < 9999 else "-", "%.0f" % next_gap if next_gap < 9999 else "-"])
print("그룹(부품) 수:", len(final), "| 확정:", n_sure, "| 확인 필요:", len(final) - n_sure)
print("저장:", out)
