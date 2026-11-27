# -*- coding: utf-8 -*-
r"""라벨 재검(11/9~10) 판정을 각 차수 라벨 정본에 반영 — 2~9차 (11-11 팀장 승인).

입력(판정 3트랙):
- Downloads\labels_광대성_train_재확인.csv + 검수_20261109_train재검\...\review_map.csv  (train 423)
- 검수_20261110_valtest정상\csv_판정_1110\정정후보_valtest_1110.csv + 각 패키지 review_map  (val·test 58)
- Downloads\labels_광대성_LH_재확인.csv + 대조_20261109_LH9차\...\review_map.csv  (9차 LH 119)

규칙(팀장 결정 11-11):
1) 미접촉 행 = 제안 수용 — 작업 지침 "제안이 맞으면 그냥 다음 장"대로, 판정 CSV의 라벨을
   전 행 유효 판정으로 본다(미접촉 41행 포함).
2) '삭제 요망' + "샘플 단위" 메모 = 부품 단위 — 해당 부품의 실사용 사진 전부 label='삭제 요망'
   (원라벨은 memo 에 보존, 원본 파일 삭제 없음). 부품 구성은 manifests_v8/part_groups_v8.csv 가 정본.
3) 라벨만 반영(label·label2·label3) — 재검은 라벨 작업이라 boxes·crop·정본 memo 는 보존.
   판정 label2/3 이 비어 있으면 정본 보조 라벨 유지(새 주 라벨과 중복이면 비움).
4) 수정 파일 전부 .bak_1110_* 백업 후 덮어쓰기, 반영 뒤 전행 재검증.

사용: python apply_recheck_corrections_1110.py [--apply]   (기본 dry-run)
주의: manifests_v8 은 손대지 않는다 — 분할 동결 라벨 패치는 make_manifests_v8c.py 가 별도 수행.
"""
from __future__ import annotations

import csv
import shutil
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
APPLY = "--apply" in sys.argv

DL = Path(r"C:/Users/김대호/Downloads")
DATA = Path(r"C:/data")
HERE = Path(__file__).resolve().parent
TAG_SRC = "재검 정정(11-10)"
STAMP = time.strftime("bak_1110_%H%M")
USE5 = {"정상", "기공", "크레이터 크랙", "용락", "과볼록"}

ROUNDS = {  # 차수 → (폴더, 라벨 CSV)
    "2차": ("field_20261015", "merged_labels.csv"),
    "3차": ("field_20261020", "merged_labels.csv"),
    "4차": ("field_20261022", "merged_labels.csv"),
    "5차": ("field_20261027", "merged_labels.csv"),
    "6차": ("field_20261029", "merged_labels.csv"),
    "7차": ("field_20261102", "labels_final_1102_2121.csv"),
    "8차": ("field_20261103", "labels_final_1103_1107.csv"),
    "9차": ("field_20261106", "labels_final_1106_1872.csv"),
}
TAG2PKG = {  # 캐노니컬 태그 → (차수, 패키지) — make_dataset_v7/v8·build_bbox_dataset_1109 와 동일
    "dslr2": ("2차", "labeling_dslr_dahye"), "sm2": ("2차", "labeling_iphone13_somin"),
    "sw2": ("2차", "labeling_iphone13pro_sungwoo"),
    "gx3": ("3차", "labeling_galaxy_s25_gs_1020"), "gx3b": ("3차", "labeling_galaxy_s25_gs_boryu_1020"),
    "sw3": ("3차", "labeling_iphone13pro_sungwoo_1020"), "sw3b": ("3차", "labeling_iphone13pro_sungwoo_boryu_1020"),
    "dh4": ("4차", "labeling_iphone13_dh_1022"), "gx4": ("4차", "labeling_galaxy_s25_gs_1022"),
    "pg4": ("4차", "labeling_pegijang_1022"),
    "dh5": ("5차", "labeling_iphone13_dh_1027"), "gx5": ("5차", "labeling_galaxy25_gs_1027"),
    "pg5": ("5차", "labeling_폐기장_1027"),
    "dh6": ("6차", "labeling_iphone13_dh_1029"), "gx6": ("6차", "labeling_galaxy25_gs_1029v2"),
    "pg6": ("6차", "labeling_폐기장_1029"),
    "dh7": ("7차", "labeling_iphone13_dh_1102"), "sw7": ("7차", "labeling_iphone13pro_sw_1102"),
    "dh8": ("8차", "labeling_iphone13_dh_1103"), "sw8": ("8차", "labeling_iphone13pro_sw_1103"),
    "pg8": ("8차", "labeling_폐기장_1103"),
}
LH_PKG = "iphone13pro_LH_sw_1106"           # 9차 합본의 package 열 값
LH_PKG_FULL = "labeling_iphone13pro_LH_sw_1106"


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rdr = csv.DictReader(f)
        return rdr.fieldnames[:], list(rdr)


def save(path, header, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows({h: r.get(h, "") for h in header} for r in rows)


def canon_split(fname):
    tag, num = fname.rsplit(".", 1)[0].rsplit("_", 1)
    return tag, int(num)


# ── 정본·부품표 로드 ──
masters = {}   # 차수 → (path, header, rows, idx[(pkg,id)])
for rd, (folder, name) in ROUNDS.items():
    path = DATA / folder / name
    header, rows = load(path)
    if "label3" not in header:
        header.insert(header.index("label2") + 1, "label3")
        for r in rows:
            r["label3"] = ""
    if "source" not in header:
        header.append("source")
    idx = {(r["package"], int(r["id"])): r for r in rows}
    masters[rd] = (path, header, rows, idx)

gh, grows = load(HERE / "manifests_v8" / "part_groups_v8.csv")
part_members = {}   # (package, part_no) → {"split", "ids": [...]}
for g in grows:
    ids = [int(x) for x in (g.get("실사용_id") or "").split()]
    part_members[(g["package"], g["part_no"])] = {"split": g["split"], "ids": ids, "round": g["round"]}

# 낱장(part_no 없음 — 2차 DSLR·소민 등 그룹핑 밖) 분할 조회용 매니페스트 색인
photo_split = {}
for name in ("train", "val", "test"):
    _, mrows = load(HERE / "manifests_v8" / f"{name}_manifest.csv")
    for r in mrows:
        photo_split[(r["package"], int(r["id"]))] = name


def master_row(rd, pkg, iid, ctx):
    idx = masters[rd][3]
    assert (pkg, iid) in idx, f"{ctx}: 정본에 없음 {rd} {pkg} #{iid}"
    return idx[(pkg, iid)]


def set_label(dst, new_label, new_l2, new_l3, ctx):
    """라벨만 반영. 판정 보조가 비면 정본 보조 유지(새 주라벨과 중복이면 비움)."""
    l2 = new_l2 if new_l2 else (dst.get("label2") or "")
    l3 = new_l3 if new_l3 else (dst.get("label3") or "")
    if l2 == new_label:
        l2 = ""
    if l3 in (new_label, l2):
        l3 = ""
    changed = (dst["label"], dst.get("label2", ""), dst.get("label3", "")) != (new_label, l2, l3)
    if changed:
        dst["label"], dst["label2"], dst["label3"] = new_label, l2, l3
        if TAG_SRC not in (dst.get("source") or ""):
            dst["source"] = ((dst.get("source") or "") + "|" + TAG_SRC).lstrip("|")
    return changed


# ── 1. 판정 3트랙 → (대상, 새 라벨) 목록 + 삭제 앵커 ──
fixes = []          # (차수, pkg, id, new_label, l2, l3, 트랙, 원라벨)
del_anchors = {}    # (package, part_no) → 트랙 표기
stats = Counter()

# train 423
_, tr_judged = load(DL / "labels_광대성_train_재확인.csv")
_, tr_map = load(DATA / "검수_20261109_train재검" / "train_recheck_1109" / "review_map.csv")
tr_map = {int(r["id"]): r for r in tr_map}
assert len(tr_judged) == len(tr_map) == 423
for r in tr_judged:
    iid = int(r["id"])
    m = tr_map[iid]
    assert r["file"] == m["file"], f"train #{iid} 파일명 불일치"
    tag, num = canon_split(r["file"])
    rd, pkg = TAG2PKG[tag]
    dst = master_row(rd, pkg, num, f"train #{iid}")
    assert dst["label"] == m["기존라벨"], f"train #{iid}: 정본 {dst['label']} ≠ 재검 당시 {m['기존라벨']}"
    lab = (r["label"] or "").strip()
    if lab == "삭제 요망":
        if m["part_no"]:
            del_anchors[(pkg, m["part_no"])] = f"train #{iid} {r['file']}"
        else:   # 낱장(그룹핑 밖) — 사진 자체가 단위
            sp = photo_split[(pkg, num)]
            del_anchors[(pkg, f"__single_{num}")] = f"train #{iid} {r['file']}"
            part_members[(pkg, f"__single_{num}")] = {"split": sp, "ids": [num], "round": rd}
        stats["삭제 앵커(train)"] += 1
    elif lab and lab != "라벨":
        fixes.append((rd, pkg, num, lab, (r.get("label2") or "").strip(), (r.get("label3") or "").strip(),
                      "train", dst["label"]))

# val·test 58 (57 정정 + 1 삭제)
_, vt = load(DATA / "검수_20261110_valtest정상" / "csv_판정_1110" / "정정후보_valtest_1110.csv")
vt_maps = {}
for split, pkg_dir in (("val", "val_normal_recheck_1110"), ("test", "test_normal_recheck_1110")):
    _, rows = load(DATA / "검수_20261110_valtest정상" / pkg_dir / "review_map.csv")
    vt_maps[split] = {int(r["id"]): r for r in rows}
for r in vt:
    split, iid = r["split"], int(r["id"])
    m = vt_maps[split][iid]
    assert m["file"] == r["file"], f"{split} #{iid} 파일명 불일치"
    tag, num = canon_split(r["file"])
    rd, pkg = TAG2PKG[tag]
    dst = master_row(rd, pkg, num, f"{split} #{iid}")
    assert dst["file"] == m["orig_file"], f"{split} #{iid}: 원본 파일명 불일치"
    assert dst["label"] == "정상", f"{split} #{iid}: 정본이 정상 아님({dst['label']})"
    if r["new_label"] == "삭제 요망":
        del_anchors[(pkg, m["part_no"])] = f"{split} #{iid} {r['file']}"
        stats["삭제 앵커(val)"] += 1
    else:
        fixes.append((rd, pkg, num, r["new_label"], (r.get("label2") or "").strip(),
                      (r.get("label3") or "").strip(), split, dst["label"]))

# 9차 LH 119
_, lh_judged = load(DL / "labels_광대성_LH_재확인.csv")
_, lh_map = load(DATA / "대조_20261109_LH9차" / "lh9_recheck_1110" / "review_map.csv")
lh_map = {int(r["id"]): r for r in lh_map}
assert len(lh_judged) == len(lh_map) == 119
for r in lh_judged:
    iid = int(r["id"])
    m = lh_map[iid]
    src_id = int(m["원패키지id"])
    dst = master_row("9차", LH_PKG, src_id, f"LH #{iid}")
    assert dst["file"] == m["file"], f"LH #{iid} 파일명 불일치"
    assert dst["label"] == m["기존라벨"], f"LH #{iid}: 정본 {dst['label']} ≠ 재검 당시 {m['기존라벨']}"
    lab = (r["label"] or "").strip()
    assert lab != "삭제 요망", f"LH #{iid}: 예상 밖 삭제 요망"
    if lab:
        fixes.append(("9차", LH_PKG, src_id, lab, (r.get("label2") or "").strip(),
                      (r.get("label3") or "").strip(), "LH", dst["label"]))

# ── 2. 라벨 정정 적용 ──
applied = Counter()
for rd, pkg, iid, lab, l2, l3, track, old in fixes:
    dst = masters[rd][3][(pkg, iid)]
    if set_label(dst, lab, l2, l3, f"{track} {pkg}#{iid}"):
        applied[track] += 1
        applied["계"] += 1

# ── 3. 삭제 요망 — 부품 단위 확장 ──
del_parts = {}
for (pkg, part_no), why in sorted(del_anchors.items()):
    pm = part_members.get((pkg, part_no)) or part_members.get((LH_PKG_FULL if pkg == LH_PKG else pkg, part_no))
    assert pm, f"부품표에 없음: {pkg} {part_no} ({why})"
    del_parts[(pkg, part_no)] = pm
    rd = pm["round"]
    for mid in pm["ids"]:
        dst = masters[rd][3][(pkg, mid)]
        old = dst["label"]
        if old != "삭제 요망":
            note = f"재검 삭제(샘플 단위 · 11-10)" + (f" · 원라벨 {old}" if old else "")
            dst["label"], dst["label2"], dst["label3"] = "삭제 요망", "", ""
            dst["memo"] = ((dst["memo"] + " · ") if dst.get("memo") else "") + note
            if TAG_SRC not in (dst.get("source") or ""):
                dst["source"] = ((dst.get("source") or "") + "|" + TAG_SRC).lstrip("|")
            applied["삭제(장)"] += 1
        stats[f"삭제 사진({pm['split']})"] += 1

# 차수 폴더 part_groups 갱신(있을 때만 — 기록용)
pg_touched = {}
for (pkg, part_no), pm in del_parts.items():
    folder = ROUNDS[pm["round"]][0]
    pg_path = DATA / folder / "part_groups.csv"
    if not pg_path.exists():
        stats["part_groups 없음(차수)"] += 1
        continue
    if pg_path not in pg_touched:
        pg_touched[pg_path] = load(pg_path)
    _, rows = pg_touched[pg_path]
    hit = next((g for g in rows if g.get("package") == pkg and g.get("part_no") == part_no), None)
    if hit is None:
        stats["part_groups 행 없음"] += 1
        continue
    hit["판정"] = "삭제(재검 샘플 단위 — 11-10)"
    hit["실사용_장수"] = "0"
    hit["실사용_id"] = ""

# ── 4. 보고 ──
print(f"{'DRY-RUN' if not APPLY else 'APPLY'} — 판정 3트랙 로드 완료")
print(f"정정 대상: train {sum(1 for f in fixes if f[6] == 'train')} · val {sum(1 for f in fixes if f[6] == 'val')} · "
      f"test {sum(1 for f in fixes if f[6] == 'test')} · LH {sum(1 for f in fixes if f[6] == 'LH')}")
print(f"실제 반영(정본과 달랐던 행): {dict(applied)}")
print(f"삭제 부품 {len(del_parts)}개(앵커 {len(del_anchors)}) → 사진 {applied.get('삭제(장)', 0)}장 신규 삭제 요망")
print("삭제 부품 분할 분포:", {k: v for k, v in stats.items() if k.startswith("삭제 사진")})
for (pkg, part_no), pm in sorted(del_parts.items()):
    print(f"  {pm['round']} {pkg} {part_no} [{pm['split']}] {len(pm['ids'])}장 — {del_anchors[(pkg, part_no)]}")
if stats.get("part_groups 없음(차수)") or stats.get("part_groups 행 없음"):
    print("⚠️ 차수 part_groups 미갱신:", stats.get("part_groups 없음(차수)", 0), "파일 없음 /",
          stats.get("part_groups 행 없음", 0), "행 없음 — part_groups_v8c 가 정본 역할")

if not APPLY:
    print("\n(dry-run — 파일 미변경. --apply 로 반영)")
    sys.exit(0)

# ── 5. 저장(백업) + 재검증 ──
for rd, (path, header, rows, _) in masters.items():
    shutil.copy2(path, str(path) + "." + STAMP)
    save(path, header, rows)
for pg_path, (h, rows) in pg_touched.items():
    shutil.copy2(pg_path, str(pg_path) + "." + STAMP)
    save(pg_path, h, rows)

bad = 0
for rd, (path, header, _, _) in masters.items():
    _, rows = load(path)
    idx = {(r["package"], int(r["id"])): r for r in rows}
    for f_rd, pkg, iid, lab, *_rest in [f for f in fixes if f[0] == rd]:
        r = idx[(pkg, iid)]
        want = "삭제 요망" if any((pkg, pn) in del_parts and iid in del_parts[(pkg, pn)]["ids"]
                               for (p2, pn) in del_parts if p2 == pkg) else lab
        if r["label"] != want:
            bad += 1
            print(f"!! 미반영: {rd} {pkg} #{iid} = {r['label']} (기대 {want})")
    for (pkg, pn), pm in del_parts.items():
        if pm["round"] != rd:
            continue
        for mid in pm["ids"]:
            if idx[(pkg, mid)]["label"] != "삭제 요망":
                bad += 1
                print(f"!! 삭제 미반영: {rd} {pkg} #{mid}")
print(f"\n재검증: 불일치 {bad}건 (백업 접미사 .{STAMP})")
for rd, (path, *_r) in masters.items():
    _, rows = load(path)
    dist = Counter(r["label"] for r in rows)
    print(f"{rd}: 행 {len(rows)} · 삭제 요망 {dist.get('삭제 요망', 0)} · "
          + " · ".join(f"{k} {dist.get(k, 0)}" for k in ("정상", "기공", "크레이터 크랙", "용락", "과볼록")))
assert bad == 0
