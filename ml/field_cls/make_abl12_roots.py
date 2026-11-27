# -*- coding: utf-8 -*-
"""앞 차수 제거 실험(11-25 팀장 지시) 서버 루트 매니페스트 만들기 — 학습 2-11 · 3-11 · 4-11 · 5-11차 · 검증 = 그룹핑된 12차.

  python ml/field_cls/make_abl12_roots.py --out C:/data/abl12_roots
산출(매니페스트만 · 이미지는 서버에서 링크 — srv_build_abl12.sh):
  abl12_all/train_manifest.csv  2~11차 12,183행(811c 의 train · val · test 추출본 행 + round 열) · abl12_all/image_src.tsv(파일 → 서버 원래 이미지 경로)
  abl12_r{2..7}/train_manifest.csv  round ≥ r 인 행 · val_manifest.csv 는 머리만 (6 · 7 은 11-25 18:5x 팀장 추가)
  abl12_sub{50,75}/train_manifest.csv  학습 곡선(11-25 팀장 승인) — 2~11차를 차수별로 부품 단위 무작위 50% · 75%(시드 42 · 부품 번호 없는
      낱장은 사진 하나가 한 묶음) · 차수 · 기기 비율은 그대로 두고 양만 줄인다
  abl12_val12/val_manifest.csv  12차 1,620행(dataset_v12add 추출본 행 · split=val · part_no = 11-25 확정 그룹) · train_manifest.csv 는 머리만
검사: 추출본 행이 깃 manifests_v12_val12 와 (package, id) 1:1 이고 라벨 · 원본 파일 이름이 같다.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
MAN = os.path.join(HERE, "..", "field_dataset", "manifests_v12_val12")
# (로컬 추출본 매니페스트 — 서버와 SHA256 같음 11-25 확인, 서버 루트, split, 서버 이미지 폴더)
SOURCES = [
    ("C:/data/dataset_v8c_roots/dataset_v7c/train_manifest.csv", "dataset_v7/train/images"),
    ("C:/data/dataset_v11c_roots/dataset_v7cc/val_manifest.csv", "dataset_v7/val/images"),
    ("C:/data/dataset_v8c_roots/dataset_v7c/test_manifest.csv", "dataset_v7/test/images"),
    ("C:/data/dataset_v8c_roots/dataset_v8addc/train_manifest.csv", "dataset_v8add/train/images"),
    ("C:/data/dataset_v11add/811/train_manifest.csv", "dataset_v11add/images"),
    ("C:/data/dataset_v11c_roots/811c/val_manifest.csv", "dataset_v11add/images"),
    ("C:/data/dataset_v11add/811/test_manifest.csv", "dataset_v11add/images"),
]
V12 = "C:/data/dataset_v12add/all/train_manifest.csv"
ROUNDS = (2, 3, 4, 5, 6, 7)
SUBSETS = (50, 75)
SUB_SEED = 42


def read(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(p, cols, rows):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="C:/data/abl12_roots")
    out = ap.parse_args().out

    git = {(r["package"], r["id"]): r for r in read(os.path.join(MAN, "train_manifest.csv"))}
    rows, src, cols = [], [], None
    for path, imgdir in SOURCES:
        for r in read(path):
            g = git[(r["package"], r["id"])]
            assert (r["label"], r["label2"], r["label3"], r["orig_file"]) == (g["label"], g["label2"], g["label3"], g["file"]), r["file"]
            cols = cols or list(r.keys()) + ["round"]
            rows.append({**r, "split": "train", "round": g["round"]})
            src.append((r["file"], imgdir + "/" + r["file"]))
    assert len(rows) == len(git) == 12183 and len({r["file"] for r in rows}) == 12183
    write(os.path.join(out, "abl12_all", "train_manifest.csv"), cols, rows)
    with open(os.path.join(out, "abl12_all", "image_src.tsv"), "w", encoding="utf-8", newline="") as f:
        f.writelines("%s\t%s\n" % s for s in src)
    for r0 in ROUNDS:
        sub = [r for r in rows if int(r["round"].rstrip("차")) >= r0]
        write(os.path.join(out, "abl12_r%d" % r0, "train_manifest.csv"), cols, sub)
        write(os.path.join(out, "abl12_r%d" % r0, "val_manifest.csv"), cols, [])
        print("abl12_r%d (%d-11차) train %d · 주 라벨 %s" % (r0, r0, len(sub), dict(Counter(r["label"] for r in sub).most_common())))

    import random
    for pctn in SUBSETS:
        rng = random.Random(SUB_SEED)
        sub = []
        for rd in sorted({r["round"] for r in rows}, key=lambda s: int(s.rstrip("차"))):
            rs = [r for r in rows if r["round"] == rd]
            parts = {}
            for r in rs:  # 부품 단위로 뽑는다 — 같은 부품 사진이 반만 들어가는 일이 없게
                parts.setdefault(r["part_no"].strip() or "single:" + r["file"], []).append(r)
            keys = sorted(parts)
            rng.shuffle(keys)
            want, got = len(rs) * pctn / 100.0, 0
            for k in keys:
                if got >= want:
                    break
                sub += parts[k]
                got += len(parts[k])
        write(os.path.join(out, "abl12_sub%d" % pctn, "train_manifest.csv"), cols, sub)
        write(os.path.join(out, "abl12_sub%d" % pctn, "val_manifest.csv"), cols, [])
        print("abl12_sub%d (2~11차 %d%%) train %d · 차수별 %s · 주 라벨 %s" % (
            pctn, pctn, len(sub), dict(sorted(Counter(r["round"] for r in sub).items(), key=lambda kv: int(kv[0].rstrip("차")))),
            dict(Counter(r["label"] for r in sub).most_common())))

    vgit = {(r["package"], r["id"]): r for r in read(os.path.join(MAN, "val_manifest.csv"))}
    val = []
    for r in read(V12):
        g = vgit[(r["package"], r["id"])]
        assert (r["label"], r["label2"], r["label3"], r["orig_file"]) == (g["label"], g["label2"], g["label3"], g["file"])
        val.append({**r, "split": "val", "part_no": g["part_no"]})
    vcols = list(read(V12)[0].keys())
    assert len(val) == len(vgit) == 1620
    write(os.path.join(out, "abl12_val12", "val_manifest.csv"), vcols, val)
    write(os.path.join(out, "abl12_val12", "train_manifest.csv"), vcols, [])
    print("abl12_val12 val %d (부품 %d) · 주 라벨 %s" % (len(val), len({r["part_no"] for r in val}),
                                                      dict(Counter(r["label"] for r in val).most_common())))
    oc = [r for r in rows if r["label"] == "과볼록"]
    print("학습 과볼록(주 라벨) %d · 차수별 %s" % (len(oc), dict(sorted(Counter(r["round"] for r in oc).items()))))


if __name__ == "__main__":
    main()
