# -*- coding: utf-8 -*-
"""그룹표 확정 후 촬영 규약 검증 4종 (7차 11-03 방식, 읽기 전용).

  python grouping_verify.py <차수 폴더> <라벨 CSV>
  예: python grouping_verify.py C:/data/field_20261111 labels_final_1111_1494.csv

덮임  그룹표가 라벨 CSV 의 모든 사진을 정확히 한 번씩 담는가
Q1    5장이 아닌 부품 (낱장 행은 따로 센다)
Q2    태그 메모 다음 비드가 정상인 곳
Q3    태그:결함 대응 — 태그 하나에 결함 둘, 태그 없는 결함
Q4    실사용 장수 = 그룹표 실사용 합 (= 5장 부품 × 5 + 나머지)

Q2·Q3 는 그룹 구성이 아니라 라벨 쪽 관찰이다. 재검 정정·모델 라벨 프리필을 거친 차수는 태그 없는 결함이
생기는 것이 정상이다(9차 sw 26건 · 11차 sw 13건).
"""
import csv
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
ROOT, LABELS = sys.argv[1], sys.argv[2]
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")
DEFECT = ("기공", "크레이터 크랙", "용락", "과볼록")
SKIP = ("삭제 요망", "비드가 아닌 것")

rows = list(csv.DictReader(open(os.path.join(ROOT, LABELS), encoding="utf-8-sig")))
groups = list(csv.DictReader(open(os.path.join(ROOT, "part_groups.csv"), encoding="utf-8-sig")))
for pkg in sorted({r["package"] for r in rows}):
    sub = sorted((r for r in rows if r["package"] == pkg), key=lambda r: r["file"])
    lab = {int(r["id"]): r["label"] for r in sub}
    gs = [g for g in groups if g["package"] == pkg]
    loose = [g for g in gs if "낱장" in g["판정"]]
    parts = [g for g in gs if int(g["실사용_장수"]) > 0 and g not in loose]
    seen = Counter(int(x) for g in gs for x in g["사진_id(전체)"].split())
    miss = set(lab) - set(seen)
    dup = [i for i, c in seen.items() if c > 1]
    use_ids = [int(x) for g in gs for x in g["실사용_id"].split()]
    assert all(lab[i] not in NOT_USABLE for i in use_ids)
    n_use = sum(1 for v in lab.values() if v not in NOT_USABLE)
    not5 = [(g["part_no"], g["실사용_장수"]) for g in parts if g["실사용_장수"] != "5"]
    seq = [lab[int(r["id"])] for r in sub]   # 촬영 순서(파일명순)
    ids = [int(r["id"]) for r in sub]
    tag_then_normal, tag_two_defects, defect_no_tag = [], [], []
    for k, v in enumerate(seq):
        if v == "라벨":
            beads = [(ids[j], seq[j]) for j in range(k + 1, min(k + 4, len(seq))) if seq[j] not in SKIP]
            if beads and beads[0][1] == "정상":
                tag_then_normal.append(ids[k])
            if len(beads) >= 2 and beads[0][1] in DEFECT and beads[1][1] in DEFECT:
                tag_two_defects.append(ids[k])
        elif v in DEFECT:
            prev = next((seq[j] for j in range(k - 1, -1, -1) if seq[j] not in SKIP), None)
            if prev != "라벨":
                defect_no_tag.append(ids[k])
    expect = sum(int(g["실사용_장수"]) for g in parts) + len(loose)
    print(f"\n== {pkg}: 그룹표 {len(gs)}행 · 부품 {len(parts)} · 낱장 {len(loose)} · 판정 {dict(Counter(g['판정'] for g in gs))}")
    print(f"   덮임: 빠진 사진 {len(miss)} · 중복 {len(dup)}")
    print(f"   Q1 5장 아닌 부품: {not5 or 0}")
    print(f"   Q2 태그 다음 정상: {len(tag_then_normal)} {tag_then_normal[:12]}")
    print(f"   Q3 태그 {seq.count('라벨')} : 결함 {sum(v in DEFECT for v in seq)} · 태그 하나에 결함 둘 "
          f"{len(tag_two_defects)} {tag_two_defects[:8]} · 태그 없는 결함 {len(defect_no_tag)} {defect_no_tag[:12]}")
    print(f"   Q4 실사용 {n_use} = 그룹표 실사용 {len(use_ids)} = 부품 합 {expect} "
          f"→ {'정합' if n_use == len(use_ids) == expect else '불일치'}")
