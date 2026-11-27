#!/bin/bash
# 누설 실측 실험 (2026-10-23) — 성우 train∩분할풀 640장(128부품×5)에서
# 부품 단위 5폴드 vs 사진 단위 5폴드. 사진 단위가 체계적으로 높으면 그 격차 = 누설.
# 배정표: /data/data/leak_fold_spec.csv (로컬 생성, 시드 42 결정론)
set -u
SRC=/data/data/bbox_v3
BASE=/data/data/leakexp
RUNS=/data/runs/bbox_v3
CODE=/data/fp_output/field_bbox
STATUS=$RUNS/status.txt

python3 - <<'PY'
import csv, os
SRC = "/data/data/bbox_v3"
BASE = "/data/data/leakexp"
spec = list(csv.DictReader(open("/data/data/leak_fold_spec.csv")))
files = sorted({r["file"] for r in spec})
for scheme in ("part", "image"):
    for k in range(5):
        d = os.path.join(BASE, "%s_f%d" % (scheme, k))
        for sub in ("images/train", "images/val", "labels/train", "labels/val"):
            os.makedirs(os.path.join(d, sub), exist_ok=True)
        val = {r["file"] for r in spec if r["scheme"] == scheme and int(r["fold"]) == k}
        for f in files:
            sp = "val" if f in val else "train"
            b = os.path.splitext(f)[0]
            for sub, name in (("images", f), ("labels", b + ".txt")):
                s = os.path.join(SRC, sub, "train", name)
                t = os.path.join(d, sub, sp, name)
                if not os.path.exists(t):
                    os.link(s, t)
        with open(os.path.join(d, "dataset.yaml"), "w") as fh:
            fh.write("path: %s\ntrain: images/train\nval: images/val\nnames:\n  0: bead\n" % d)
        print(d, "train", len(files) - len(val), "val", len(val))
PY

for SCHEME in part image; do
  for K in 0 1 2 3 4; do
    D=$BASE/${SCHEME}_f${K}
    NAME=leak_${SCHEME}_f${K}
    echo "$(date '+%F %T') start $NAME" >> "$STATUS"
    yolo detect train model=$CODE/yolo11s.pt data=$D/dataset.yaml imgsz=480 epochs=30 batch=16 \
      seed=42 patience=0 deterministic=True workers=0 project=$RUNS name=$NAME exist_ok=True \
      || { echo "$(date '+%F %T') FAIL train $NAME" >> "$STATUS"; continue; }
    python3 $CODE/diag_selection.py --weights $RUNS/$NAME/weights/last.pt --data-dir $D \
      --split val --imgsz 480 --name $NAME --out $RUNS/leak_results.csv \
      >> "$RUNS/diag_$NAME.log" 2>&1 \
      || echo "$(date '+%F %T') FAIL diag $NAME" >> "$STATUS"
    echo "$(date '+%F %T') done $NAME" >> "$STATUS"
  done
done
echo "$(date '+%F %T') LEAK_DONE" >> "$STATUS"
