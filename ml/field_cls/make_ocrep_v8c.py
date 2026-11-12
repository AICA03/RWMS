# -*- coding: utf-8 -*-
"""ds_v8c 과볼록 반복 추출 변형 — 주 라벨 과볼록만 ×N, 나머지는 그대로 (11/11 팀장 지시, 과볼록 증강 (가)안).

배수 {2, 4, 6, 8} — train 의 overconvex 를 이름만 다른 심링크로 N번 넣는다(파일 복사 없음). 학습 중 기본
증강(무작위 자르기·반전·RandAugment·지우기)이 매번 다르게 변형하므로 같은 픽셀의 단순 복제는 아니다.
다른 클래스·val/test 는 ds_v8c 와 동일. ×1 대조군은 v8c A/B 기준선 6런(같은 레시피·같은 val).

산출: ds_v8coc{2,4,6,8}/ — train(전부 + 과볼록 반복 링크 `<이름>__r<k><확장자>`) · val/test(ds_v8c 와 동일)
      · multihot.csv(ds_v8c 행 + 반복 링크 이름의 행 — train_field_cls.py 가 파일명으로 찾는다).
      서버( /data/kdh/field_cls )에서 실행.

다른 ds 에도 쓴다(11/12 데이터셋 622·811 — queue_v11_ocrep.sh): --src ds_v11_622 --mults 4 6 → ds_v11_622oc{4,6}.
"""
from __future__ import annotations

import argparse
import csv
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("--src", default="ds_v8c", help="build_cls_dataset.py 출력 폴더 이름 (BASE 아래)")
ap.add_argument("--mults", type=int, nargs="+", default=[2, 4, 6, 8], help="과볼록 배수")
args = ap.parse_args()
BASE = "/data/kdh/field_cls"
SRC = os.path.join(BASE, args.src)
REPS = {f"oc{n}": n for n in args.mults}  # 과볼록 배수
TARGET = "overconvex"
CLASSES = ["burnthrough", "crack", "good", "overconvex", "porosity"]


def links(d):
    return sorted(os.listdir(d))


with open(os.path.join(SRC, "multihot.csv"), encoding="utf-8-sig", newline="") as f:
    rdr = csv.DictReader(f)
    mh_fields, mh_rows = rdr.fieldnames, list(rdr)
mh_train = {r["file"]: r for r in mh_rows if r["split"] == "train"}
targets = links(os.path.join(SRC, "train", TARGET))
n_train = sum(len(links(os.path.join(SRC, "train", c))) for c in CLASSES)
print(f"{args.src} train {n_train} · 과볼록 {len(targets)}")

for name in sorted(REPS):
    n = REPS[name]
    out = os.path.join(BASE, f"{args.src}{name}")
    if os.path.exists(out):
        shutil.rmtree(out)
    extra = []  # (반복 링크 이름, 원본 이름)
    for split in ("train", "val", "test"):
        if not os.path.isdir(os.path.join(SRC, split)):
            continue
        for c in CLASSES:
            dst = os.path.join(out, split, c)
            os.makedirs(dst)
            for f in links(os.path.join(SRC, split, c)):
                real = os.path.realpath(os.path.join(SRC, split, c, f))
                os.symlink(real, os.path.join(dst, f))
                if split == "train" and c == TARGET:
                    stem, ext = os.path.splitext(f)
                    for k in range(2, n + 1):
                        rep = f"{stem}__r{k}{ext}"
                        os.symlink(real, os.path.join(dst, rep))
                        extra.append((rep, f))
    with open(os.path.join(out, "multihot.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=mh_fields)
        w.writeheader()
        w.writerows(mh_rows)
        w.writerows(dict(mh_train[src], file=rep) for rep, src in extra)
    n_oc = len(links(os.path.join(out, "train", TARGET)))
    assert n_oc == len(targets) * n and len(extra) == len(targets) * (n - 1), (name, n_oc, len(extra))
    tot = n_train + len(extra)
    print(f"{out}: train {tot} = 과볼록 {n_oc}(×{n}, {n_oc/tot*100:.1f}%) + 나머지 {n_train - len(targets)}"
          f" · multihot {len(mh_rows) + len(extra)}행")
