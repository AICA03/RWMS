# -*- coding: utf-8 -*-
# v8 = v7 평가셋 동결 + 8차 전량 train 고정 (11-06 팀장 승인)
# 재분할 아님: manifests_v7 을 그대로 읽어 val/test 는 바이트 동일 사본, train 에만 8차를 덧붙인다.
# 8차(field_20261103): 라인 160부품(dh 112 RH · sw 48 LH) 800장 + 폐기장 낱장 13장 = 813장, 전부 train.
# 근거: 결함 위주 의도 수집(정상-only 0) · A/B 두 트랙 고도화 중 평가셋 불변 유지 · 편입 효과를 같은 val 825 로 직접 측정.
import csv
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DATA = Path(r"C:/data/field_20261103")
HERE = Path(__file__).resolve().parent
V7 = HERE / "manifests_v7"
OUT = HERE / "manifests_v8"
USE5 = ["정상", "기공", "크레이터 크랙", "용락", "과볼록"]
RH_PKGS = {"labeling_iphone13_dh_1103"}  # 8차: dh 아이폰13 = RH, sw 13Pro = LH, 폐기장 = 구분 없음(관례상 LH 폴백)
MCOLS = ["split", "round", "source", "package", "id", "file", "part_no", "side",
         "label", "label2", "label3", "crop", "boxes", "labeler"]
GCOLS = ["round", "package", "part_no", "split", "n", "side", "판정", "분할풀", "실사용_id", "라벨요약"]


def load(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


labels = {(r["package"], int(r["id"])): r for r in load(DATA / "labels_final_1103_1107.csv")}
usable = {k for k, r in labels.items() if r["label"] in USE5}

new_man, new_grp, grouped = [], [], set()
for g in load(DATA / "part_groups.csv"):
    pkg = g["package"]
    use = [i for i in [int(x) for x in (g.get("실사용_id") or "").split()]
           if labels[(pkg, i)]["label"] in USE5]
    grouped |= {(pkg, i) for i in use}
    if not use:
        continue
    side = "RH" if pkg in RH_PKGS else "LH"
    new_grp.append({"round": "8차", "package": pkg, "part_no": g["part_no"], "split": "train",
                    "n": len(use), "side": side, "판정": g.get("판정", ""),
                    "분할풀": "학습 고정(8차 전량 — 11-06)", "실사용_id": " ".join(map(str, use)),
                    "라벨요약": g.get("라벨요약", "")})
    for i in use:
        r = labels[(pkg, i)]
        new_man.append({"split": "train", "round": "8차", "source": "field_20261103", "package": pkg,
                        "id": i, "file": r["file"], "part_no": g["part_no"], "side": side,
                        "label": r["label"], "label2": r.get("label2", ""),
                        "label3": r.get("label3", ""), "crop": r.get("crop", ""),
                        "boxes": r.get("boxes", ""), "labeler": r.get("labeler", "")})

assert grouped == usable, f"그룹 밖 실사용 사진 {len(usable - grouped)}장 — 8차는 전수 그룹/낱장이어야 함"
assert len(new_man) == 813, len(new_man)

OUT.mkdir(exist_ok=True)
v7_train = load(V7 / "train_manifest.csv")
dup = {(r["package"], str(r["id"])) for r in v7_train} & {(r["package"], str(r["id"])) for r in new_man}
assert not dup, f"v7 train 과 (package,id) 충돌 {len(dup)}건"
with open(OUT / "train_manifest.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=MCOLS)
    w.writeheader()
    w.writerows(v7_train)
    w.writerows(new_man)
for name in ("val_manifest.csv", "test_manifest.csv"):
    shutil.copyfile(V7 / name, OUT / name)   # 평가셋 바이트 동일
with open(OUT / "part_groups_v8.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=GCOLS)
    w.writeheader()
    w.writerows(load(V7 / "part_groups_v7.csv"))
    w.writerows(new_grp)

# ── 검증·보고 ──
chk = {n.split("_")[0]: len(load(OUT / f"{n}_manifest.csv")) for n in ("train", "val", "test")}
assert chk == {"train": len(v7_train) + 813, "val": 825, "test": 720}, chk
for name in ("val_manifest.csv", "test_manifest.csv"):
    assert (V7 / name).read_bytes() == (OUT / name).read_bytes(), f"{name} 불일치"
tr = Counter(r["label"] for r in load(OUT / "train_manifest.csv"))
tot = sum(tr.values()); dfc = tot - tr["정상"]
print(f"manifests_v8: {chk} · 그룹표 {len(load(OUT / 'part_groups_v8.csv'))}행 (v7 + 8차 {len(new_grp)})")
print(f"train: " + " · ".join(f"{c} {tr.get(c, 0)}" for c in USE5)
      + f" | 계 {tot} · 결함 {dfc}({dfc/tot*100:.1f}%) · {tr['정상']/dfc:.2f}:1")
aux = Counter(r[k] for r in new_man for k in ("label2", "label3") if r[k])
print(f"8차 편입분: 813장(라인 800 + 폐기장 13) · 160부품 train 고정 · 보조 발생 {dict(aux)}")
