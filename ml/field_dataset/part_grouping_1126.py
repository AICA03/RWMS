# -*- coding: utf-8 -*-
"""13차 수집(11-26) — 시각 기반 부품 그룹표 생성 1차 패스 (1부품=5비드 판). 12차 part_grouping_1124.py 와 같은 방법.

13차 고유 사항:
- 기기 1대(아이폰 13 Pro sw = RH) · 600장 중 599장(#272 는 라벨러가 지움). 라벨 CSV = labels_final_1126_599.csv(11-27 merge_labels_1126.py).
- **번호가 촬영 중 9999 → 0001 로 순환했다**(IMG_9801~9999 가 먼저 찍은 199장 · 그 뒤 IMG_0001~0401). 파일명순이 촬영순이 아니므로
  **정렬을 EXIF 촬영 시각으로 한다**(같은 초 안은 9801~9999 → 0001~0401 순 · 파일명 보조). 팀장 메모(노션 11/27 🏷️): "#1 은 #597~600 과 한 그룹".
- 분할 간격 = 11-27 실측 스캔(grouping_gap_scan.py · 파일명순 기준): 15s 77/4/3 · 18~20s 78/2/3 · 25s 69/0/5 → **20s**(12차 sw 와 같음).
- 사람이 적은 메모 0건 → 메모 지시 없음.
- **11-27 14:1x 팀장 검수 "그대로 확정"**(Orca 탭 「13차 부품 그룹 검수」 · 확인해 달라고 올린 17부품 = 번호 순환 접점 29 · 내부 간격 10s 초과 27 · 44 · 45 · 80 ·
  자동 분할 경계 15s 미만 9 · 10 · 30 · 31 · 56 · 57 · 60 · 61 · 83 · 84 · 85 · 86) → 수동 보정 없음 · USER_OK 에 17부품을 적어 '확정(검수)'로 표기.
  1차 패스 = 86부품 전부 5장 · 확인 필요 0 · 검증 4종(grouping_verify.py) 정합.

산출: C:/data/field_20261126/part_groups.csv (깃 사본 = ml/field_dataset/field_20261126/part_groups.csv)
"""
import csv
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:/data/field_20261126"
LABELS_CSV = "labels_final_1126_599.csv"
SPLIT_GAP = 20
TIGHT_GAP = 10
GAP_BY_PKG = {"iphone13pro_RH_sw_1126": 20}

# (패키지, 폐기장 여부, 분할 풀 후보 여부, part_no 접두사, 판정 접미사)
SOURCES = [
    ("iphone13pro_RH_sw_1126", False, True, "iphone13sw", ""),
]
ORIG_DIRS = ("iphone13pro_RH_sw",)
_n_files = sum(len(os.listdir(os.path.join(ROOT, d))) for d in ORIG_DIRS)
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
assert len(FILE_INDEX) == _n_files, "파일명 충돌 — 폴더 간 대역 확인"
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")

TRAIN_ONLY = {}
FORCE_MERGE = {}
FORCE_SPLIT = {}
USER_OK = {"iphone13pro_RH_sw_1126": {"9", "10", "27", "29", "30", "31", "44", "45", "56", "57", "60", "61", "80", "83", "84", "85", "86"}}   # 11-27 팀장 검수 "그대로 확정"
LOOSE_TRAIN = {}


def phototime(fname):
    ex = Image.open(FILE_INDEX[fname])._getexif() or {}
    v = ex.get(36867) or ex.get(306)
    return datetime.strptime(v, "%Y:%m:%d %H:%M:%S") if v else None   # EXIF 없음 → 호출부에서 앞 컷 +1초


def shoot_order(fname):
    """번호 순환 보정 — IMG_9801~9999(먼저) → IMG_0001~0401(나중). 같은 초 안의 보조 정렬 키."""
    n = int(re.search(r"(\d+)", fname).group(1))
    return (0 if n >= 9801 else 1, n)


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
    rows = [r for r in all_rows if r["package"] == pkg]
    seq = [{"id": int(r["id"]), "file": r["file"], "label": r["label"],
            "t": phototime(r["file"])} for r in rows]
    no_exif = [p for p in seq if p["t"] is None]
    assert not no_exif, "EXIF 없는 사진 %s — 시각 정렬 전에 처리" % [p["file"] for p in no_exif]
    seq.sort(key=lambda p: (p["t"], shoot_order(p["file"])))   # 촬영 시각 순(번호 순환 보정)
    loose = [p for p in seq if p["id"] in LOOSE_TRAIN.get(pkg, set())]
    seq = [p for p in seq if p["id"] not in LOOSE_TRAIN.get(pkg, set())]
    by_name = sorted(seq, key=lambda p: shoot_order(p["file"]))
    moved = sum(1 for a, b in zip(seq, by_name) if a["id"] != b["id"])
    print(f"{pkg}: {len(seq)}장 · 촬영 {seq[0]['t'].strftime('%H:%M:%S')}~{seq[-1]['t'].strftime('%H:%M:%S')} · 순환 보정 번호순과 다른 자리 {moved}")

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
