# -*- coding: utf-8 -*-
"""6차 수집(10-29) — 시각 기반 부품 그룹표 생성 1차 패스 (1부품=5비드 판). 5차 part_grouping_1027.py 와 같은 방법.

6차 고유 사항:
- 아이폰(김대호 촬영) = EXIF 시각. 번호가 9999→0001 로 순환했으므로 id 가 아니라 시각으로 정렬한다(829~918 = IMG_9910~9999 가 먼저).
  IMG_0416·0417 은 EXIF 가 없어(팀장 확인: 비드 아님) 앞 id 시각 +1초로 채운다.
- 갤럭시(김광수) = 파일명 시각(누락분 39장 합친 v2 패키지, 790장). 폐기장 = 낱장.
- 수동 보정(FORCE_*·USER_OK): 10-30 팀장 검수 전량 반영(아이폰·갤럭시). 확인 필요 0 → 그룹표 확정.

산출: C:/data/field_20261029/part_groups.csv
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime, timedelta

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:/data/field_20261029"
SPLIT_GAP = 15
TIGHT_GAP = 10
# 갤럭시(광수)는 촬영 간격이 길어 15s 로는 조각난다(10-30 실측: 601장 → 15s 5장그룹 80/조각 80, 20s 101/35, 25s 93/28) → 20s
GAP_BY_PKG = {"labeling_galaxy25_gs_1029v2": 20}

# (패키지, 폐기장 여부, 분할 풀 후보 여부, part_no 접두사, 판정 접미사)
SOURCES = [
    ("labeling_iphone13_dh_1029",    False, True,  "iphone6", ""),
    ("labeling_galaxy25_gs_1029v2",  False, True,  "galaxy6", ""),
    ("labeling_폐기장_1029",          True,  False, "pegi6",   ""),
]
ORIG_DIRS = ("Iphone13_dh", "Galaxy_25_gs", "폐기장")
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")

TRAIN_ONLY = {}
FORCE_MERGE = {"labeling_iphone13_dh_1029": [   # 10-30 팀장 검수 — 인접 조각 합=5 검산 완료
    (404, 407),   # 79+80
    (557, 560),   # 104+105
    (665, 668),   # 124+125
], "labeling_galaxy25_gs_1029v2": [   # 10-30 팀장 검수 1차분(1~100번)·2차분(101번~) — 인접 조각 합=5 검산 완료
    (60, 62),     # 11+12
    (147, 149),   # 26+27
    (212, 217),   # 37+38+39 (38 = 구분자 #216 한 장)
    (282, 285),   # 50+51 (팀장 메모 '51, 52'는 오기 — 10-30 확인)
    (341, 344),   # 60+61
    (440, 444),   # 76+77
    (541, 543),   # 92+93
    (579, 582),   # 99+100
    (628, 631),   # 107+108
    (642, 645),   # 110+111
    (649, 652),   # 112+113
    (697, 700),   # 120+121
    (704, 707),   # 122+123
    (718, 722),   # 125+126
    (726, 729),   # 127+128
    (741, 744),   # 130+131
]}
FORCE_SPLIT = {}
USER_OK = {"labeling_iphone13_dh_1029": {   # 10-30 팀장 검수 — 6장 그룹 3개는 중복 컷 한 장을 삭제 요망(#383·#390·#441, 선명한 쪽 보존)
    "75", "77", "85", "79+80", "104+105", "124+125",
}, "labeling_galaxy25_gs_1029v2": {   # 10-30 팀장 검수 1차분(1~100번) 그대로 확인 14 + 병합 8 · 2차분(101번~) 그대로 확인 6 + 병합 8
    "7", "10", "16", "36", "55", "56", "57", "59", "62", "75", "78", "86", "87", "94",   # 7: #37→라벨 · 56: #318→라벨 · 87: #511→기공 (라벨 정정으로 실사용 5)
    "11+12", "26+27", "37+38+39", "50+51", "60+61", "76+77", "92+93", "99+100",
    "106", "109", "114", "119", "129", "132",
    "107+108", "110+111", "112+113", "120+121", "122+123", "125+126", "127+128", "130+131",
}}


def phototime(fname):
    if fname.startswith("2026"):
        return datetime.strptime(os.path.splitext(fname)[0][:15], "%Y%m%d_%H%M%S")
    ex = Image.open(FILE_INDEX[fname])._getexif() or {}
    v = ex.get(36867) or ex.get(306)
    return datetime.strptime(v, "%Y:%m:%d %H:%M:%S") if v else None   # EXIF 없음 → 호출부에서 앞 id +1초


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


all_rows = list(csv.DictReader(open(os.path.join(ROOT, "merged_labels.csv"), encoding="utf-8-sig")))
out = os.path.join(ROOT, "part_groups.csv")
f = open(out, "w", encoding="utf-8-sig", newline="")
w = csv.writer(f)
w.writerow(["package", "origin", "분할풀", "part_no", "판정", "사유", "실사용_장수",
            "사진_id(전체)", "실사용_id", "라벨요약", "시작시각", "내부최대간격_s", "앞경계_s", "뒤경계_s"])

for pkg, is_scrap, in_pool, code, suffix in SOURCES:
    rows = sorted((r for r in all_rows if r["package"] == pkg), key=lambda r: int(r["id"]))
    seq = [{"id": int(r["id"]), "file": r["file"], "label": r["label"],
            "t": phototime(r["file"])} for r in rows]
    for i, p in enumerate(seq):   # EXIF 없는 컷(IMG_0416·0417): 바로 앞 id 시각 +1초
        if p["t"] is None:
            p["t"] = seq[i - 1]["t"] + timedelta(seconds=1)
            print("  EXIF 없음 %s → %s (앞 컷 +1s)" % (p["file"], p["t"].strftime("%H:%M:%S")))
    seq.sort(key=lambda p: (p["t"], p["id"]))
    bad = sum(1 for a, b in zip(seq, seq[1:]) if b["t"] < a["t"])
    if bad:
        print(f"⚠️ {pkg}: 시각 역전 {bad}곳")

    if is_scrap:
        for p in seq:
            u = usable(p)
            w.writerow([pkg, "폐기장", "학습 고정", f"{code}-{p['id']}",
                        "낱장" if u else f"제외({p['label']})", "", int(u),
                        p["id"], p["id"] if u else "", p["label"],
                        p["t"].strftime("%H:%M:%S"), 0, "-", "-"])
        continue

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
                    and names[i - 1].isdigit()):   # 수동 절단 산물(a/b/c)은 가그룹 — 구조 확정 제외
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
