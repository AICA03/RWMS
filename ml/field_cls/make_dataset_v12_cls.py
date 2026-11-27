# -*- coding: utf-8 -*-
"""12차 수집(11/24) 라벨 CSV 병합 + 학습용 자르기 추출 — 811 + 12차 학습 실험용(11/25 팀장 "그루핑 없이 바로 학습").

입력: 라벨 도구 내보내기 CSV(패키지별 · 사람 여러 명 가능). 행마다 labeler 가 사람 이름이면 사람 라벨, `모델(…)` 이면 프리필을
받아들인 것으로 본다(11차 병합과 같은 해석). 같은 id 를 두 사람이 손댔으면 우선 라벨러(--prefer · 11/25 팀장 "광수 파일 우선")를 쓴다.
CSV 에 없는 id(라벨러가 비운 작업)는 백필하지 않는다. 라벨이 5클래스 매핑 밖(라벨 · 비드가 아닌 것 · 삭제 요망 · 편용접 · 작업 누락)이면 뺀다.
체인은 make_dataset_v11.py 와 같다: EXIF 회전 → RGB → 자르기(crop · 없으면 전체) → JPEG q95. 태그 dh12 · sw12.

  python ml/field_cls/make_dataset_v12_cls.py --out C:/data/dataset_v12add
산출: <out>/images/<태그>_<id4>.jpg · <out>/all/train_manifest.csv(열 = make_dataset_v11 과 같음 + round) · <out>/all/val_manifest.csv(빈 머리) ·
      SHA256SUMS.txt · merge_report.txt(사람/모델/겹침/제외 건수)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from collections import Counter
from multiprocessing import Pool

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from field_labels import LABEL_TO_CLASS  # noqa: E402

DATA = "C:/data/field_20261124"
# 패키지 → (태그, 원본 폴더, 라벨 CSV 목록(우선순위 낮은 것부터 · 뒤가 이김))
PKG = {
    "labeling_iphone13_RH_dh_1124": ("dh12", "iphone13_RH_dh", ["labels_신성우_RH_dh_1-1000.csv", "labels_김광수_995_1372.csv"]),
    "labeling_iphone13pro_LH_sw_1124": ("sw12", "iphone13pro_LH_sw", ["labels_김광수_1_815.csv"]),
}
CSV_DIR = os.path.join(DATA, "csv_1125")
COLS = ["file", "split", "round", "source", "package", "id", "orig_file", "part_no", "label", "label2",
        "label3", "crop_used", "crop", "orig_w", "orig_h", "out_w", "out_h", "side", "labeler"]


def is_model(labeler):
    return labeler.startswith("모델(")


def merge(pkg):
    """패키지의 CSV 들을 id 로 합친다 — 사람 행이 모델 행을 이기고, 사람끼리는 뒤 파일(우선 라벨러)이 이긴다."""
    tag, folder, files = PKG[pkg]
    rows, rep = {}, Counter()
    for name in files:
        with open(os.path.join(CSV_DIR, name), encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                i = int(r["id"])
                human = not is_model(r["labeler"])
                if i not in rows:
                    rows[i] = r
                    rep["사람" if human else "모델"] += 1
                else:
                    prev_human = not is_model(rows[i]["labeler"])
                    if human and not prev_human:
                        rows[i] = r; rep["모델→사람 교체"] += 1
                    elif human and prev_human:
                        rep["겹침(둘 다 사람 · 뒤 파일 우선)"] += 1
                        if (rows[i]["label"], rows[i]["label2"], rows[i]["label3"]) != (r["label"], r["label2"], r["label3"]):
                            rep["겹침 라벨 불일치"] += 1
                        rows[i] = r
                    # 모델 행이 사람 행을 덮지는 않는다
    return tag, folder, rows, rep


def cut(job):
    tag, folder, pkg, r, OUT = job  # 윈도우 spawn 워커라 전역 대신 인자로 받는다
    im = Image.open(os.path.join(DATA, folder, r["file"]))
    im = ImageOps.exif_transpose(im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    w0, h0 = im.size
    crop_used = bool(r["crop"].strip())
    if crop_used:
        c = json.loads(r["crop"])
        im = im.crop((round(c[0] * w0), round(c[1] * h0), round((c[0] + c[2]) * w0), round((c[1] + c[3]) * h0)))
    fname = "%s_%04d.jpg" % (tag, int(r["id"]))
    im.save(os.path.join(OUT, "images", fname), quality=95)
    return {"file": fname, "split": "train", "round": "12차", "source": tag, "package": pkg, "id": int(r["id"]),
            "orig_file": r["file"], "part_no": "", "label": r["label"].strip(), "label2": r["label2"].strip(),
            "label3": r["label3"].strip(), "crop_used": int(crop_used), "crop": r["crop"], "orig_w": w0, "orig_h": h0,
            "out_w": im.size[0], "out_h": im.size[1], "side": "RH" if tag.startswith("dh") else "LH", "labeler": r["labeler"]}


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="C:/data/dataset_v12add")
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    OUT = args.out
    os.makedirs(os.path.join(OUT, "images"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "all"), exist_ok=True)
    jobs, report = [], []
    for pkg in PKG:
        tag, folder, rows, rep = merge(pkg)
        keep, drop = [], Counter()
        for i, r in sorted(rows.items()):
            lab = r["label"].strip()
            if lab not in LABEL_TO_CLASS:
                drop[lab or "(빈 라벨)"] += 1
                continue
            keep.append(r)
        human = sum(1 for r in keep if not is_model(r["labeler"]))
        nocrop = sum(1 for r in keep if not r["crop"].strip())
        report.append("%s: 합친 행 %d(%s) → 학습 후보 %d(사람 %d · 모델 수용 %d · 자르기 없음 %d) · 제외 %s · 주 라벨 %s" % (
            tag, len(rows), dict(rep), len(keep), human, len(keep) - human, nocrop, dict(drop),
            dict(Counter(r["label"].strip() for r in keep).most_common())))
        jobs += [(tag, folder, pkg, r, OUT) for r in keep]
    for line in report:
        print(line)
    with Pool(args.workers) as pool:
        cuts = pool.map(cut, jobs, chunksize=10)
    assert len({m["file"] for m in cuts}) == len(cuts), "파일 이름 중복"
    cuts.sort(key=lambda m: (m["source"], m["id"]))
    with open(os.path.join(OUT, "all", "train_manifest.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(cuts)
    with open(os.path.join(OUT, "all", "val_manifest.csv"), "w", encoding="utf-8-sig", newline="") as f:
        csv.DictWriter(f, fieldnames=COLS).writeheader()  # 검증은 811 것 그대로 — 빈 머리만
    lines = [sha(os.path.join(OUT, "images", m["file"])) + "  images/" + m["file"] for m in cuts]
    lines.append(sha(os.path.join(OUT, "all", "train_manifest.csv")) + "  all/train_manifest.csv")
    open(os.path.join(OUT, "SHA256SUMS.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    open(os.path.join(OUT, "merge_report.txt"), "w", encoding="utf-8").write("\n".join(report) + "\n")
    print("train_manifest %d행 · 라벨 %s · SHA256SUMS %d행" % (
        len(cuts), dict(Counter(m["label"] for m in cuts).most_common()), len(lines)))


if __name__ == "__main__":
    main()
