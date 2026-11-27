# -*- coding: utf-8 -*-
r"""결함 전수조사(11/4~5) 정정을 각 차수 라벨 정본에 반영 — 2~8차 (11-05 팀장 승인).

입력:
- Downloads\labels_final_v2345678.csv  : 전수조사 최종본(2,067행, 검수 패키지 id 기준)
- C:\data\defect_review_1104\review_map.csv : 검수 id → 차수·패키지·원본 id
반영:
1) 라벨 정정 — 최종본과 다른 행만 각 차수 CSV(merged_labels / labels_final)에 덮어쓰기
   (label·label2·label3·memo·boxes·crop·labeler, source 에 '|전수조사 정정(11-05)' 추가).
   2~6차 CSV 에 label3 열이 없으면 label2 뒤에 신설.
2) 그룹 삭제 7건(팀장 지시: 화질 5·중복 2) — 앵커 사진이 속한 부품의 실사용 사진 전부
   label='삭제 요망' (원라벨은 memo 에 보존), part_groups 판정='삭제(…)'·실사용 0.
   근거: 빌드·재그룹핑 모두 라벨(삭제 요망 제외)과 실사용_id 를 소스로 쓰므로 양쪽 기록.
3) 수정 파일 전부 .bak_1105_* 백업 후 덮어쓰기, 반영 뒤 전행 재검증.

주의: 검증·시험셋 재분할 예정(11-05 팀장) — manifests/데이터셋 재생성은 v7 빌드 때 일괄.
"""
import csv
import json
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

DL = Path(r"C:/Users/김대호/Downloads")
DATA = Path(r"C:/data")
FINAL = DL / "labels_final_v2345678.csv"
MAP = DATA / "defect_review_1104" / "review_map.csv"
TAG = "전수조사 정정(11-05)"
STAMP = time.strftime("bak_1105_%H%M")

ROUNDS = {  # 차수 → (폴더, 라벨 CSV)
    "2차": ("field_20261015", "merged_labels.csv"),
    "3차": ("field_20261020", "merged_labels.csv"),
    "4차": ("field_20261022", "merged_labels.csv"),
    "5차": ("field_20261027", "merged_labels.csv"),
    "6차": ("field_20261029", "merged_labels.csv"),
    "7차": ("field_20261102", "labels_final_1102_2121.csv"),
    "8차": ("field_20261103", "labels_final_1103_1107.csv"),
}
# 그룹 삭제 앵커 (차수, 패키지, 앵커 사진 id, 사유)
GROUP_DELETE = [
    ("3차", "labeling_galaxy_s25_gs_boryu_1020", 126, "화질 이슈"),
    ("3차", "labeling_galaxy_s25_gs_boryu_1020", 65, "화질 이슈"),
    ("4차", "labeling_galaxy_s25_gs_1022", 272, "중복"),
    ("5차", "labeling_galaxy25_gs_1027", 353, "화질 이슈"),
    ("5차", "labeling_galaxy25_gs_1027", 445, "중복"),
    ("5차", "labeling_galaxy25_gs_1027", 361, "화질 이슈"),
    ("6차", "labeling_galaxy25_gs_1029v2", 723, "화질 이슈"),
]
COPY_FIELDS = ("label", "label2", "label3", "memo", "boxes", "crop", "labeler")


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rdr = csv.DictReader(f)
        return rdr.fieldnames[:], list(rdr)


def save(path, header, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows({h: r.get(h, "") for h in header} for r in rows)


def ff(v):
    if isinstance(v, list):
        return [ff(x) for x in v]
    if isinstance(v, (int, float)):
        return float(v)
    return v


def eqj(a, b):
    pa = json.loads(a) if a and a.strip() else None
    pb = json.loads(b) if b and b.strip() else None
    return ff(pa) == ff(pb)


def differs(dst, src):
    if any(dst.get(k, "") != src.get(k, "") for k in ("label", "label2", "label3", "memo")):
        return True
    return not (eqj(dst["boxes"], src["boxes"]) and eqj(dst["crop"], src["crop"]))


final = {int(r["id"]): r for r in load(FINAL)[1]}
rmap = {int(r["id"]): r for r in load(MAP)[1]}
assert len(final) == len(rmap) == 2067

# 차수별 적용 목록
per_round = {}
for i, m in rmap.items():
    per_round.setdefault(m["round"], []).append((m["package"], int(m["src_id"]), final[i]))

grand_fix = grand_del = 0
for coll, (folder, csv_name) in ROUNDS.items():
    path = DATA / folder / csv_name
    header, rows = load(path)
    if "label3" not in header:
        header.insert(header.index("label2") + 1, "label3")
        for r in rows:
            r["label3"] = ""
    idx = {(r["package"], int(r["id"])): r for r in rows}

    fixed = 0
    for pkg, sid, fr in per_round.get(coll, []):
        dst = idx[(pkg, sid)]
        assert dst["file"] == fr["file"].split("_", 1)[1] or dst["file"] in fr["file"], \
            f"{coll} {pkg} #{sid} 파일명 불일치"
        if differs(dst, fr):
            for k in COPY_FIELDS:
                dst[k] = fr.get(k, "")
            if TAG not in (dst.get("source") or ""):
                dst["source"] = ((dst.get("source") or "") + "|" + TAG).lstrip("|")
            fixed += 1

    # 그룹 삭제 (이 차수 몫)
    deleted = 0
    pg_path = DATA / folder / "part_groups.csv"
    anchors = [(p, a, w) for c, p, a, w in GROUP_DELETE if c == coll]
    if anchors:
        gh, grows = load(pg_path)
        for pkg, anchor, why in anchors:
            hit = next(g for g in grows if g.get("package") == pkg
                       and anchor in [int(x) for x in (g.get("사진_id(전체)") or "").split()])
            members = [int(x) for x in (hit.get("실사용_id") or "").split()]
            for i in members:
                dst = idx[(pkg, i)]
                old = dst["label"]
                if old != "삭제 요망":
                    note = f"그룹 삭제({why} · 11-05)" + (f" · 원라벨 {old}" if old else "")
                    dst["label"], dst["label2"], dst["label3"] = "삭제 요망", "", ""
                    dst["memo"] = ((dst["memo"] + " · ") if dst["memo"] else "") + note
                elif "그룹 삭제" not in dst["memo"]:
                    dst["memo"] = ((dst["memo"] + " · ") if dst["memo"] else "") + f"그룹 삭제({why} · 11-05)"
                if TAG not in (dst.get("source") or ""):
                    dst["source"] = ((dst.get("source") or "") + "|" + TAG).lstrip("|")
                deleted += 1
            hit["판정"] = f"삭제({why} — 전수조사 11-05)"
            hit["실사용_장수"] = "0"
            hit["실사용_id"] = ""
        shutil.copy2(pg_path, str(pg_path) + "." + STAMP)
        save(pg_path, gh, grows)

    shutil.copy2(path, str(path) + "." + STAMP)
    save(path, header, rows)
    grand_fix += fixed
    grand_del += deleted
    dist = Counter(r["label"] for r in rows)
    print(f"{coll}: 정정 {fixed}행 · 그룹 삭제 처리 {deleted}장 · 삭제 요망 {dist['삭제 요망']} · 행수 {len(rows)}")

print(f"\n합계: 정정 {grand_fix}행 · 그룹 삭제 {grand_del}장 (백업 접미사 .{STAMP})")

# ── 재검증: 정본 재독 → 최종본과 대조 (그룹 삭제 멤버는 '삭제 요망'이어야) ──
del_members = set()
for coll, pkg, anchor, why in GROUP_DELETE:
    folder = ROUNDS[coll][0]
    for g in load(DATA / folder / "part_groups.csv")[1]:
        if g.get("package") == pkg and anchor in [int(x) for x in (g.get("사진_id(전체)") or "").split()]:
            del_members |= {(coll, pkg, i) for i in [int(x) for x in (g.get("실사용_id") or "").split()]}
# 실사용을 0으로 비웠으니 백업본에서 멤버 복원
for coll, pkg, anchor, why in GROUP_DELETE:
    folder = ROUNDS[coll][0]
    for g in load(str(DATA / folder / "part_groups.csv") + "." + STAMP)[1]:
        if g.get("package") == pkg and anchor in [int(x) for x in (g.get("사진_id(전체)") or "").split()]:
            del_members |= {(coll, pkg, i) for i in [int(x) for x in (g.get("실사용_id") or "").split()]}

bad = 0
tot_dist = Counter()
for coll, (folder, csv_name) in ROUNDS.items():
    _, rows = load(DATA / folder / csv_name)
    idx = {(r["package"], int(r["id"])): r for r in rows}
    tot_dist.update(r["label"] for r in rows)
    for pkg, sid, fr in per_round.get(coll, []):
        dst = idx[(pkg, sid)]
        if (coll, pkg, sid) in del_members:
            if dst["label"] != "삭제 요망":
                bad += 1
                print(f"!! 삭제 그룹인데 삭제 아님: {coll} {pkg} #{sid} = {dst['label']}")
        elif differs(dst, fr):
            bad += 1
            print(f"!! 최종본 미반영: {coll} {pkg} #{sid}")
print(f"\n재검증: 불일치 {bad}건 · 그룹 삭제 멤버 {len(del_members)}장")
print(f"2~8차 정본 주 라벨 분포(전 11,393행): { {k: v for k, v in tot_dist.most_common()} }")
