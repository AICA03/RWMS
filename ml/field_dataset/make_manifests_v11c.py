# -*- coding: utf-8 -*-
r"""manifests_v11_811c = manifests_v11_811(데이터셋 811) 의 분할 동결 라벨 패치본 (11-18 · 놓침 재검 정정 반영 — 재분할 아님).

사용법: python make_manifests_v11c.py            (달라지는 행만 출력 — 파일을 쓰지 않는다)
        python make_manifests_v11c.py --write    (manifests_v11_811c/ 생성)

- 분할 소속(어느 사진이 train/val/test 인가)은 한 장도 옮기지 않는다. 행 수 · 순서 · 다른 열도 그대로다.
- 각 행의 라벨(label·label2·label3)만 차수 라벨 정본 CSV 로 갱신한다. 정본은 apply_miss_review_1117.py 가 먼저 고친다.
- 안전장치: 정본과 달라진 행이 **재검 정정 대상과 정확히 같을 때만** 쓴다(재검 CSV 와 review_map 으로 다시 계산).
  그 밖의 행이 하나라도 다르면 정본이 다른 이유로 바뀐 것이므로 중단한다.
- part_groups_v11_811c: 라벨요약은 주 라벨이 바뀐 사진만 가감한다(make_manifests_v8c.py 와 같은 방식).
- **이 뒤로 make_manifests_v11.py 를 다시 돌리지 않는다** — 그 스크립트는 부품을 "가장 희귀한 보유 클래스"로 묶어
  나누므로, 정본 라벨이 바뀐 지금 다시 돌리면 분할이 움직인다. 분할의 정본은 쓰여 있는 매니페스트다.
- 데이터셋 622(manifests_v11_622)는 실험 기록이라 패치본을 만들지 않는다.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
WRITE = "--write" in sys.argv
HERE = Path(__file__).resolve().parent
SRC = HERE / "manifests_v11_811"
OUT = HERE / "manifests_v11_811c"
DATA = Path(r"C:/data")
REVIEW = DATA / "검수_20261116_공통놓침재검"
USE5 = {"정상", "기공", "크레이터 크랙", "용락", "과볼록"}
TRIPLE = ("label", "label2", "label3")

ROUNDS = {
    "2차": ("field_20261015", "merged_labels.csv"),
    "3차": ("field_20261020", "merged_labels.csv"),
    "4차": ("field_20261022", "merged_labels.csv"),
    "5차": ("field_20261027", "merged_labels.csv"),
    "6차": ("field_20261029", "merged_labels.csv"),
    "7차": ("field_20261102", "labels_final_1102_2121.csv"),
    "8차": ("field_20261103", "labels_final_1103_1107.csv"),
    "9차": ("field_20261106", "labels_final_1106_1872_v2.csv"),
    "10차": ("field_20261109", "labels_final_1109_1526.csv"),
    "11차": ("field_20261111", "labels_final_1111_1494.csv"),
}


def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        rdr = csv.DictReader(f)
        return rdr.fieldnames[:], list(rdr)


def save(p, header, rows):
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows(rows)


def bare(pkg):
    """9~11차 합본의 package 값에는 labeling_ 접두사가 없다(매니페스트에는 붙어 있다)."""
    return pkg[len("labeling_"):] if pkg.startswith("labeling_") else pkg


def triple(r):
    return tuple((r.get(k) or "").strip() for k in TRIPLE)


masters = {}
for rd, (folder, name) in ROUNDS.items():
    _, rows = load(DATA / folder / name)
    masters[rd] = {(bare(r["package"]), int(r["id"])): r for r in rows}

# 재검 정정 대상 = 판정이 재검 당시 라벨과 다른 사진 (패키지, 원래 id)
_, rmap = load(REVIEW / "review_map.csv")
rmap = {int(r["id"]): r for r in rmap}
_, judged = load(REVIEW / "csv_판정_1117" / "놓침재검_김대호_수정.csv")
expect = {(bare(rmap[int(r["id"])]["package"]), int(rmap[int(r["id"])]["src_id"])): r["file"]
          for r in judged if triple(r) != triple(rmap[int(r["id"])])}

out, diffs, label_delta = {}, [], {}
for sp in ("train", "val", "test"):
    header, rows = load(SRC / f"{sp}_manifest.csv")
    for r in rows:
        key = (bare(r["package"]), int(r["id"]))
        src = masters[r["round"]][key]
        assert src["file"] == r["file"], f"{sp} {key}: 원본 파일명 불일치"
        old, new = triple(r), triple(src)
        if new != old:
            assert new[0] in USE5, f"{sp} {key}: 5종 밖 라벨 {new} — 행을 떨구는 정정은 이 스크립트 범위 밖"
            diffs.append((sp, r["round"], r["package"], r["id"], r["part_no"], old, new, key))
            if new[0] != old[0]:
                d = label_delta.setdefault((r["package"], r["part_no"]), Counter())
                d[old[0]] -= 1
                d[new[0]] += 1
            r["label"], r["label2"], r["label3"] = new
    out[sp] = (header, rows)

print(f"정본과 라벨이 다른 행 {len(diffs)}개 (재검 정정 대상 {len(expect)}개):")
for sp, rd, pkg, iid, pn, old, new, key in diffs:
    print(f"  {sp:<5} {rd:>3} {pkg} #{iid} [{pn}] {expect.get(key, '?'):<14} "
          f"{' + '.join(x for x in old if x)} → {' + '.join(x for x in new if x)}")
assert {d[7] for d in diffs} == set(expect), (
    "정본과 달라진 행이 재검 정정 대상과 같지 않다 — 정본에 아직 반영하지 않았거나(apply_miss_review_1117.py --apply), "
    "정본이 다른 이유로 바뀌었다")
assert all(d[0] == "val" for d in diffs), "재검 사진은 전부 검증셋이어야 한다"

gname = "part_groups_v11_811.csv"
gh, grows = load(SRC / gname)
touched = 0
for g in grows:
    key = (g["package"], g["part_no"])
    if key not in label_delta:
        continue
    c = Counter()
    for part in (g.get("라벨요약") or "").split(","):
        part = part.strip()
        if part:
            lab, _, n = part.rpartition(" ")
            c[lab.strip()] += int(n)
    before = g["라벨요약"]
    c.update(label_delta[key])
    assert all(v >= 0 for v in c.values()), (key, dict(c))
    c = +c
    g["라벨요약"] = ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))
    touched += 1
    print(f"  그룹표 {g['package']} {g['part_no']} [{g['split']}]: {before} → {g['라벨요약']}")
assert touched == len(label_delta), "라벨요약을 고칠 부품을 그룹표에서 못 찾았다"

for sp in ("train", "val", "test"):
    dist = Counter(r["label"] for r in out[sp][1])
    assert set(dist) <= USE5, dist
    print(f"{sp}: {len(out[sp][1])}행 · " + " · ".join(f"{k} {dist.get(k, 0)}" for k in ("정상", "기공", "크레이터 크랙", "용락", "과볼록")))

if not WRITE:
    print("\n(표만 출력 — 파일 미변경. --write 로 manifests_v11_811c/ 생성)")
    sys.exit(0)

OUT.mkdir(exist_ok=True)
for sp, (header, rows) in out.items():
    save(OUT / f"{sp}_manifest.csv", header, rows)
save(OUT / "part_groups_v11_811c.csv", gh, grows)

# ── 검증: 쓴 파일만 읽어 ──
for sp in ("train", "test"):   # 재검 사진이 없는 분할은 바이트까지 같아야 한다
    assert (OUT / f"{sp}_manifest.csv").read_bytes() == (SRC / f"{sp}_manifest.csv").read_bytes(), f"{sp}: 원본과 다르다"
_, a = load(SRC / "val_manifest.csv")
_, b = load(OUT / "val_manifest.csv")
assert len(a) == len(b)
n_chg = 0
for x, y in zip(a, b):
    assert {k: v for k, v in x.items() if k not in TRIPLE} == {k: v for k, v in y.items() if k not in TRIPLE}, "라벨 밖 열이 바뀌었다"
    n_chg += triple(x) != triple(y)
assert n_chg == len(expect), (n_chg, len(expect))
print(f"\n검증 통과: train · test 는 원본과 바이트 동일 · val 은 {n_chg}행의 라벨 3열만 다르다 → {OUT}")
