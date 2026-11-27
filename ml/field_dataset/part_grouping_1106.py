# -*- coding: utf-8 -*-
"""9차 수집(11-06) — 시각 기반 부품 그룹표 생성 1차 패스 (1부품=5비드 판). 8차 part_grouping_1103.py 와 같은 방법.

9차 고유 사항:
- 기기 3대(갤럭시 S25 = RH · 아이폰 13 dh = RH · 13 Pro sw = LH). 공정(RH/LH)이 폴더·패키지명에 처음 들어갔고
  갤럭시가 RH 를 찍은 첫 차수다 → side 는 기기가 아니라 패키지명으로 정한다(분할 스크립트 몫).
- 세 패키지 모두 번호 순환이 없다(갤럭시는 시각 파일명) → 파일명순 = 촬영순. 정렬은 파일명으로 하고,
  간격 계산만 EXIF 시각을 쓴다. 시각 역전이 있으면 보고만 한다.
- 라벨 CSV = labels_final_1106_1872_v2.csv (11-11 LH 재검 정정 90건 반영본). package 값에 labeling_ 접두사가
  없다(merge_labels_1106.py 가 뗀다 — 8차까지는 붙어 있었다).
- 분할 간격은 패키지별 실측 스캔(11-12)으로 정했다 — GAP_BY_PKG 주석. sw 는 7·8차의 12s 가 맞지 않는다.
- dh IMG_2762.JPG 는 EXIF 가 없다(휴대폰에서 자른 태그 메모를 변환한 사진) → 앞 컷 +1초.
- 폐기장 촬영분 없음.
- 수동 보정(FORCE_*·USER_OK): 11-12 팀장 검수 전량 반영 → 확인 필요 0, 295부품 전부 5장.

산출: C:/data/field_20261106/part_groups.csv
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime, timedelta

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:/data/field_20261106"
LABELS_CSV = "labels_final_1106_1872_v2.csv"
SPLIT_GAP = 15
TIGHT_GAP = 10
# 패키지별 분할 간격 — 11-12 실측 스캔(간격 → 5장 그룹/조각/덩어리 수):
#   dh 870장(174부품 예상): 15s 168/8/1 · 18s 171/2/1 · 20s 169/1/2 → 18s
#   sw 500장(100부품 예상): 12s 85/31/0 · 15s 90/20/0 · 18s 94/9/1 · 20s 94/5/2 · 25s 90/2/2 → 20s
#   갤럭시 105장(21부품 예상): 12s 15/12/0 · 15s 19/4/0 · 18s 17/2/1 · 20s 17/0/1 → 15s(기본값)
GAP_BY_PKG = {"iphone13_RH_dh_1106": 18, "iphone13pro_LH_sw_1106": 20}

# (패키지, 폐기장 여부, 분할 풀 후보 여부, part_no 접두사, 판정 접미사)
SOURCES = [
    ("galaxy25_RH_gs_1106",    False, True, "galaxy9",   ""),
    ("iphone13_RH_dh_1106",    False, True, "iphone9dh", ""),
    ("iphone13pro_LH_sw_1106", False, True, "iphone9sw", ""),
]
ORIG_DIRS = ("Galaxy_25_RH_gs", "iphone13_RH_dh", "iphone13pro_LH_sw")
_n_files = sum(len(os.listdir(os.path.join(ROOT, d))) for d in ORIG_DIRS)
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
assert len(FILE_INDEX) == _n_files, "파일명 충돌 — 폴더 간 대역 확인"
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")

TRAIN_ONLY = {}
FORCE_MERGE = {"galaxy25_RH_gs_1106": [   # 11-12 팀장 검수 — 인접 조각 합=5 검산 완료
    (24, 25),     # 4+5 (3+2)
    (62, 63),     # 11+12 (2+3)
], "iphone13_RH_dh_1106": [
    (937, 938),   # 144+145 (1+4, 사이 40s)
], "iphone13pro_LH_sw_1106": [
    (111, 112),   # 18+19 (2+3, 사이 111s — 팀장 확인)
    (204, 205),   # 34+35 (2+3)
    (346, 347),   # 57b+58 (4+1 — 과볼록 비드가 21s 뒤에 찍힘)
]}
FORCE_SPLIT = {"iphone13_RH_dh_1106": [   # 11-12 팀장 검수 — 경계 지정(각 부분 비드 5장 검산)
    (1122,),      # 172: 1117-1122 | 1123-1132
], "iphone13pro_LH_sw_1106": [
    (342,),       # 57: 337-342 | 343-346(→ 58 과 병합해 343-348)
    (481,),       # 83: 477-481 | 482-487
]}
USER_OK = {"galaxy25_RH_gs_1106": {"3", "10", "4+5", "11+12"},   # 11-12 팀장 검수
           "iphone13_RH_dh_1106": {"144+145", "172a", "172b"},
           "iphone13pro_LH_sw_1106": {"17", "56", "59", "82", "18+19", "34+35",
                                      "57a", "57b+58", "83a", "83b"}}


def phototime(fname):
    ex = Image.open(FILE_INDEX[fname])._getexif() or {}
    v = ex.get(36867) or ex.get(306)
    return datetime.strptime(v, "%Y:%m:%d %H:%M:%S") if v else None   # EXIF 없음 → 호출부에서 앞 컷 +1초


def usable(p):
    return p["label"] not in NOT_USABLE


def group_line(line, no_subdiv=frozenset(), split_gap=SPLIT_GAP):
    if not line:
        return []
    groups = [[line[0]]]
    for a, b in zip(line, line[1:]):
        if (b["t"] - a["t"]).total_seconds() >= split_gap:
            groups.append([])
        groups[-1].append(b)
    final = []
    for g in groups:
        n = sum(1 for p in g if usable(p))
        if n > 5 and n % 5 == 0 and not any(p["id"] in no_subdiv for p in g):
            k = n // 5
            gaps = sorted(range(1, len(g)),
                          key=lambda i: (g[i]["t"] - g[i - 1]["t"]).total_seconds(), reverse=True)
            cuts = sorted(gaps[:k - 1])
            parts, prev = [], 0
            for c in cuts + [len(g)]:
                parts.append(g[prev:c]); prev = c
            if all(sum(1 for p in part if usable(p)) == 5 for part in parts):
                final.extend(parts); continue
        final.append(g)
    return final


all_rows = list(csv.DictReader(open(os.path.join(ROOT, LABELS_CSV), encoding="utf-8-sig")))
out = os.path.join(ROOT, "part_groups.csv")
f = open(out, "w", encoding="utf-8-sig", newline="")
w = csv.writer(f)
w.writerow(["package", "origin", "분할풀", "part_no", "판정", "사유", "실사용_장수",
            "사진_id(전체)", "실사용_id", "라벨요약", "시작시각", "내부최대간격_s", "앞경계_s", "뒤경계_s"])

for pkg, is_scrap, in_pool, code, suffix in SOURCES:
    rows = sorted((r for r in all_rows if r["package"] == pkg), key=lambda r: r["file"])
    seq = [{"id": int(r["id"]), "file": r["file"], "label": r["label"],
            "t": phototime(r["file"])} for r in rows]
    for i, p in enumerate(seq):
        if p["t"] is None:
            p["t"] = seq[i - 1]["t"] + timedelta(seconds=1)
            print("  EXIF 없음 %s → %s (앞 컷 +1s)" % (p["file"], p["t"].strftime("%H:%M:%S")))
    bad = sum(1 for a, b in zip(seq, seq[1:]) if b["t"] < a["t"])
    if bad:
        print(f"⚠️ {pkg}: 파일명순 대비 시각 역전 {bad}곳 (정렬은 파일명 유지)")

    split_ids = frozenset(i for cuts in FORCE_SPLIT.get(pkg, []) for i in cuts)
    gap = GAP_BY_PKG.get(pkg, SPLIT_GAP)
    final = group_line(seq, no_subdiv=split_ids, split_gap=gap)
    names = [str(n) for n in range(1, len(final) + 1)]
    for cuts in FORCE_SPLIT.get(pkg, []):   # 수동 절단 — 번호는 base+a/b/c
        gi = next(i for i, g in enumerate(final) if any(p["id"] == cuts[0] for p in g))
        g = final[gi]
        parts, prev = [], 0
        for c in sorted(cuts):
            k = next(j for j, p in enumerate(g) if p["id"] == c) + 1
            parts.append(g[prev:k]); prev = k
        parts.append(g[prev:])
        base = names[gi]
        final[gi:gi + 1] = parts
        names[gi:gi + 1] = [base + chr(ord("a") + j) for j in range(len(parts))]
    for a_id, b_id in FORCE_MERGE.get(pkg, []):
        ia = next(i for i, g in enumerate(final) if any(p["id"] == a_id for p in g))
        ib = next(i for i, g in enumerate(final) if any(p["id"] == b_id for p in g))
        ia, ib = min(ia, ib), max(ia, ib)
        mg = [p for g in final[ia:ib + 1] for p in g]
        names[ia] = "+".join(names[ia:ib + 1])
        final[ia] = mg
        del final[ia + 1:ib + 1]; del names[ia + 1:ib + 1]
    ok_names = USER_OK.get(pkg, set())
    n_sure = n_grp = 0
    sizes = Counter()
    # 구조 확정 1패스: 양옆이 5장이면 경계 오류가 불가능 (10-23 도입, 1부품=5비드 관행 전제)
    use_counts = [sum(1 for p in g if usable(p)) for g in final]
    def neighbor5(idx):
        prv = next((use_counts[j] for j in range(idx - 1, -1, -1) if use_counts[j] > 0), 5)
        nxt = next((use_counts[j] for j in range(idx + 1, len(final)) if use_counts[j] > 0), 5)
        return prv == 5 and nxt == 5
    for i, g in enumerate(final, 1):
        us = [p for p in g if usable(p)]
        internal = max(((g[j]["t"] - g[j - 1]["t"]).total_seconds() for j in range(1, len(g))), default=0)
        prev_gap = (g[0]["t"] - final[i - 2][-1]["t"]).total_seconds() if i > 1 else 9999
        next_gap = (final[i][0]["t"] - g[-1]["t"]).total_seconds() if i < len(final) else 9999
        if not us:
            verdict, reasons = "구분자/제외", []
        else:
            reasons = []
            if len(us) != 5:
                reasons.append("실사용 %d장" % len(us))
            if internal > TIGHT_GAP:
                reasons.append("내부 간격 %.0fs" % internal)
            if min(prev_gap, next_gap) < gap:
                reasons.append("경계 %.0fs" % min(prev_gap, next_gap))
            verdict = "확정" if not reasons else "확인 필요"
            if (verdict == "확인 필요" and len(us) == 5 and neighbor5(i - 1)
                    and names[i - 1].isdigit()):
                verdict = "확정(구조)"   # 양옆 5장 → 경계 오류 불가
            if names[i - 1] in ok_names:
                verdict = "확정(검수)"
            if names[i - 1] in TRAIN_ONLY.get(pkg, set()):
                verdict = "확정(검수·학습 고정)"
            verdict += suffix
            n_grp += 1
            n_sure += verdict.startswith("확정")
            sizes[len(us)] += 1
        lab = ", ".join("%s %d" % kv for kv in Counter(p["label"] for p in us).most_common())
        pool = "학습 고정" if (not in_pool or names[i - 1] in TRAIN_ONLY.get(pkg, set())) else "분할 풀"
        w.writerow([pkg, "라인", pool, f"{code}-{names[i-1]}",
                    verdict, " · ".join(reasons), len(us),
                    " ".join(str(p["id"]) for p in g), " ".join(str(p["id"]) for p in us),
                    lab, g[0]["t"].strftime("%H:%M:%S"), round(internal),
                    "-" if prev_gap == 9999 else round(prev_gap),
                    "-" if next_gap == 9999 else round(next_gap)])
    print(f"{pkg}: 그룹 {n_grp} (확정 {n_sure} · 확인 필요 {n_grp - n_sure}) · 실사용 크기 분포 {dict(sorted(sizes.items()))}")

f.close()
print("산출:", out)
