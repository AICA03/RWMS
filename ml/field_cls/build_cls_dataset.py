# -*- coding: utf-8 -*-
"""매니페스트 → ultralytics 분류 폴더 구조 생성 + 정합 검증 집계.

사용법 (파드):
  python3 build_cls_dataset.py --src /data/field_cls/dataset_v2 --out /data/field_cls/ds_v2 \
      --train train --val val
  # v2+v3 병합: --src 를 여러 개 주면 train/val 을 순서대로 합친다
  python3 build_cls_dataset.py --src /data/field_cls/dataset_v2 /data/field_cls/dataset_v3 \
      --out /data/field_cls/ds_v23

이미지는 복사하지 않고 심볼릭 링크로 만든다. 매핑 밖 라벨은 제외하고 건수를 출력한다.
출력 구조: out/train/<class>/파일, out/val/<class>/파일 (ultralytics classify 규격)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from field_labels import LABEL_TO_CLASS  # noqa: E402


def load_manifest(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def link_split(src_root, split, out_root, stats, excluded, multihot, aux_unmapped):
    manifest = os.path.join(src_root, "%s_manifest.csv" % split)
    img_dir = os.path.join(src_root, split, "images")
    rows = load_manifest(manifest)
    n_linked = 0
    for r in rows:
        label = r["label"].strip()
        cls = LABEL_TO_CLASS.get(label)
        if cls is None:
            excluded.setdefault(label, []).append(r["file"])
            continue
        src = os.path.join(img_dir, r["file"])
        if not os.path.isfile(src):
            raise FileNotFoundError("매니페스트에 있는데 파일이 없음: %s" % src)
        dst_dir = os.path.join(out_root, split, cls)
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, r["file"])
        if not os.path.lexists(dst):
            os.symlink(os.path.abspath(src), dst)
        stats.setdefault(split, {}).setdefault(cls, 0)
        stats[split][cls] += 1
        # 멀티-핫 (트랙 B): 주+보조 라벨 전부 1 — 보조가 매핑 밖(제외 클래스)이면 버리고 집계
        flags = {c: 0 for c in LABEL_TO_CLASS.values()}
        flags[cls] = 1
        for k in ("label2", "label3"):
            aux = (r.get(k) or "").strip()
            if not aux:
                continue
            ac = LABEL_TO_CLASS.get(aux)
            if ac is None:
                aux_unmapped[aux] = aux_unmapped.get(aux, 0) + 1
            else:
                flags[ac] = 1
        multihot.append({"file": r["file"], "split": split, **flags})
        n_linked += 1
    return n_linked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", nargs="+", required=True, help="dataset_vN 루트 (복수면 병합)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--splits", nargs="+", default=["train", "val"])
    args = ap.parse_args()

    stats, excluded, multihot, aux_unmapped = {}, {}, [], {}
    for split in args.splits:
        # 빈 클래스도 폴더를 만든다 — 없으면 ultralytics 내부 val 의 클래스 인덱스가
        # 모델(전 클래스)과 어긋나 로그의 top1 이 엉터리로 찍힌다 (우리 하네스는 무관)
        for cls in LABEL_TO_CLASS.values():
            os.makedirs(os.path.join(args.out, split, cls), exist_ok=True)
        for src in args.src:
            n = link_split(src, split, args.out, stats, excluded, multihot, aux_unmapped)
            print("%s ← %s: %d장 연결" % (split, src, n))

    # 멀티-핫 사이드카 (트랙 B 학습용 — train_field_cls --multilabel 이 읽는다)
    cls_cols = sorted(LABEL_TO_CLASS.values())
    with open(os.path.join(args.out, "multihot.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "split"] + cls_cols)
        w.writeheader()
        w.writerows(multihot)
    n_multi = sum(1 for m in multihot if sum(m[c] for c in cls_cols) > 1)
    print("multihot.csv %d행 (복수 클래스 %d장, 보조 매핑 외 %s)" % (
        len(multihot), n_multi, aux_unmapped or "없음"))

    print(json.dumps(stats, ensure_ascii=False, indent=1))
    if excluded:
        for label, files in excluded.items():
            print("제외(매핑 외) %s: %d장" % (label, len(files)))
    with open(os.path.join(args.out, "build_stats.json"), "w", encoding="utf-8") as f:
        json.dump({"stats": stats, "excluded": {k: len(v) for k, v in excluded.items()},
                   "aux_unmapped": aux_unmapped},
                  f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
