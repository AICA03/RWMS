# -*- coding: utf-8 -*-
"""12차 수집(11-24) — 시각 기반 부품 그룹표 생성 1차 패스 (1부품=5비드 판). 11차 part_grouping_1111.py 와 같은 방법.

12차 고유 사항:
- 기기 2대(아이폰 13 dh = RH · 13 Pro sw = LH), 갤럭시·폐기장 촬영분 없음. 번호 순환이 없어 파일명순 = 촬영순.
  정렬은 파일명으로 하고, 간격 계산만 EXIF 시각을 쓴다(EXIF 없음 0 · 시각 역전 0 — 11-25 스캔).
- 라벨 CSV = labels_final_1124_2187.csv (11-25 merge_labels_1124.py — 실험 ② 학습셋과 같은 병합 규칙 · 매니페스트 대조 일치).
- 분할 간격은 패키지별 실측 스캔(11-25)으로 정했다 — GAP_BY_PKG 주석.
- 사람이 적은 메모 0건 → 메모 지시(낱장 학습 고정 등) 없음.
- 수동 보정(FORCE_*·USER_OK): 11-25 팀장 검수 전량 반영(sw 병합 4 · 그대로 확인 1) → 확인 필요 0, dh 200 + sw 124 = 324부품 전부 5장.

산출: C:/data/field_20261124/part_groups.csv
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime, timedelta

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:/data/field_20261124"
LABELS_CSV = "labels_final_1124_2187.csv"
SPLIT_GAP = 15
TIGHT_GAP = 10
# 패키지별 분할 간격 — 11-25 실측 스캔(grouping_gap_scan.py · 간격 → 5장 그룹/조각/덩어리 수):
#   dh 1,000장(200부품 예상): 10s 198/4/0 · 12~20s 200/0/0 · 25s 193/0/1 → 15s(기본값)
#   sw 620장(124부품 예상): 12s 115/20/0 · 15s 119/11/0 · 18~20s 120/9/0 · 25s 117/5/2 → 20s
GAP_BY_PKG = {"iphone13pro_LH_sw_1124": 20}

# (패키지, 폐기장 여부, 분할 풀 후보 여부, part_no 접두사, 판정 접미사)
SOURCES = [
    ("iphone13_RH_dh_1124",    False, True, "iphone12dh", ""),
    ("iphone13pro_LH_sw_1124", False, True, "iphone12sw", ""),
]
ORIG_DIRS = ("iphone13_RH_dh", "iphone13pro_LH_sw")
_n_files = sum(len(os.listdir(os.path.join(ROOT, d))) for d in ORIG_DIRS)
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
assert len(FILE_INDEX) == _n_files, "파일명 충돌 — 폴더 간 대역 확인"
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")

TRAIN_ONLY = {}
FORCE_MERGE = {"iphone13pro_LH_sw_1124": [   # 11-25 팀장 검수 — 인접 조각 합=5 · 비드 다섯 자리 순서 사진 확인
    (1, 3),       # 1+2+3 (1+1+3, 사이 76s · 22s — 그날 첫 부품)
    (153, 155),   # 27+28 (1+4, 사이 34s — 태그 #154 뒤)
    (172, 174),   # 31+32 (2+3, 사이 31s — 태그 #174 뒤)
    (361, 362),   # 60+61 (1+4, 사이 22s)
]}
FORCE_SPLIT = {}
USER_OK = {"iphone13pro_LH_sw_1124": {"1+2+3", "27+28", "31+32", "60+61", "59"}}   # 11-25 팀장 검수
LOOSE_TRAIN = {}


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
    loose = [p for p in seq if p["id"] in LOOSE_TRAIN.get(pkg, set())]
    seq = [p for p in seq if p["id"] not in LOOSE_TRAIN.get(pkg, set())]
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
    for p in loose:   # 폐기장 낱장과 같은 표기 — 사진 1장이 샘플 1개
        w.writerow([pkg, "라인", "학습 고정", f"{code}-loose{p['id']}", "낱장(메모: train셋으로)", "", 1,
                    p["id"], p["id"], p["label"], p["t"].strftime("%H:%M:%S"), 0, "-", "-"])
    print(f"{pkg}: 그룹 {n_grp} (확정 {n_sure} · 확인 필요 {n_grp - n_sure}) · 실사용 크기 분포 {dict(sorted(sizes.items()))} · 낱장 {len(loose)}")

f.close()
print("산출:", out)
