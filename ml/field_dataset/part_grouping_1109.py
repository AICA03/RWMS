# -*- coding: utf-8 -*-
"""10차 수집(11-09) — 시각 기반 부품 그룹표 생성 1차 패스 (1부품=5비드 판). 9차 part_grouping_1106.py 와 같은 방법.

10차 고유 사항:
- 기기 3대(아이폰 13 dh = RH · 13 Pro sw = LH · 갤럭시 S25 = LH). 갤럭시는 9차 RH 에서 LH 로 돌아왔다
  → side 는 패키지명으로 정한다(분할 스크립트 몫).
- 세 패키지 모두 번호 순환이 없다(갤럭시는 시각 파일명) → 파일명순 = 촬영순. 정렬은 파일명으로 하고,
  간격 계산만 EXIF 시각을 쓴다. 시각 역전이 있으면 보고만 한다.
- 라벨 CSV = labels_final_1109_1526.csv (11-11 합본). package 값에 labeling_ 접두사가 없다(9차와 같다).
- 분할 간격은 패키지별 실측 스캔(11-12)으로 정했다 — GAP_BY_PKG 주석.
- dh 실사용 814장은 5의 배수가 아니다 → 5장이 안 되는 부품이 반드시 남는다(검수 대상).
- 갤럭시 '삭제 요망' 58장(대부분 "기타" 태그 메모)은 실사용에서 빠진다. "기타" 태그 다음 비드의 라벨 처리는
  팀장 결정 대기 — 그룹 구성에는 영향이 없고 라벨요약 열만 바뀐다.
- 폐기장 촬영분 없음.
- 수동 보정(FORCE_*·USER_OK·TRAIN_ONLY): 11-12 팀장 검수 전량 반영 → 확인 필요 0, 230부품 중 229가 5장.
  dh 1번은 3번 자리 비드가 현장 삭제(IMG_3824)돼 4장뿐 → 팀장 결정: 완전한 그룹이 아니므로 학습셋 고정.

산출: C:/data/field_20261109/part_groups.csv
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime, timedelta

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:/data/field_20261109"
LABELS_CSV = "labels_final_1109_1526.csv"
SPLIT_GAP = 15
TIGHT_GAP = 10
# 패키지별 분할 간격 — 11-12 실측 스캔(간격 → 5장 그룹/조각/덩어리 수):
#   dh 814장: 10~18s 161/3/0 · 20s 153/3/2 → 15s(기본값)
#   sw 145장(29부품 예상): 12s 22/14/0 · 15s 26/6/0 · 18~20s 26/3/1 · 25s 21/2/2 → 15s(기본값, 조각 병합만 남는다)
#   갤럭시 190장(38부품 예상): 15s 24/30/0 · 18s 30/17/0 · 20s 30/12/1 · 25s 30/5/2 · 30s 30/0/3 → 20s(6차 LH 와 같은 값)
GAP_BY_PKG = {"galaxy25_LH_gs_1109": 20}

# (패키지, 폐기장 여부, 분할 풀 후보 여부, part_no 접두사, 판정 접미사)
SOURCES = [
    ("iphone13_RH_dh_1109",    False, True, "iphone10dh", ""),
    ("iphone13pro_LH_sw_1109", False, True, "iphone10sw", ""),
    ("galaxy25_LH_gs_1109",    False, True, "galaxy10",   ""),
]
ORIG_DIRS = ("iphone13_dh", "iphone13pro_sw", "Galaxy_25_gs")
_n_files = sum(len(os.listdir(os.path.join(ROOT, d))) for d in ORIG_DIRS)
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
assert len(FILE_INDEX) == _n_files, "파일명 충돌 — 폴더 간 대역 확인"
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")

TRAIN_ONLY = {"iphone13_RH_dh_1109": {"1"}}   # 4장 부품 — 낱장으로 학습셋 고정 (11-12 팀장 결정)
FORCE_MERGE = {"iphone13_RH_dh_1109": [   # 11-12 팀장 검수 — 인접 조각 합=5 검산 완료
    (164, 165),   # 25+26 (4+1, 사이 35s)
], "iphone13pro_LH_sw_1109": [
    (2, 3),       # 1+2 (2+3)
    (44, 45),     # 9+10 (3+2)
    (143, 144),   # 26+27 (2+3)
], "galaxy25_LH_gs_1109": [   # 조각은 대부분 "기타" 태그를 찍느라 부품 안에서 간격이 벌어진 곳
    (54, 55),     # 9+10 (1+4)
    (65, 66),     # 11+12 (4+1)
    (192, 193),   # 29+30 (2+3)
    (211, 212),   # 33+34 (1+4)
    (222, 223),   # 35+36 (4+1)
    (258, 260),   # 42+43+44a (1+1+3) = 258-263
]}
FORCE_SPLIT = {"galaxy25_LH_gs_1109": [   # 11-12 팀장 검수 — 경계 지정(각 부분 비드 5장 검산)
    (263, 269),   # 44: 260-263(→ 42·43 과 병합) | 264-269 | 270-277
]}
USER_OK = {"iphone13_RH_dh_1109": {"25+26"},   # 11-12 팀장 검수
           "iphone13pro_LH_sw_1109": {"3", "1+2", "9+10", "26+27"},
           "galaxy25_LH_gs_1109": {"8", "28", "31", "37", "41", "9+10", "11+12", "29+30", "33+34", "35+36",
                                   "42+43+44a", "44b", "44c"}}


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
