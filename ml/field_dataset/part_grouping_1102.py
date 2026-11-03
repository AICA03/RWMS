# -*- coding: utf-8 -*-
"""7차 수집(11-02) — 시각 기반 부품 그룹표 생성 1차 패스 (1부품=5비드 판). 6차 part_grouping_1029.py 와 같은 방법.

7차 고유 사항:
- 기기 2대 모두 아이폰(13 = 김대호 · 13 Pro = 성우)이고 번호 순환이 없다 → 파일명순 = 촬영순.
  정렬은 파일명으로 하고(6차는 번호 순환 때문에 시각 정렬), 간격 계산만 EXIF 시각을 쓴다.
  시각 역전이 있으면 보고만 한다.
- 라벨 CSV = labels_final_1102_2121.csv (최종 합본, package 열 포함). 재수신 5장(id 1312~1316)은
  행 위치와 무관하게 파일명 정렬로 제자리에 들어간다.
- 1차 패스: 수동 보정(FORCE_*·USER_OK)은 비어 있다. 확인 필요 그룹은 검수 시트로 팀장 검수 후 반영한다.

산출: C:/data/field_20261102/part_groups.csv
"""
import csv
import os
import sys
from collections import Counter
from datetime import datetime, timedelta

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:/data/field_20261102"
LABELS_CSV = "labels_final_1102_2121.csv"
SPLIT_GAP = 15
TIGHT_GAP = 10
# 성우(13 Pro)는 부품 사이 간격이 짧아 15s 로는 덩어리진다(11-03 실측: 1,316장 → 15s 5장그룹 160/조각 4/덩어리 9,
# 12s 165/4/10, 10s 165/6/12, 8s 이하 조각 급증) → 12s. 부품 내 간격 1~4s · 경계 13~30s 분포와 부합.
GAP_BY_PKG = {"labeling_iphone13pro_sw_1102": 12}

# (패키지, 폐기장 여부, 분할 풀 후보 여부, part_no 접두사, 판정 접미사)
SOURCES = [
    ("labeling_iphone13_dh_1102",    False, True, "iphone7dh", ""),
    ("labeling_iphone13pro_sw_1102", False, True, "iphone7sw", ""),
]
ORIG_DIRS = ("iphone13_dh", "iphone13pro_sw")
FILE_INDEX = {f: os.path.join(ROOT, d, f) for d in ORIG_DIRS
              for f in os.listdir(os.path.join(ROOT, d))}
NOT_USABLE = ("라벨", "삭제 요망", "비드가 아닌 것")

TRAIN_ONLY = {}
FORCE_MERGE = {"labeling_iphone13_dh_1102": [   # 11-03 팀장 검수 — 3+4 (4+1=5 검산)
    (13, 18),
], "labeling_iphone13pro_sw_1102": [   # 11-03 팀장 검수 — 인접 조각 합=5 검산 완료
    (180, 183),   # 29+30 (2+3)
    (249, 251),   # 41+42 (2+3)
]}
FORCE_SPLIT = {"labeling_iphone13pro_sw_1102": [   # 11-03 팀장 검수 — 덩어리 10개 경계 지정(각 부분 비드 5장 검산)
    (829,),                                          # 136: 824-829 | 830-835
    (859, 866, 872, 878, 884, 891),                  # 140: 854-859 | 860-866 | 867-872 | 873-878 | 879-884 | 885-891 | 892-897
    (903, 910, 916, 923, 929),                       # 141: 898-903 | 904-910 | 911-916 | 917-923 | 924-929 | 930-935
    (972, 978),                                      # 147: 967-972 | 973-978 | 979-984
    (997, 1002, 1009, 1015, 1022, 1029, 1035, 1041), # 149: 991-997 | 1315,998-1002 | 1003-1009 | 1010-1015 | 1016-1022 | 1023-1029 | 1030-1035 | 1036-1041 | 1042-1047
    (1121, 1128),                                    # 161: 1115-1121 | 1122-1128 | 1129-1134
    (1179, 1187),                                    # 168: 1174-1179 | 1180-1187 | 1188-1193
    (1218,),                                         # 172: 1213-1218 | 1219-1224
    (1250, 1256),                                    # 176: 1245-1250 | 1251-1256 | 1257-1262
    (1287,),                                         # 180: 1282-1287 | 1288-1293
]}
USER_OK = {"labeling_iphone13_dh_1102": {"3+4"},   # 11-03 팀장 검수
           "labeling_iphone13pro_sw_1102": {        # 11-03 팀장 검수 — 그대로 확인 8 + 병합 2 + 절단 산물 전부
    "137", "139", "150", "162", "167", "173", "177", "179",
    "29+30", "41+42",
    "136a", "136b",
    "140a", "140b", "140c", "140d", "140e", "140f", "140g",
    "141a", "141b", "141c", "141d", "141e", "141f",
    "147a", "147b", "147c",
    "149a", "149b", "149c", "149d", "149e", "149f", "149g", "149h", "149i",
    "161a", "161b", "161c",
    "168a", "168b", "168c",
    "172a", "172b",
    "176a", "176b", "176c",
    "180a", "180b",
}}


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
