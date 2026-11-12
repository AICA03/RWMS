# -*- coding: utf-8 -*-
"""11차 수집(11-11) — 시각 기반 부품 그룹표 생성 1차 패스 (1부품=5비드 판). 10차 part_grouping_1109.py 와 같은 방법.

11차 고유 사항:
- 기기 2대(아이폰 13 dh = RH · 13 Pro sw = LH), 갤럭시·폐기장 촬영분 없음. 번호 순환이 없어 파일명순 = 촬영순.
  정렬은 파일명으로 하고, 간격 계산만 EXIF 시각을 쓴다.
- 라벨 CSV = labels_final_1111_1494.csv (11-12 합본 — 분류 모델 라벨 프리필을 라벨러가 확인·수정한 것).
- 분할 간격은 패키지별 실측 스캔(11-12)으로 정했다 — GAP_BY_PKG 주석.
- **라벨러 메모 「-> train셋으로」가 붙은 사진(LOOSE_TRAIN)은 부품에 넣지 않고 낱장으로 학습 고정한다** — dh #146·#147 은
  크랙 비드를 다른 각도에서 더 찍은 컷이라 다섯 자리 구도에 들지 않는다(11-12 팀장 지시: 메모에 맞춰 작업).
- 수동 보정(FORCE_*·USER_OK): 11-12 팀장 검수 전량 반영 → 확인 필요 0, 235부품 전부 5장 + 낱장 2.

산출: C:/data/field_20261111/part_groups.csv
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime, timedelta

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:/data/field_20261111"
LABELS_CSV = "labels_final_1111_1494.csv"
SPLIT_GAP = 15
TIGHT_GAP = 10
# 패키지별 분할 간격 — 11-12 실측 스캔(간격 → 5장 그룹/조각/덩어리 수, 낱장 2장 포함 상태):
#   dh 617장: 10~12s 120/7/0 · 15s 120/4/1 · 18~20s 118/2/3 → 15s(기본값)
#   sw 560장(112부품 예상): 12s 110/4/0 · 15~30s 112/0/0 → 15s(기본값)
GAP_BY_PKG = {}

# (패키지, 폐기장 여부, 분할 풀 후보 여부, part_no 접두사, 판정 접미사)
SOURCES = [
    ("iphone13_RH_dh_1111",    False, True, "iphone11dh", ""),
    ("iphone13pro_LH_sw_1111", False, True, "iphone11sw", ""),
]
ORIG_DIRS = ("iphone13_RH_dh", "iphone13pro_LH_sw")
_n_files = sum(len(os.listdir(os.path.join(ROOT, d))) for d in ORIG_DIRS)
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
assert len(FILE_INDEX) == _n_files, "파일명 충돌 — 폴더 간 대역 확인"
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")

TRAIN_ONLY = {}
FORCE_MERGE = {"iphone13_RH_dh_1111": [   # 11-12 팀장 검수 — 인접 조각 합=5 검산 완료
    (340, 342),   # 55+56 (2+3, 사이 27s — 태그 #341 뒤)
    (449, 451),   # 73+74a = 445-451 (5번 자리 #450 은 삭제 요망, #451 이 20s 뒤 다시 찍은 컷)
]}
FORCE_SPLIT = {"iphone13_RH_dh_1111": [   # 11-12 팀장 검수 — 경계 지정(각 부분 비드 5장 검산)
    (451,),       # 74: 451(→ 73 과 병합) | 452-458
]}
USER_OK = {"iphone13_RH_dh_1111": {"3", "10", "23", "24", "55+56", "73+74a", "74b"}}   # 11-12 팀장 검수
# 메모 「-> train셋으로」 — 부품 밖 낱장, 학습 고정. 앞뒤 부품은 23(139-145) · 24(148-153) 그대로(팀장 확인)
LOOSE_TRAIN = {"iphone13_RH_dh_1111": {146, 147}}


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
