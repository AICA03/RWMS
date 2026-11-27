# -*- coding: utf-8 -*-
"""현장 데이터셋 v2 생성 — v1 시험셋에서 검증셋 14부품을 분리한다 (10-18 팀장 결정).

입력: dataset_v1 (make_dataset_v1.py 산출). 원본·라벨은 건드리지 않는다.
규칙:
- 분리는 부품 단위(5장 묶음). 같은 부품이 검증·시험에 갈라지면 안 된다.
- 용락 또는 기타(클래스 외)를 포함한 부품은 시험셋 고정 — 희귀 클래스는 비율과 무관하게
  시험셋에 남긴다 (Intel 분할 때 희귀 클래스 고정 배치 원칙과 동일).
- 나머지에서 결함 보유 부품과 전부-정상 부품을 비례 층화해 시드 42로 14부품 추출.
- 검증셋은 반복 평가 전용. 학습에 넣지 않는다. 시험셋 봉인(평가 1회성)은 그대로 유지.
- 전제: 이 분리는 시험셋으로 평가가 1건도 돌기 전에 1회만 한다 (10-18, 김광수 제로샷 전 확인).

산출: dataset_v2\\{test,val,train}\\images\\*.jpg + 매니페스트 3개 + SHA256SUMS.txt
"""
import csv
import hashlib
import os
import random
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\data\field_20261015"
SRC = os.path.join(ROOT, "dataset_v1")
OUT = os.path.join(ROOT, "dataset_v2")
VAL_PARTS = 14
SEED = 42

test_rows = list(csv.DictReader(open(os.path.join(SRC, "test_manifest.csv"), encoding="utf-8-sig")))
train_rows = list(csv.DictReader(open(os.path.join(SRC, "train_manifest.csv"), encoding="utf-8-sig")))

parts = {}
for r in test_rows:
    parts.setdefault(r["part_no"], []).append(r)

def labels_of(rs):
    out = set()
    for r in rs:
        out.add(r["label"])
        if r["label2"]:
            out.add(r["label2"])
    out.discard("정상")
    return out

fixed, defect_pool, normal_pool = [], [], []
for p in sorted(parts):
    labs = labels_of(parts[p])
    if "용락" in labs or "기타" in labs:
        fixed.append(p)
    elif labs:
        defect_pool.append(p)
    else:
        normal_pool.append(p)

n_def = round(VAL_PARTS * len(defect_pool) / (len(defect_pool) + len(normal_pool)))
rng = random.Random(SEED)
val_parts = sorted(rng.sample(defect_pool, n_def) + rng.sample(normal_pool, VAL_PARTS - n_def))

splits = {"test": [], "val": [], "train": train_rows}
for p in sorted(parts):
    dst = "val" if p in val_parts else "test"
    for r in parts[p]:
        r = dict(r)
        r["split"] = dst
        splits[dst].append(r)

cols = ["file", "split", "source", "package", "id", "orig_file", "part_no", "label", "label2",
        "memo", "crop_used", "crop", "orig_w", "orig_h", "out_w", "out_h", "labeler"]
src_of = {"test": "test", "val": "test", "train": "train"}  # val 이미지의 v1 원위치는 test
for split in ("test", "val", "train"):
    os.makedirs(os.path.join(OUT, split, "images"), exist_ok=True)
    splits[split].sort(key=lambda m: (m["source"], int(m["id"])))
    for m in splits[split]:
        shutil.copy2(os.path.join(SRC, src_of[split], "images", m["file"]),
                     os.path.join(OUT, split, "images", m["file"]))
    with open(os.path.join(OUT, "%s_manifest.csv" % split), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(splits[split])

# 무결성 봉인
lines = []
for split in ("test", "val", "train"):
    for m in splits[split]:
        p = os.path.join(OUT, split, "images", m["file"])
        lines.append(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + split + "/images/" + m["file"])
    p = os.path.join(OUT, "%s_manifest.csv" % split)
    lines.append(hashlib.sha256(open(p, "rb").read()).hexdigest() + "  " + "%s_manifest.csv" % split)
open(os.path.join(OUT, "SHA256SUMS.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

def summarize(rs):
    n = {}
    for r in rs:
        for lab in ([r["label"]] + ([r["label2"]] if r["label2"] else [])):
            n[lab] = n.get(lab, 0) + 1
    return " · ".join("%s %d" % kv for kv in sorted(n.items(), key=lambda kv: -kv[1]))

print("시험셋 고정(용락·기타):", " ".join(fixed))
print("검증셋 부품 %d개 (결함 %d + 정상 %d):" % (len(val_parts), n_def, VAL_PARTS - n_def), " ".join(val_parts))
for split in ("test", "val", "train"):
    ps = {m["part_no"] for m in splits[split] if m["part_no"]}
    print("%s: %d장 / %s부품 — %s" % (split, len(splits[split]), len(ps) if ps else "-", summarize(splits[split])))
