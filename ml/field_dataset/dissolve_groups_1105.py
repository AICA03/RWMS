# -*- coding: utf-8 -*-
r"""그룹 삭제 정책 수정 반영 — 해체 방식 (11-05 팀장 재지시).

apply_survey_corrections_1105 는 삭제 그룹의 실사용 전원을 '삭제 요망' 처리했다.
수정된 정책: **앵커(삭제 유발 사진)만 삭제 유지, 그룹 내 결함 비드는 라벨 복원
(전수조사 최종값) 후 학습셋 고정, 정상 비드는 폐기(삭제 요망 유지)**.
추가: 2차 '기타' 1건(sw #14 IMG_4212)도 삭제 요망으로 바꾸고 같은 방식으로 그룹 해체.

part_groups: 생존자 있는 그룹 = 판정 '해체(…)'·분할풀 '학습 고정(해체 11-05)'·실사용 =
생존자만·라벨요약 재계산 / 생존자 없는 그룹 = 판정 '삭제(…)'·실사용 0 유지.
원래 실사용 구성은 .bak_1105_1850 백업에서 읽는다. 수정 파일은 재백업 후 덮어쓰기.
"""
import csv
import glob
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DL = Path(r"C:/Users/김대호/Downloads")
DATA = Path(r"C:/data")
STAMP = time.strftime("bak_1105_%H%M%S")
DEFECT4 = {"기공", "크레이터 크랙", "용락", "과볼록"}  # 작업 누락·편용접은 클래스 제외 확정(11-05)

# (차수, 폴더, 라벨 CSV, 패키지, 앵커 id, 사유)
GROUPS = [
    ("3차", "field_20261020", "merged_labels.csv", "labeling_galaxy_s25_gs_boryu_1020", 126, "화질 이슈"),
    ("3차", "field_20261020", "merged_labels.csv", "labeling_galaxy_s25_gs_boryu_1020", 65, "화질 이슈"),
    ("4차", "field_20261022", "merged_labels.csv", "labeling_galaxy_s25_gs_1022", 272, "중복"),
    ("5차", "field_20261027", "merged_labels.csv", "labeling_galaxy25_gs_1027", 353, "화질 이슈"),
    ("5차", "field_20261027", "merged_labels.csv", "labeling_galaxy25_gs_1027", 445, "중복"),
    ("5차", "field_20261027", "merged_labels.csv", "labeling_galaxy25_gs_1027", 361, "화질 이슈"),
    ("6차", "field_20261029", "merged_labels.csv", "labeling_galaxy25_gs_1029v2", 723, "화질 이슈"),
    ("2차", "field_20261015", "merged_labels.csv", "labeling_iphone13pro_sungwoo", 14, "기타→삭제(팀장 11-05)"),
]


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rdr = csv.DictReader(f)
        return rdr.fieldnames[:], list(rdr)


def save(path, header, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows({h: r.get(h, "") for h in header} for r in rows)


final = {}
for r in load(DL / "labels_final_v2345678.csv")[1]:
    final[int(r["id"])] = r
rmap = {}
for r in load(DATA / "defect_review_1104" / "review_map.csv")[1]:
    rmap[(r["round"], r["package"], int(r["src_id"]))] = final[int(r["id"])]

touched = {}  # folder -> (labels header/rows, groups header/rows)
for coll, folder, label_csv, pkg, anchor, why in GROUPS:
    if folder not in touched:
        lp, gp = DATA / folder / label_csv, DATA / folder / "part_groups.csv"
        touched[folder] = [lp, load(lp), gp, load(gp)]
    lp, (lh, lrows), gp, (gh, grows) = touched[folder][0], touched[folder][1], touched[folder][2], touched[folder][3]
    idx = {(r["package"], int(r["id"])): r for r in lrows}

    # 원래 실사용 구성: 2차는 현행 파일, 나머지는 삭제 전 백업에서
    if coll == "2차":
        src_grows = grows
    else:
        bak = sorted(glob.glob(str(gp) + ".bak_1105_*"))[0]
        src_grows = load(bak)[1]
    g_src = next(g for g in src_grows if (g.get("package") or pkg) == pkg
                 and anchor in [int(x) for x in (g.get("사진_id(전체)") or "").split()])
    members = [int(x) for x in (g_src.get("실사용_id") or "").split()]
    g_cur = next(g for g in grows if (g.get("package") or pkg) == pkg
                 and anchor in [int(x) for x in (g.get("사진_id(전체)") or "").split()])

    survivors, dropped = [], []
    for i in members:
        dst = idx[(pkg, i)]
        fr = rmap.get((coll, pkg, i))
        if i == anchor:
            if dst["label"] != "삭제 요망":  # 2차 #14 (기타)
                dst["label"], dst["label2"], dst["label3"] = "삭제 요망", "", ""
                dst["memo"] = ((dst["memo"] + " · ") if dst["memo"] else "") + why
            continue
        if fr is not None and fr["label"] in DEFECT4:
            for k in ("label", "label2", "label3", "boxes", "crop", "labeler"):
                dst[k] = fr.get(k, "")
            dst["memo"] = ((fr.get("memo") or "") + (" · " if fr.get("memo") else "")
                           + f"그룹 해체({why} · 11-05) — 결함 유지·학습 고정")
            survivors.append(i)
        else:
            if dst["label"] != "삭제 요망":  # 2차 정상 폐기 등
                dst["memo"] = ((dst["memo"] + " · ") if dst["memo"] else "") + f"그룹 해체({why} · 11-05) — 정상 폐기"
                dst["label"], dst["label2"], dst["label3"] = "삭제 요망", "", ""
            dropped.append(i)

    if survivors:
        g_cur["판정"] = f"해체({why} — 전수조사 11-05, 결함 비드만 학습 고정)"
        if "분할풀" in g_cur:
            g_cur["분할풀"] = "학습 고정(해체 11-05)"
        g_cur["실사용_장수"] = str(len(survivors))
        g_cur["실사용_id"] = " ".join(str(i) for i in survivors)
        g_cur["라벨요약"] = ", ".join("%s %d" % kv for kv in
                                   Counter(idx[(pkg, i)]["label"] for i in survivors).most_common())
    else:
        g_cur["판정"] = f"삭제({why} — 전수조사 11-05)"
        g_cur["실사용_장수"] = "0"
        g_cur["실사용_id"] = ""
        g_cur["라벨요약"] = ""
    print(f"{coll} {g_cur['part_no']} ({why}): 앵커 #{anchor} 삭제 · 결함 복원 {survivors or '없음'} · 폐기 {len(dropped)}장")

for folder, (lp, (lh, lrows), gp, (gh, grows)) in touched.items():
    for p, h, rows in ((lp, lh, lrows), (gp, gh, grows)):
        shutil.copy2(p, str(p) + "." + STAMP)
        save(p, h, rows)

# ── 재검증 ──
print()
bad = 0
for coll, folder, label_csv, pkg, anchor, why in GROUPS:
    _, lrows = load(DATA / folder / label_csv)
    idx = {(r["package"], int(r["id"])): r for r in lrows}
    if idx[(pkg, anchor)]["label"] != "삭제 요망":
        bad += 1
        print(f"!! 앵커 미삭제: {coll} {pkg} #{anchor}")
    _, grows = load(DATA / folder / "part_groups.csv")
    g = next(g for g in grows if (g.get("package") or pkg) == pkg
             and anchor in [int(x) for x in (g.get("사진_id(전체)") or "").split()])
    for i in [int(x) for x in (g.get("실사용_id") or "").split()]:
        fr = rmap.get((coll, pkg, i))
        if fr is None or idx[(pkg, i)]["label"] != fr["label"]:
            bad += 1
            print(f"!! 생존자 라벨 불일치: {coll} {pkg} #{i}")
print(f"재검증 문제 {bad}건")
tot = Counter()
for folder in ("field_20261015", "field_20261020", "field_20261022", "field_20261027",
               "field_20261029", "field_20261102", "field_20261103"):
    name = "merged_labels.csv" if "1510" not in folder else ""
    for cand in ("merged_labels.csv", "labels_final_1102_2121.csv", "labels_final_1103_1107.csv"):
        p = DATA / folder / cand
        if p.exists():
            tot.update(r["label"] for r in load(p)[1])
            break
print(f"정본 주 라벨 분포: { {k: v for k, v in tot.most_common()} }")
