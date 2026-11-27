# -*- coding: utf-8 -*-
"""정상:결함 비율 데이터셋 생성 — ds_v234bal{33,50,66,75} (10/28 팀장 확정 5점 곡선용).

5점 곡선 = 신규 4점(아래) + 기준선(정상 83.2%, 측정 완료). 산출물은 장수가 아니라
**비율(정상:결함 배수)** — 데이터가 늘어도 같은 비율 규칙을 적용할 수 있게 한다(팀장 지시).
1단계 = 정상 vs 결함 비율, 2단계(후속) = 결함 클래스 간 비율.

규칙:
  - 결함(전 클래스)은 전량 유지. v2 정상(143)도 전량 유지.
  - v3·v4 정상만 source(기기·세대) 비례 층화 샘플링으로 줄여
    정상:결함 = 0.5:1(33%) / 1:1(50%) / 2:1(66%) / 3:1(75%) 네 셋을 만든다.
  - 누적 확장(nested): 33% 선택분 ⊂ 50% ⊂ 66% ⊂ 75% — 층 내 셔플 prefix 방식.
  - 시드 고정(문자열 시드, 층별 독립), 선택 결과는 balance_train_{N}.csv 로 기록.
  - val 은 세 셋 모두 전체 410장 동일(ds_v234 와 같음).

사용법 (파드, /data/field_cls 에서 · 멱등):
  python3 make_balance_sets.py                       # 원본 크롭 → ds_v234bal{33,50,66,75}
  python3 make_balance_sets.py --img-root dataset_v234pad --out-prefix ds_v234padbal
  python3 make_balance_sets.py --img-root dataset_v234str --out-prefix ds_v234strbal

**선택은 언제나 원본 3개 매니페스트로만 한다** — `--img-root` 는 이미지 링크 경로만 바꾼다.
그래서 "같은 파일 선택, 다른 픽셀"이 구조적으로 보장된다(가로세로비 4-arm 을 균형셋 위에서
돌릴 때 필요). 사본 루트는 파일명이 원본과 같아야 한다(make_letterbox/stretch_copies 규약).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from field_labels import LABEL_TO_CLASS  # noqa: E402

BASE = "/data/field_cls"
SRCS = [
    (os.path.join(BASE, "dataset_v2"), "v2"),
    (os.path.join(BASE, "dataset_v3"), "v3"),
    (os.path.join(BASE, "dataset_v4"), "v4"),
]
LEVELS = {33: 0.5, 50: 1.0, 66: 2.0, 75: 3.0}  # 레벨(정상 비중 %) → 정상/결함 배수
SEED_TAG = "bal42"
IMG_ROOT = None  # --img-root 지정 시 이미지만 이 루트에서 링크


def load_rows(split):
    rows = []
    for root, gen in SRCS:
        with open(os.path.join(root, "%s_manifest.csv" % split), encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                cls = LABEL_TO_CLASS.get(r["label"].strip())
                if cls is None:
                    continue
                rows.append({"file": r["file"], "src_root": IMG_ROOT or root, "gen": gen,
                             "source": r.get("source", gen), "cls": cls})
    return rows


def link(row, split, out_root):
    src = os.path.join(row["src_root"], split, "images", row["file"])
    if not os.path.isfile(src):
        raise FileNotFoundError(src)
    dst_dir = os.path.join(out_root, split, row["cls"])
    dst = os.path.join(dst_dir, row["file"])
    if not os.path.lexists(dst):
        os.symlink(os.path.abspath(src), dst)


def main():
    global IMG_ROOT
    ap = argparse.ArgumentParser()
    ap.add_argument("--img-root", help="이미지만 이 루트에서 링크 (예: dataset_v234pad). "
                                       "선택 자체는 항상 원본 매니페스트 기준")
    ap.add_argument("--out-prefix", default="ds_v234bal", help="출력 폴더 접두사")
    ap.add_argument("--list-prefix", default="balance_train_", help="선택 내역 CSV 접두사")
    args = ap.parse_args()
    if args.img_root:
        IMG_ROOT = os.path.join(BASE, args.img_root) if not os.path.isabs(args.img_root) \
            else args.img_root

    train = load_rows("train")
    val = load_rows("val")
    defects = [r for r in train if r["cls"] != "good"]
    good_v2 = [r for r in train if r["cls"] == "good" and r["gen"] == "v2"]
    good_v34 = [r for r in train if r["cls"] == "good" and r["gen"] != "v2"]
    n_def = len(defects)

    # 층별 셔플 (결정적) — 층 = source 값
    strata = {}
    for r in good_v34:
        strata.setdefault(r["source"], []).append(r)
    for key in strata:
        strata[key].sort(key=lambda r: r["file"])
        random.Random("%s:%s" % (SEED_TAG, key)).shuffle(strata[key])
    total_v34 = len(good_v34)

    prev_quota = {k: 0 for k in strata}
    for level in sorted(LEVELS):
        target_good = int(round(LEVELS[level] * n_def))
        need = target_good - len(good_v2)
        if need < 0:
            raise SystemExit("v2 정상(%d)만으로 목표(%d) 초과" % (len(good_v2), target_good))
        if need > total_v34:
            raise SystemExit("v3+v4 정상(%d) < 필요(%d)" % (total_v34, need))
        # 층 비례 배분 (최대 잔여법) + 전 레벨 이상 보장(누적 확장)
        quota = {}
        rema = []
        used = 0
        for key, rows in strata.items():
            exact = need * len(rows) / float(total_v34)
            q = int(exact)
            quota[key] = q
            used += q
            rema.append((exact - q, key))
        rema.sort(reverse=True)
        for _, key in rema[: need - used]:
            quota[key] += 1
        for key in quota:
            quota[key] = max(quota[key], prev_quota[key])
            quota[key] = min(quota[key], len(strata[key]))
        picked = []
        for key, rows in strata.items():
            picked.extend(rows[: quota[key]])
        prev_quota = quota

        out_root = os.path.join(BASE, "%s%d" % (args.out_prefix, level))
        sel = defects + good_v2 + picked
        for split in ("train", "val"):
            for cls in LABEL_TO_CLASS.values():
                os.makedirs(os.path.join(out_root, split, cls), exist_ok=True)
        for r in sel:
            link(r, "train", out_root)
        for r in val:
            link(r, "val", out_root)

        with open(os.path.join(BASE, "%s%d.csv" % (args.list_prefix, level)), "w", newline="",
                  encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["file", "gen", "source", "cls"])
            w.writeheader()
            for r in sorted(sel, key=lambda r: r["file"]):
                w.writerow({k: r[k] for k in ("file", "gen", "source", "cls")})
        n_good = len(good_v2) + len(picked)
        print("bal%d: train %d = 정상 %d(%.1f%%) + 결함 %d · v3+v4 샘플 %d/%d · val %d" % (
            level, len(sel), n_good, 100.0 * n_good / len(sel), n_def,
            len(picked), total_v34, len(val)))
        with open(os.path.join(out_root, "build_stats.json"), "w", encoding="utf-8") as f:
            json.dump({"level": level, "train_total": len(sel), "good": n_good,
                       "defect": n_def, "sampled_v34": len(picked),
                       "quota": quota}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
