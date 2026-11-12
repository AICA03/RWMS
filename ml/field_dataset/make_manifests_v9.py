# -*- coding: utf-8 -*-
r"""manifests_v9 = manifests_v8c(그대로) + 9·10·11차 증분 편입 — 평가셋에도 넣는다(11-12 팀장 결정).

사용법: python make_manifests_v9.py --ratio 0.2 0.2            (표만 출력 — 파일을 쓰지 않는다)
        python make_manifests_v9.py --ratio 0.2 0.2 --write    (manifests_v9/ 생성)

⚠️ **비율은 팀장 결정 사항이고 11-12 현재 미확정이다** — 그래서 기본값을 두지 않고 --ratio (검증 몫, 시험 몫)를
반드시 받는다. 추천안 6:2:2 = `--ratio 0.2 0.2`, 팀장이 비교를 요청한 8:1:1 = `--ratio 0.1 0.1`.
과볼록 묶음 3등분도 추천안의 일부다. 결정 전에는 --write 로 만든 산출물을 깃·노션에 올리지 않는다.

- v8c 의 분할 소속은 한 장도 옮기지 않는다(train 6,842 · val 820 · test 720 행을 그대로 싣는다).
- 9~11차의 평가 후보 = 그룹표 '분할 풀' + 실사용 정확히 5장(완전한 부품). 그 밖은 학습 고정:
  불완전 부품(10차 dh 1번 — 4장) · 메모로 지정한 낱장(11차 dh #146·#147 「-> train셋으로」).
- 배분: 부품을 가장 희귀한 보유 클래스(과볼록 → 용락 → 크레이터 크랙 → 기공 → 정상-only, v7 순서)로 묶고,
  묶음마다 (차수, RH/LH) 층에 **비례 배분**해 검증·시험 몫을 뽑는다(시드 42 결정론).
  몫 = 묶음 부품 수 × RATIO(검증, 시험). 과볼록 묶음만 3등분(검증이 시험보다 적지 않게).
  v7 의 라운드로빈은 층마다 같은 수를 뽑아서, 층 크기가 67~195부품으로 다른 9~11차에 쓰면 작은 층(10차 LH)이
  평가셋으로 쏠리고 학습에 17부품만 남는다(11-12 실측) → 층 크기에 비례하게 바꿨다.
- side 는 패키지명의 RH/LH 로 정한다(9차 갤럭시 = RH — 기기로는 못 정한다).
- 9~11차 합본의 package 값에는 labeling_ 접두사가 없다. 매니페스트·그룹표에는 2~8차와 같게 붙여 싣는다
  (= 라벨링 패키지 폴더 이름).
- 다음 차수부터는 검증·시험이 찼으므로 전량 학습 편입이 기본이다(팀장: 볼륨이 차면 학습에만).
"""
from __future__ import annotations

import csv
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DATA = Path(r"C:/data")
HERE = Path(__file__).resolve().parent
V8C = HERE / "manifests_v8c"
OUT = HERE / "manifests_v9"
USE5 = ["정상", "기공", "크레이터 크랙", "용락", "과볼록"]
DEF4 = ["과볼록", "용락", "크레이터 크랙", "기공"]  # 희귀 순서 (v7 과 같다)
assert "--ratio" in sys.argv, "--ratio <검증 몫> <시험 몫> 이 필요하다 (예: --ratio 0.2 0.2)"
_i = sys.argv.index("--ratio")
RATIO = (float(sys.argv[_i + 1]), float(sys.argv[_i + 2]))   # 9~11차 평가 후보 부품 중 (검증, 시험) 몫 — 나머지는 학습
SEED = 42
ROUNDS = [
    ("9차", "field_20261106", "labels_final_1106_1872_v2.csv"),
    ("10차", "field_20261109", "labels_final_1109_1526.csv"),
    ("11차", "field_20261111", "labels_final_1111_1494.csv"),
]
MCOLS = ["split", "round", "source", "package", "id", "file", "part_no", "side",
         "label", "label2", "label3", "crop", "boxes", "labeler"]
GCOLS = ["round", "package", "part_no", "split", "n", "side", "판정", "분할풀", "실사용_id", "라벨요약"]


def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


parts = []     # 9~11차 부품·낱장 전부 (set = None 이면 평가 후보)
labels_of = {}
for rd, folder, lcsv in ROUNDS:
    labels = {(r["package"], int(r["id"])): r for r in load(DATA / folder / lcsv)}
    labels_of[rd] = labels
    grouped = set()
    for g in load(DATA / folder / "part_groups.csv"):
        pkg = g["package"]
        use = [i for i in [int(x) for x in (g.get("실사용_id") or "").split()]
               if labels[(pkg, i)]["label"] in USE5]
        grouped |= {(pkg, i) for i in use}
        if not use:
            continue
        labs = Counter(labels[(pkg, i)]["label"] for i in use)
        aux = {labels[(pkg, i)].get(k, "") for i in use for k in ("label2", "label3")}
        classes = [c for c in DEF4 if labs.get(c, 0) or c in aux]
        pool_ok = g["분할풀"] == "분할 풀" and len(use) == 5
        parts.append({"round": rd, "folder": folder, "pkg": pkg, "no": g["part_no"], "ids": use, "c": labs,
                      "classes": classes, "tier": classes[0] if classes else "정상-only",
                      "side": "RH" if "_RH_" in pkg else "LH", "g": g,
                      "set": None if pool_ok else "train"})
    left = [(k, r["label"]) for k, r in labels.items() if k not in grouped and r["label"] in USE5]
    assert not left, f"{rd}: 그룹표 밖 실사용 사진 {len(left)}장 {left[:5]}"

rng = random.Random(SEED)


def fill(cands, n, dst):
    """(차수, side) 층 크기에 비례해 n 부품을 dst 에 넣는다 (나머지는 소수부가 큰 층부터)."""
    strata = defaultdict(list)
    for p in cands:
        strata[(p["round"], p["side"])].append(p)
    keys = sorted(strata)
    for k in keys:
        rng.shuffle(strata[k])
    share = {k: n * len(strata[k]) / len(cands) for k in keys} if cands else {}
    take = {k: int(share[k]) for k in keys}
    for k in sorted(keys, key=lambda k: (-(share[k] - take[k]), k))[:n - sum(take.values())]:
        take[k] += 1
    for k in keys:
        for _ in range(take[k]):
            strata[k].pop()["set"] = dst
    return sum(take.values())


quota = {}
for tier in DEF4 + ["정상-only"]:
    n = sum(1 for p in parts if p["set"] is None and p["tier"] == tier)
    vq, tq = ((n + 2) // 3, (n + 1) // 3) if tier == "과볼록" else (round(n * RATIO[0]), round(n * RATIO[1]))
    quota[tier] = (n, vq, tq)
    for dst, q in (("val", vq), ("test", tq)):
        got = fill([p for p in parts if p["set"] is None and p["tier"] == tier], q, dst)
        assert got == q, (tier, dst, got, q)
for p in parts:
    if p["set"] is None:
        p["set"] = "train"

# ── 검증 ──
for dst in ("val", "test"):
    assert all(len(p["ids"]) == 5 and p["g"]["분할풀"] == "분할 풀" for p in parts if p["set"] == dst)
keys = [(p["round"], p["pkg"], p["no"]) for p in parts]
assert len(keys) == len(set(keys)), "부품 키 중복"

base = {sp: load(V8C / f"{sp}_manifest.csv") for sp in ("train", "val", "test")}
new = {"train": [], "val": [], "test": []}
new_grp = []
for p in parts:
    pkg_out = "labeling_" + p["pkg"]
    labels = labels_of[p["round"]]
    new_grp.append({"round": p["round"], "package": pkg_out, "part_no": p["no"], "split": p["set"],
                    "n": len(p["ids"]), "side": p["side"], "판정": p["g"]["판정"], "분할풀": p["g"]["분할풀"],
                    "실사용_id": " ".join(map(str, p["ids"])), "라벨요약": p["g"]["라벨요약"]})
    for i in p["ids"]:
        r = labels[(p["pkg"], i)]
        new[p["set"]].append({"split": p["set"], "round": p["round"], "source": p["folder"], "package": pkg_out,
                              "id": i, "file": r["file"], "part_no": p["no"], "side": p["side"],
                              "label": r["label"], "label2": r.get("label2", ""), "label3": r.get("label3", ""),
                              "crop": r.get("crop", ""), "boxes": r.get("boxes", ""), "labeler": r.get("labeler", "")})
old_keys = {(r["package"], str(r["id"])) for rows in base.values() for r in rows}
assert not old_keys & {(r["package"], str(r["id"])) for rows in new.values() for r in rows}, "v8c 와 (package,id) 충돌"
old_parts = {r["part_no"] for r in load(V8C / "part_groups_v8c.csv")}
assert not old_parts & {g["part_no"] for g in new_grp}, "v8c 와 part_no 충돌"


# ── 보고 표 ──
def dist(rows):
    return Counter(r["label"] for r in rows)


def line(name, rows):
    d = dist(rows)
    tot = sum(d.values())
    dfc = tot - d["정상"]
    return "%s | %s | %d | 결함 %d (%.1f%%)" % (name, " | ".join("%s %d" % (c, d[c]) for c in USE5), tot, dfc,
                                              100.0 * dfc / tot)


print("9~11차 평가 후보 %d부품 · 학습 고정 %d건(불완전 부품·낱장) · 시드 %d · 몫(검증, 시험) = %s" % (
    sum(q[0] for q in quota.values()), sum(1 for p in parts if p["g"]["분할풀"] != "분할 풀" or len(p["ids"]) != 5),
    SEED, RATIO))
print("묶음별 후보 → (검증, 시험):", {t: "%d → (%d, %d)" % q for t, q in quota.items()})
print("\n== 사진 수 (주 라벨) ==")
for sp in ("train", "val", "test"):
    print(line("v8c %s" % sp, base[sp]))
    print(line("  + 9~11차", new[sp]))
    print(line("  = v9 %s" % sp, base[sp] + new[sp]))
tot = {sp: len(base[sp]) + len(new[sp]) for sp in new}
print("v9 비율(사진): " + " · ".join("%s %d (%.1f%%)" % (sp, n, 100.0 * n / sum(tot.values())) for sp, n in tot.items()))

v8c_grp = load(V8C / "part_groups_v8c.csv")
print("\n== 부품 수 ==")
for sp in ("val", "test"):
    old_n = sum(1 for g in v8c_grp if g["split"] == sp and g["n"] not in ("0", ""))
    add = [p for p in parts if p["set"] == sp]
    print("%s: v8c %d + %d = %d부품 · 추가분 클래스 보유 %s · 정상-only %d" % (
        sp, old_n, len(add), old_n + len(add),
        {c: sum(1 for p in add if c in p["classes"]) for c in DEF4}, sum(1 for p in add if not p["classes"])))
    print("   추가분 차수×side:", dict(sorted(Counter((p["round"], p["side"]) for p in add).items())))
tr = [p for p in parts if p["set"] == "train"]
print("train 추가: %d건(부품·낱장) · 차수×side %s" % (len(tr), dict(sorted(Counter((p["round"], p["side"]) for p in tr).items()))))
aux = {sp: sum(1 for r in new[sp] if r["label2"] or r["label3"]) for sp in new}
print("보조 라벨 있는 사진(추가분):", aux)

if "--write" not in sys.argv:
    print("\n(표만 출력했다 — 파일을 쓰려면 --write)")
    raise SystemExit(0)

OUT.mkdir(exist_ok=True)
for sp in ("train", "val", "test"):
    with open(OUT / f"{sp}_manifest.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MCOLS)
        w.writeheader()
        w.writerows(base[sp])
        w.writerows(new[sp])
with open(OUT / "part_groups_v9.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=GCOLS)
    w.writeheader()
    w.writerows(v8c_grp)
    w.writerows(new_grp)
# v8c 부분이 그대로인지 다시 읽어 확인한다
for sp in ("train", "val", "test"):
    back = load(OUT / f"{sp}_manifest.csv")
    assert back[:len(base[sp])] == base[sp], f"{sp}: v8c 행이 달라졌다"
print("\nmanifests_v9 생성:", {sp: tot[sp] for sp in tot}, "· 그룹표", len(v8c_grp) + len(new_grp), "행")
