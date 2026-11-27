# -*- coding: utf-8 -*-
r"""manifests_v11_622 · manifests_v11_811 = manifests_v8c(그대로) + 9·10·11차 증분 편입 — 평가셋에도 넣는다(11-12 팀장 결정).

사용법: python make_manifests_v11.py --split 622            (표만 출력 — 파일을 쓰지 않는다)
        python make_manifests_v11.py --split 811 --write    (manifests_v11_811/ 생성)

✅ **11-13 팀장 확정: 「데이터셋 811」(manifests_v11_811/)이 현행 분할이다.** 「데이터셋 622」(manifests_v11_622/)는
비율을 고르려고 함께 만든 실험 기록으로 남긴다(11-12 생성 당시에는 두 벌 모두 실험용이었다).
버전 번호는 들어 있는 마지막 차수다(v7 = 2~7차 · v8 = 2~8차 · v11 = 2~11차). 11-12 에 v9 라는 이름으로 만들어
올렸다가 같은 날 v11 로 이름만 바꿨다(내용 동일 — 깃 a10c015 의 manifests_v9_622 · _811 이 이것이다).

분할을 두 벌 만든다(11-12 팀장 결정): 6:2:2 = 9~11차 평가 후보 부품의 (검증, 시험) 몫 0.2 · 0.2, 8:1:1 = 0.1 · 0.1.
**811 의 검증·시험은 622 의 검증·시험 안에서만 뽑는다(포함 구조).** 따로 뽑으면 811 시험에 새로 들어가는 83부품
가운데 48부품이 622 의 학습에 들어가(11-12 실측) 두 분할의 모델을 같은 시험셋에서 비교할 수 없다.
포함 구조에서는 811 의 검증·시험이 두 분할 공통의 평가셋이다. 622 에만 있는 검증·시험 부품은 811 의 학습이므로
811 로 학습한 모델의 평가에는 쓰지 못한다.

- v8c 의 분할 소속은 한 장도 옮기지 않는다(train 6,842 · val 820 · test 720 행을 그대로 싣는다).
- 9~11차의 평가 후보 = 그룹표 '분할 풀' + 실사용 정확히 5장(완전한 부품). 그 밖은 학습 고정:
  불완전 부품(10차 dh 1번 — 4장) · 메모로 지정한 낱장(11차 dh #146·#147 「-> train셋으로」).
- 배분: 부품을 가장 희귀한 보유 클래스(과볼록 → 용락 → 크레이터 크랙 → 기공 → 정상-only, v7 순서)로 묶고,
  묶음마다 (차수, RH/LH) 층에 **비례 배분**해 검증·시험 몫을 뽑는다(시드 42 결정론).
  몫 = 묶음 부품 수 × RATIO(검증, 시험). 과볼록 묶음도 비율대로다(11-12 팀장 결정 — 3등분하지 않는다).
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
USE5 = ["정상", "기공", "크레이터 크랙", "용락", "과볼록"]
DEF4 = ["과볼록", "용락", "크레이터 크랙", "기공"]  # 희귀 순서 (v7 과 같다)
# 9~11차 평가 후보 부품 중 (검증, 시험) 몫 — 나머지는 학습. 넓은 것이 먼저다(뒤의 것은 앞의 검증·시험 안에서만 뽑는다)
SPLITS = {"622": (0.2, 0.2), "811": (0.1, 0.1)}
assert "--split" in sys.argv, "--split 622 | 811 이 필요하다"
NAME = sys.argv[sys.argv.index("--split") + 1]
RATIO = SPLITS[NAME]
OUT = HERE / f"manifests_v11_{NAME}"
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


def fill(cands, n, name, dst):
    """(차수, side) 층 크기에 비례해 n 부품을 분할 name 의 dst 에 넣는다 (나머지는 소수부가 큰 층부터)."""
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
            strata[k].pop()[name] = dst
    return sum(take.values())


quota = {}
prev = None    # 바로 앞(더 넓은) 분할 — 있으면 그 분할의 같은 dst 안에서만 뽑는다
for name, ratio in SPLITS.items():
    for p in parts:
        p[name] = p["set"]
    for tier in DEF4 + ["정상-only"]:
        n = sum(1 for p in parts if p["set"] is None and p["tier"] == tier)
        vq, tq = round(n * ratio[0]), round(n * ratio[1])
        quota[name, tier] = (n, vq, tq)
        for dst, q in (("val", vq), ("test", tq)):
            got = fill([p for p in parts if p[name] is None and p["tier"] == tier
                        and (prev is None or p[prev] == dst)], q, name, dst)
            assert got == q, (name, tier, dst, got, q)
    for p in parts:
        if p[name] is None:
            p[name] = "train"
    prev = name
quota = {t: q for (nm, t), q in quota.items() if nm == NAME}
for p in parts:
    assert p["811"] in ("train", p["622"]), "811 의 검증·시험이 622 의 같은 분할 밖으로 나갔다"
    p["set"] = p[NAME]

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
    print(line("  = v11 %s" % sp, base[sp] + new[sp]))
tot = {sp: len(base[sp]) + len(new[sp]) for sp in new}
print("v11 비율(사진): " + " · ".join("%s %d (%.1f%%)" % (sp, n, 100.0 * n / sum(tot.values())) for sp, n in tot.items()))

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
with open(OUT / f"part_groups_v11_{NAME}.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=GCOLS)
    w.writeheader()
    w.writerows(v8c_grp)
    w.writerows(new_grp)
# v8c 부분이 그대로인지 다시 읽어 확인한다
for sp in ("train", "val", "test"):
    back = load(OUT / f"{sp}_manifest.csv")
    assert back[:len(base[sp])] == base[sp], f"{sp}: v8c 행이 달라졌다"
print("\n%s 생성:" % OUT.name, {sp: tot[sp] for sp in tot}, "· 그룹표", len(v8c_grp) + len(new_grp), "행")
