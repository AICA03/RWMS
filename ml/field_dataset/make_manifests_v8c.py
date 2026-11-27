# -*- coding: utf-8 -*-
r"""manifests_v8c = manifests_v8 의 분할 동결 라벨 패치본 (11-11, 재검 정정 반영 — 재분할 아님).

- 분할 소속(어느 사진이 train/val/test 인가)은 v8 에서 한 장도 옮기지 않는다.
- 각 행의 라벨(label·label2·label3)만 정정 반영된 차수 정본 CSV 로 갱신한다.
- 라벨이 사용 5클래스를 떠난 사진(재검 '삭제 요망' — 부품 단위 28건 → 59장)만 행을 떨군다.
- part_groups_v8c: 떨어진 사진을 실사용에서 빼고(n·실사용_id), 라벨요약은 라벨 이동분만 가감.
- 산출: manifests_v8c/{train,val,test}_manifest.csv + part_groups_v8c.csv + 검증 리포트 출력.

근거: 전역 재분할 트리거(다중 결함 처리 확정)는 미충족 — 라벨 정정 배포만 수행(팀장 11-11).
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
V8 = HERE / "manifests_v8"
OUT = HERE / "manifests_v8c"
DATA = Path(r"C:/data")
USE5 = {"정상", "기공", "크레이터 크랙", "용락", "과볼록"}

ROUNDS = {
    "2차": ("field_20261015", "merged_labels.csv"),
    "3차": ("field_20261020", "merged_labels.csv"),
    "4차": ("field_20261022", "merged_labels.csv"),
    "5차": ("field_20261027", "merged_labels.csv"),
    "6차": ("field_20261029", "merged_labels.csv"),
    "7차": ("field_20261102", "labels_final_1102_2121.csv"),
    "8차": ("field_20261103", "labels_final_1103_1107.csv"),
}


def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        rdr = csv.DictReader(f)
        return rdr.fieldnames[:], list(rdr)


def save(p, header, rows):
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        w.writerows({h: r.get(h, "") for h in header} for r in rows)


masters = {}
for rd, (folder, name) in ROUNDS.items():
    path = DATA / folder / name
    assert path.exists(), f"정본 없음: {path}"
    _, rows = load(path)
    masters[rd] = {(r["package"], int(r["id"])): r for r in rows}

OUT.mkdir(exist_ok=True)
dropped = []            # (split, round, package, id, part_no, 원라벨→)
moved = Counter()       # (old, new) 라벨 이동
label_delta = {}        # (package, part_no) → Counter 라벨요약 가감
counts = {}
for name in ("train", "val", "test"):
    header, rows = load(V8 / f"{name}_manifest.csv")
    kept = []
    for r in rows:
        src = masters[r["round"]][(r["package"], int(r["id"]))]
        old = r["label"]
        new = src["label"]
        key = (r["package"], r["part_no"])
        if new not in USE5:
            dropped.append((name, r["round"], r["package"], r["id"], r["part_no"], old))
            label_delta.setdefault(key, Counter())
            label_delta[key][old] -= 1
            label_delta[key][new] += 1
            continue
        if new != old:
            moved[(old, new)] += 1
            label_delta.setdefault(key, Counter())
            label_delta[key][old] -= 1
            label_delta[key][new] += 1
        r["label"], r["label2"], r["label3"] = new, src.get("label2", ""), src.get("label3", "")
        kept.append(r)
    save(OUT / f"{name}_manifest.csv", header, kept)
    counts[name] = (len(rows), len(kept))

# part_groups_v8c
gh, grows = load(V8 / "part_groups_v8.csv")
drop_by_part = Counter((d[2], d[4]) for d in dropped)
for g in grows:
    key = (g["package"], g["part_no"])
    if key in drop_by_part:
        gone = {int(d[3]) for d in dropped if (d[2], d[4]) == key}
        remain = [i for i in [int(x) for x in (g.get("실사용_id") or "").split()] if i not in gone]
        g["실사용_id"] = " ".join(map(str, remain))
        g["n"] = str(len(remain))
        if not remain:
            g["판정"] = "삭제(재검 샘플 단위 — 11-10)"
    if key in label_delta:
        c = Counter()
        for part in (g.get("라벨요약") or "").split(","):
            part = part.strip()
            if part:
                lab, _, n = part.rpartition(" ")
                c[lab.strip()] += int(n)
        c.update(label_delta[key])
        c = +c
        g["라벨요약"] = ", ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))
save(OUT / "part_groups_v8c.csv", gh, grows)

# ── 검증·보고 ──
print("manifests_v8c (분할 동결 라벨 패치):")
for name, (before, after) in counts.items():
    print(f"  {name}: {before} → {after} (삭제 {before - after})")
drop_split = Counter(d[0] for d in dropped)
assert counts["val"][1] == 825 - drop_split.get("val", 0)
assert counts["test"][1] == 720 - drop_split.get("test", 0)
assert len(dropped) == sum(b - a for b, a in counts.values())
print("라벨 이동(구→신):", {f"{a}→{b}": n for (a, b), n in moved.most_common()})
print(f"행 삭제 {len(dropped)}장 (부품 {len(drop_by_part)}개): ", dict(drop_split))
for name in ("train", "val", "test"):
    _, rows = load(OUT / f"{name}_manifest.csv")
    dist = Counter(r["label"] for r in rows)
    assert set(dist) <= USE5, dist
    print(f"  {name} 분포: " + " · ".join(f"{k} {dist.get(k, 0)}" for k in
          ("정상", "기공", "크레이터 크랙", "용락", "과볼록")))
# 분할 동결 증명: v8c 의 모든 (package,id) 가 v8 같은 split 에 있던 것
for name in ("train", "val", "test"):
    v8ids = {(r["package"], r["id"]) for r in load(V8 / f"{name}_manifest.csv")[1]}
    v8cids = {(r["package"], r["id"]) for r in load(OUT / f"{name}_manifest.csv")[1]}
    assert v8cids <= v8ids, f"{name}: 분할 밖 사진 유입"
print("분할 동결 검증: v8c ⊆ v8 (split 별) — 통과")
