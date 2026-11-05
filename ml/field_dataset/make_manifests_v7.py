# -*- coding: utf-8 -*-
# v7 전역 분할 — manifests_v7 생성 (11-05 팀장 승인안, 시드 42 결정론)
# 규칙: 2~7차 · 5클래스 · 부품(그룹) 단위 · 평가 후보 = 4~7차 분할풀 중
#       {작업누락/편용접 보유 제외 · 실사용 정확히 5장(완전한 제품 단위)}
#       고정 학습 = 2차 전체·3차 전체·폐기장·해체 생존자·불완전 부품·비그룹 사진
#       쿼터(val,test) = 과볼록(10,9 전용·스필오버 금지·val>test 보정)·용락(30,25)·크랙(40,35)·기공(50,45)·정상only(35,30)
#       층화 = 클래스 채움 시 (차수, LH/RH) 라운드로빈 · val 825 = 165부품×5 · test 720 = 144부품×5
# 주의: rng 호출 순서가 분할을 결정한다 — 로직 수정 시 승인 표와 재대조할 것.
# 다중 결함(보조 라벨)은 부품 '보유' 판정에 포함돼 쿼터에 반영됨. 학습·채점 방식은 별도 결정(HANDOFF 11/5).
import csv, random, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DATA = Path(r"C:/data")
USE5 = ["정상", "기공", "크레이터 크랙", "용락", "과볼록"]
DEF4 = ["과볼록", "용락", "크레이터 크랙", "기공"]  # 새 희귀 순서 (11-05 실측)
EXCL = {"작업 누락", "편용접"}
QUOTA = {"과볼록": (10, 9), "용락": (30, 25), "크레이터 크랙": (40, 35), "기공": (50, 45)}
NORMAL_Q = (35, 30)  # 정상-only 부품 (val, test)
SEED = 42

ROUNDS = [
    ("2차", "field_20261015", "merged_labels.csv", False),
    ("3차", "field_20261020", "merged_labels.csv", False),
    ("4차", "field_20261022", "merged_labels.csv", True),
    ("5차", "field_20261027", "merged_labels.csv", True),
    ("6차", "field_20261029", "merged_labels.csv", True),
    ("7차", "field_20261102", "labels_final_1102_2121.csv", True),
]
RH_PKGS = {"labeling_iphone13_dh_1022", "labeling_iphone13_dh_1027", "labeling_iphone13_dh_1029",
           "labeling_iphone13_dh_1102", "labeling_iphone13pro_sungwoo",
           "labeling_iphone13pro_sungwoo_1020", "labeling_iphone13pro_sungwoo_boryu_1020"}


def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


parts = []          # 분할 대상 부품
train_photos = Counter()  # 고정 학습 사진 (클래스별)
train_parts_fixed = 0
for coll, folder, lcsv, eval_ok in ROUNDS:
    labels = {(r["package"], int(r["id"])): r for r in load(DATA / folder / lcsv)}
    grouped = set()
    for g in load(DATA / folder / "part_groups.csv"):
        pkg = g.get("package") or "labeling_iphone13pro_sungwoo"
        use = [int(x) for x in (g.get("실사용_id") or "").split()]
        use = [i for i in use if labels[(pkg, i)]["label"] in USE5]  # 5클래스 실사용만
        grouped |= {(pkg, i) for i in use}
        if not use:
            continue
        labs = Counter()
        aux = set()
        has_excl = False
        for i in use:
            r = labels[(pkg, i)]
            labs[r["label"]] += 1
            aux |= {r.get("label2", ""), r.get("label3", "")}
            if r["label"] in EXCL or (aux & EXCL):
                has_excl = True
        # 평가 자격: 분할 풀 + 제외 클래스 없음 + 실사용 정확히 5장(완전한 제품 단위 — 11-05 팀장 규칙)
        pool_ok = eval_ok and (g.get("분할풀") or "") == "분할 풀" and not has_excl and len(use) == 5
        rec = {"round": coll, "pkg": pkg, "no": g["part_no"], "ids": use, "c": labs,
               "classes": {c for c in DEF4 if labs.get(c, 0) or c in aux},
               "side": "RH" if pkg in RH_PKGS else "LH", "set": None}
        if pool_ok:
            parts.append(rec)
        else:
            train_parts_fixed += 1
            train_photos.update(labs)
    # 비그룹 사진(2차 DSLR·소민 등) → 학습
    for (pkg, i), r in labels.items():
        if (pkg, i) not in grouped and r["label"] in USE5:
            train_photos[r["label"]] += 1

rng = random.Random(SEED)
assigned = {"val": [], "test": []}


def fill(cands, n, dst):
    # (차수, side) 층화 라운드로빈
    strata = defaultdict(list)
    for p in cands:
        strata[(p["round"], p["side"])].append(p)
    for lst in strata.values():
        rng.shuffle(lst)
    keys = sorted(strata)
    taken = 0
    while taken < n and any(strata[k] for k in keys):
        for k in keys:
            if taken >= n:
                break
            if strata[k]:
                p = strata[k].pop()
                p["set"] = dst
                assigned[dst].append(p)
                taken += 1
    return taken


for c in DEF4:  # 희귀 우선
    vq, tq = QUOTA[c]
    for dst, q in (("val", vq), ("test", tq)):
        cands = [p for p in parts if p["set"] is None and c in p["classes"]]
        got = fill(cands, q, dst)
        if got < q:
            print(f"!! {c} {dst} 쿼터 미달 {got}/{q}")
    if c == "과볼록":
        # 과볼록은 스필오버 금지: 미배정 과볼록 보유 부품은 전부 학습 고정 (val>test 통제)
        for p in parts:
            if p["set"] is None and "과볼록" in p["classes"]:
                p["set"] = "train"
        # 사진 수 기준 val > test 보정 (필요 시 양쪽 1부품 스왑)
        def ob_photos(dst):
            return sum(p["c"].get("과볼록", 0) + (1 if "과볼록" not in p["c"] else 0) * 0
                       for p in assigned[dst] if "과볼록" in p["classes"])
        while ob_photos("val") <= ob_photos("test"):
            v_min = min((p for p in assigned["val"] if "과볼록" in p["classes"]),
                        key=lambda p: p["c"].get("과볼록", 0))
            t_max = max((p for p in assigned["test"] if "과볼록" in p["classes"]),
                        key=lambda p: p["c"].get("과볼록", 0))
            if t_max["c"].get("과볼록", 0) <= v_min["c"].get("과볼록", 0):
                break
            v_min["set"], t_max["set"] = "test", "val"
            assigned["val"].remove(v_min); assigned["test"].remove(t_max)
            assigned["val"].append(t_max); assigned["test"].append(v_min)
# 정상-only
for dst, q in (("val", NORMAL_Q[0]), ("test", NORMAL_Q[1])):
    cands = [p for p in parts if p["set"] is None and not p["classes"]]
    fill(cands, q, dst)
for p in parts:
    if p["set"] is None:
        p["set"] = "train"

for dst in ("val", "test"):
    n = sum(sum(p["c"].values()) for p in assigned[dst])
    assert n % 5 == 0, f"{dst} {n}장 — 5의 배수 아님"
    assert all(sum(p["c"].values()) == 5 for p in assigned[dst]), f"{dst}에 5장 아닌 부품"

# ── 보고 표 ──
def photo_dist(ps):
    c = Counter()
    for p in ps:
        c.update(p["c"])
    return c

sets = {"train": [p for p in parts if p["set"] == "train"], "val": assigned["val"], "test": assigned["test"]}
print(f"시드 {SEED} · 평가 후보 풀 {len(parts)}부품 · 고정 학습 {train_parts_fixed}부품 + 비그룹 사진 {sum(train_photos.values()) - sum(sum(p['c'].values()) for p in []) }장 중 일부")
print("\n== 사진 수 (클래스별, 셋 내 비중 %) ==")
header = ["셋"] + USE5 + ["합계", "결함", "결함비중", "정상:결함"]
print(" | ".join(header))
tr = photo_dist(sets["train"]) + train_photos
all_d = Counter()
for name, dist in (("train(고정+풀잔여)", tr), ("val", photo_dist(sets["val"])), ("test", photo_dist(sets["test"]))):
    all_d.update(dist)
    tot = sum(dist.values())
    dfc = tot - dist.get("정상", 0)
    cells = [f"{dist.get(c, 0)} ({dist.get(c, 0)/tot*100:.1f}%)" for c in USE5]
    print(name + " | " + " | ".join(cells) + f" | {tot} | {dfc} | {dfc/tot*100:.1f}% | {dist.get('정상',0)/dfc:.2f}:1")
tot = sum(all_d.values()); dfc = tot - all_d["정상"]
print("전체 | " + " | ".join(f"{all_d[c]} ({all_d[c]/tot*100:.1f}%)" for c in USE5) + f" | {tot} | {dfc} | {dfc/tot*100:.1f}% | {all_d['정상']/dfc:.2f}:1")
print("\n결함 내 구성비(%): " + " / ".join(
    name + " " + ", ".join(f"{c} {photo_distx.get(c,0)/max(1,(sum(photo_distx.values())-photo_distx.get('정상',0)))*100:.0f}"
                            for c in USE5[1:])
    for name, photo_distx in (("train", tr), ("val", photo_dist(sets["val"])), ("test", photo_dist(sets["test"])))))

for dst in ("val", "test"):
    ps = sets[dst]
    print(f"\n== {dst}: 부품 {len(ps)} · 사진 {sum(sum(p['c'].values()) for p in ps)} ==")
    print("  클래스 보유 부품:", {c: sum(1 for p in ps if c in p["classes"]) for c in DEF4},
          "· 정상-only", sum(1 for p in ps if not p["classes"]))
    print("  차수:", dict(Counter(p["round"] for p in ps)), "· 측면:", dict(Counter(p["side"] for p in ps)))
print(f"\ntrain 부품(풀 잔여): {len(sets['train'])} · 차수 {dict(Counter(p['round'] for p in sets['train']))}")

# ── 보조 라벨(다중 결함) 커버리지 ──
print("\n== 다중 결함(보조 라벨) 커버리지 ==")
ROUND_CSV = {c: (f, l) for c, f, l, _ in ROUNDS}
part_set = {}
for dst, ps in sets.items():
    for p in ps:
        part_set[(p["round"], p["pkg"], p["no"])] = dst
aux_stat = {"train": Counter(), "val": Counter(), "test": Counter()}
multi_cnt = Counter()
for coll, folder, lcsv, _ in ROUNDS:
    labels = {(r["package"], int(r["id"])): r for r in load(DATA / folder / lcsv)}
    for g in load(DATA / folder / "part_groups.csv"):
        pkg = g.get("package") or "labeling_iphone13pro_sungwoo"
        dst = part_set.get((coll, pkg, g["part_no"]), "train")
        for i in [int(x) for x in (g.get("실사용_id") or "").split()]:
            r = labels[(pkg, i)]
            auxs = [r.get(k, "") for k in ("label2", "label3") if r.get(k, "").strip()]
            if auxs and r["label"] in USE5:
                multi_cnt[dst] += 1
                for a in auxs:
                    aux_stat[dst][a] += 1
for dst in ("train", "val", "test"):
    print(f"{dst}: 복수 라벨 사진 {multi_cnt[dst]} · 보조 발생 {dict(aux_stat[dst].most_common())}")

# ── manifests_v7 출력 ──
import os
OUT = Path(__file__).resolve().parent / "manifests_v7"
os.makedirs(OUT, exist_ok=True)
man_rows = {"train": [], "val": [], "test": []}
grp_rows = []
for coll, folder, lcsv, eval_ok in ROUNDS:
    labels = {(r["package"], int(r["id"])): r for r in load(DATA / folder / lcsv)}
    grouped = set()
    for g in load(DATA / folder / "part_groups.csv"):
        pkg = g.get("package") or "labeling_iphone13pro_sungwoo"
        use = [i for i in [int(x) for x in (g.get("실사용_id") or "").split()]
               if labels[(pkg, i)]["label"] in USE5]
        grouped |= {(pkg, i) for i in use}
        if not use:
            continue
        dst = part_set.get((coll, pkg, g["part_no"]), "train")
        side = "RH" if pkg in RH_PKGS else "LH"
        grp_rows.append({"round": coll, "package": pkg, "part_no": g["part_no"], "split": dst,
                         "n": len(use), "side": side, "판정": g.get("판정", ""),
                         "분할풀": g.get("분할풀", ""), "실사용_id": " ".join(map(str, use)),
                         "라벨요약": g.get("라벨요약", "")})
        for i in use:
            r = labels[(pkg, i)]
            man_rows[dst].append({"split": dst, "round": coll, "source": folder, "package": pkg,
                                  "id": i, "file": r["file"], "part_no": g["part_no"], "side": side,
                                  "label": r["label"], "label2": r.get("label2", ""),
                                  "label3": r.get("label3", ""), "crop": r.get("crop", ""),
                                  "boxes": r.get("boxes", ""), "labeler": r.get("labeler", "")})
    for (pkg, i), r in labels.items():
        if (pkg, i) not in grouped and r["label"] in USE5:
            side = "RH" if pkg in RH_PKGS else "LH"
            man_rows["train"].append({"split": "train", "round": coll, "source": folder, "package": pkg,
                                      "id": i, "file": r["file"], "part_no": "", "side": side,
                                      "label": r["label"], "label2": r.get("label2", ""),
                                      "label3": r.get("label3", ""), "crop": r.get("crop", ""),
                                      "boxes": r.get("boxes", ""), "labeler": r.get("labeler", "")})

MCOLS = ["split", "round", "source", "package", "id", "file", "part_no", "side",
         "label", "label2", "label3", "crop", "boxes", "labeler"]
for dst, rows_ in man_rows.items():
    with open(OUT / f"{dst}_manifest.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MCOLS)
        w.writeheader()
        w.writerows(rows_)
with open(OUT / "part_groups_v7.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["round", "package", "part_no", "split", "n", "side",
                                      "판정", "분할풀", "실사용_id", "라벨요약"])
    w.writeheader()
    w.writerows(grp_rows)
chk = {d: len(r) for d, r in man_rows.items()}
assert chk["val"] == 825 and chk["test"] == 720, f"승인 표와 불일치: {chk}"
print(f"\nmanifests_v7 생성: {chk} (합 {sum(chk.values())}) · 그룹표 {len(grp_rows)}행 → {OUT}")
