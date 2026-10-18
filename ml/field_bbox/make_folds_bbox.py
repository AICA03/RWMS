# -*- coding: utf-8 -*-
"""비드 박스 5-fold 분할 생성 — 학습셋 229장을 촬영 순서(소스별 id 연속 블록) 기준 5조각.

같은 부품이 조각에 갈라지는 것을 막기 위해 낱개 무작위가 아니라 **시간(id) 연속 블록**으로
자른다 (부품은 연속 촬영되므로 블록 경계에서만 갈라질 수 있다 — 소스당 최대 4곳, 한계로 기록).
공식 검증셋(val 70, 성우)은 fold 에 넣지 않고 모든 fold 모델의 공통 평가셋으로 쓴다.

산출: <out>/fold{k}.yaml · fold{k}_train.txt(파드 경로) · fold{k}_held.txt(파일명) — 파드 업로드용
"""
import argparse
import csv
import os

REPO_DS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "field_dataset")
POD_DATA = "/data/data/bbox_v2"


def blocks(items, k=5):
    n = len(items)
    cuts = [round(i * n / k) for i in range(k + 1)]
    return [items[cuts[i]:cuts[i + 1]] for i in range(k)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=r"C:\data\field_20261015\bbox_folds")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    rows = list(csv.DictReader(open(os.path.join(REPO_DS, "train_manifest.csv"), encoding="utf-8-sig")))
    by_src = {}
    for r in sorted(rows, key=lambda x: (x["source"], int(x["id"]))):
        by_src.setdefault(r["source"], []).append(r["file"])

    folds = [[] for _ in range(5)]
    for src, files in sorted(by_src.items()):
        for k, blk in enumerate(blocks(files)):
            folds[k].extend(blk)
        print("%s: %d장 → 블록 %s" % (src, len(files), [len(b) for b in blocks(files)]))

    for k in range(5):
        held = sorted(folds[k])
        train = sorted(f for j in range(5) if j != k for f in folds[j])
        open(os.path.join(args.out, "fold%d_held.txt" % k), "w").write("\n".join(held) + "\n")
        open(os.path.join(args.out, "fold%d_train.txt" % k), "w").write(
            "\n".join("%s/images/train/%s" % (POD_DATA, f) for f in train) + "\n")
        open(os.path.join(args.out, "fold%d.yaml" % k), "w").write(
            "path: %s\ntrain: folds/fold%d_train.txt\nval: images/val\nnames:\n  0: bead\n"
            % (POD_DATA, k))
        print("fold%d: 학습 %d · 보류 %d" % (k, len(train), len(held)))


if __name__ == "__main__":
    main()
