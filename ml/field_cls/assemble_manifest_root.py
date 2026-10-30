# -*- coding: utf-8 -*-
"""통합 매니페스트 → 파드 매니페스트 루트 조립 — 이미지는 기존 dataset_vN 의 물리 파일에 심볼릭 링크.

10/30 데이터셋 개편(manifests_v23456: v2·v3 평가분 560장이 train 으로 이동)으로 매니페스트의
split 과 물리 폴더의 split 이 달라졌다. 파일명(접두사가 판별 고유)으로 물리 파일을 찾아
<out>/<split>/images/<file> 링크를 만들고 매니페스트를 복사한다 — 이후 make_stretch_copies.py ·
build_cls_dataset.py · eval_field_cls.py 가 보통의 dataset_vN 루트처럼 쓴다.

사용법 (파드):
  python3 assemble_manifest_root.py --manifests /data/field_cls/manifests_v23456 \
      --out /data/field_cls/dataset_v23456 \
      --roots /data/field_cls/dataset_v2 /data/field_cls/dataset_v3 /data/field_cls/dataset_v4 \
              /data/field_cls/dataset_v5 /data/field_cls/dataset_v6 --splits train val

같은 파일명이 두 루트에 있으면 중단. 매니페스트에 있는데 못 찾은 파일은 목록을 찍고 중단(종료 1).
"""
from __future__ import annotations

import argparse
import csv
import os
import shutil
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifests", required=True, help="{split}_manifest.csv 가 있는 폴더")
    ap.add_argument("--out", required=True)
    ap.add_argument("--roots", nargs="+", required=True, help="물리 이미지가 있는 dataset_vN 루트들")
    ap.add_argument("--splits", nargs="+", default=["train", "val"])
    args = ap.parse_args()

    index = {}
    for root in args.roots:
        for split in ("train", "val", "test"):
            d = os.path.join(root, split, "images")
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                if f in index:
                    sys.exit("같은 파일명이 두 곳에 있음: %s / %s" % (index[f], os.path.join(d, f)))
                index[f] = os.path.join(d, f)
    print("물리 파일 색인 %d장 (%s)" % (len(index), " ".join(os.path.basename(r) for r in args.roots)))

    missing = []
    for split in args.splits:
        src_csv = os.path.join(args.manifests, "%s_manifest.csv" % split)
        with open(src_csv, encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        out_dir = os.path.join(args.out, split, "images")
        os.makedirs(out_dir, exist_ok=True)
        n_new = 0
        for r in rows:
            src = index.get(r["file"])
            if src is None:
                missing.append("%s/%s" % (split, r["file"]))
                continue
            dst = os.path.join(out_dir, r["file"])
            if not os.path.lexists(dst):
                os.symlink(os.path.abspath(src), dst)
                n_new += 1
        shutil.copy2(src_csv, os.path.join(args.out, "%s_manifest.csv" % split))
        print("%s: 매니페스트 %d행 · 링크 신규 %d · 누락 %d"
              % (split, len(rows), n_new, sum(1 for m in missing if m.startswith(split + "/"))))

    if missing:
        print("누락 파일 %d개 — 먼저 올려야 한다:" % len(missing))
        for m in missing[:30]:
            print("  " + m)
        sys.exit(1)
    print("조립 완료: %s" % args.out)


if __name__ == "__main__":
    main()
