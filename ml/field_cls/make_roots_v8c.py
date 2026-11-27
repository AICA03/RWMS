# -*- coding: utf-8 -*-
"""dataset_v7·dataset_v8add 추출본의 매니페스트에 manifests_v8c 라벨을 입힌 사본을 만든다 (이미지는 건드리지 않는다).

ds_v8c 빌드·평가용이다. 서버에서는 <루트>c/<split>_manifest.csv 로 두고 <split>/images 는 원래 루트의
폴더로 심볼릭 링크하면 build_cls_dataset.py · eval_field_cls.py 가 보통의 dataset_vN 루트처럼 쓴다.

- 대조 키 = (package, id). v8c 에 없는 행(재검 삭제분)은 뺀다. 라벨 3열만 바꾸고 나머지 열은 그대로.
- 검증: 분할별 키 집합과 클래스 분포가 manifests_v8c 와 정확히 같아야 한다(다르면 중단).

사용: python make_roots_v8c.py --v8c ml/field_dataset/manifests_v8c \
          --roots C:/data/dataset_v7 C:/data/dataset_v8add --out C:/data/dataset_v8c_roots
"""
from __future__ import annotations

import argparse
import csv
import os
from collections import Counter


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rdr = csv.DictReader(f)
        return rdr.fieldnames[:], list(rdr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--v8c", required=True, help="manifests_v8c 폴더")
    ap.add_argument("--roots", nargs="+", required=True, help="dataset_vN 추출본 루트들")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    for split in ("train", "val", "test"):
        _, new = load(os.path.join(args.v8c, "%s_manifest.csv" % split))
        new = {(r["package"], r["id"]): r for r in new}
        seen, dist, n_chg, n_drop = set(), Counter(), 0, 0
        for root in args.roots:
            src = os.path.join(root, "%s_manifest.csv" % split)
            if not os.path.isfile(src):
                continue
            fields, rows = load(src)
            kept = []
            for r in rows:
                key = (r["package"], r["id"])
                n = new.get(key)
                if n is None:
                    n_drop += 1
                    continue
                assert key not in seen, "키 중복: %s" % (key,)
                seen.add(key)
                n_chg += r["label"].strip() != n["label"].strip()
                r["label"], r["label2"], r["label3"] = n["label"], n["label2"], n["label3"]
                dist[r["label"]] += 1
                kept.append(r)
            if not rows:
                continue
            dst_dir = os.path.join(args.out, os.path.basename(os.path.normpath(root)) + "c")
            os.makedirs(dst_dir, exist_ok=True)
            with open(os.path.join(dst_dir, "%s_manifest.csv" % split), "w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=fields)
                w.writeheader()
                w.writerows(kept)
            print("  %s/%s_manifest.csv: %d행 → %d행" % (os.path.basename(dst_dir), split, len(rows), len(kept)))
        want = Counter(r["label"] for r in new.values())
        assert seen == set(new), "%s: v8c %d행 중 %d행만 추출본에서 찾았다" % (split, len(new), len(seen))
        assert dist == want, "%s: 클래스 분포 불일치 %s vs %s" % (split, dict(dist), dict(want))
        print("%s: %d행 (삭제분 제외 %d · 주 라벨 변경 %d) — v8c 와 일치 %s" % (
            split, len(seen), n_drop, n_chg, dict(want.most_common())))


if __name__ == "__main__":
    main()
