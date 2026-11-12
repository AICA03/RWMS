# -*- coding: utf-8 -*-
"""현장 데이터셋 v11 증분 추출 — manifests_v11_622 · manifests_v11_811 의 9~11차(3,801장)만 한 번 자른다.

v11 은 v8c 행을 그대로 두고 9~11차를 편입한 것이라 2~8차 추출본(dataset_v7 · dataset_v8add)은 재사용한다.
두 분할은 사진 집합이 같고 소속만 다르므로 이미지는 한 벌(images/)만 만들고 매니페스트만 분할별로 쓴다.
체인은 make_dataset_v8.py 와 동일(EXIF 회전 → RGB → 라벨러 자르기 → JPEG q95), 태그 gx9·dh9·sw9·gx10·dh10·sw10·dh11·sw11.

- 산출: C:\\data\\dataset_v11add\\images + 622\\{train,val,test}_manifest.csv + 811\\{train,val,test}_manifest.csv
  + SHA256SUMS.txt. 기대 장수 = 622: 2,281 · 760 · 760 / 811: 3,031 · 385 · 385 (불일치 시 실패)
- 서버: dataset_v11add_<분할>/<split>_manifest.csv 를 두고 <split>/images 를 dataset_v11add/images 로 심볼릭 링크하면
  보통의 dataset_vN 루트처럼 쓴다.
  build_cls_dataset.py --src dataset_v7c dataset_v8addc dataset_v11add_622 --out ds_v11_622 --splits train val
"""
import csv
import hashlib
import json
import os
import sys
from collections import Counter
from multiprocessing import Pool

from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
DATA = r"C:/data"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(DATA, "dataset_v11add")
EXPECT = {"622": {"train": 2281, "val": 760, "test": 760}, "811": {"train": 3031, "val": 385, "test": 385}}
ROUNDS = ("9차", "10차", "11차")

# 패키지 → (태그, 원본 사진 폴더)
PKG = {
    "labeling_galaxy25_RH_gs_1106": ("gx9", "field_20261106/Galaxy_25_RH_gs"),
    "labeling_iphone13_RH_dh_1106": ("dh9", "field_20261106/iphone13_RH_dh"),
    "labeling_iphone13pro_LH_sw_1106": ("sw9", "field_20261106/iphone13pro_LH_sw"),
    "labeling_galaxy25_LH_gs_1109": ("gx10", "field_20261109/Galaxy_25_gs"),
    "labeling_iphone13_RH_dh_1109": ("dh10", "field_20261109/iphone13_dh"),
    "labeling_iphone13pro_LH_sw_1109": ("sw10", "field_20261109/iphone13pro_sw"),
    "labeling_iphone13_RH_dh_1111": ("dh11", "field_20261111/iphone13_RH_dh"),
    "labeling_iphone13pro_LH_sw_1111": ("sw11", "field_20261111/iphone13pro_LH_sw"),
}
COLS = ["file", "split", "source", "package", "id", "orig_file", "part_no", "label", "label2",
        "label3", "crop_used", "crop", "orig_w", "orig_h", "out_w", "out_h", "side", "labeler"]


def load(name):
    rows = {}
    for split in ("train", "val", "test"):
        with open(os.path.join(HERE, "manifests_v11_%s" % name, "%s_manifest.csv" % split),
                  encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["round"] in ROUNDS:
                    rows[(r["package"], r["id"])] = r
    return rows


def cut(r):
    tag, folder = PKG[r["package"]]
    im = Image.open(os.path.join(DATA, folder, r["file"]))
    im = ImageOps.exif_transpose(im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    w0, h0 = im.size
    crop_used = bool(r["crop"].strip())
    if crop_used:
        c = json.loads(r["crop"])
        im = im.crop((round(c[0] * w0), round(c[1] * h0),
                      round((c[0] + c[2]) * w0), round((c[1] + c[3]) * h0)))
    fname = "%s_%04d.jpg" % (tag, int(r["id"]))
    im.save(os.path.join(OUT, "images", fname), quality=95)
    return {"file": fname, "source": tag, "package": r["package"], "id": int(r["id"]),
            "orig_file": r["file"], "part_no": r["part_no"], "crop_used": int(crop_used), "crop": r["crop"],
            "orig_w": w0, "orig_h": h0, "out_w": im.size[0], "out_h": im.size[1], "side": r["side"],
            "labeler": r["labeler"]}


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main():
    splits = {name: load(name) for name in EXPECT}
    keys = sorted(splits["622"])
    assert keys == sorted(splits["811"]), "두 분할의 9~11차 사진 집합이 다르다"
    for k in keys:  # 소속(split)만 달라야 한다
        a, b = splits["622"][k], splits["811"][k]
        assert all(a[c] == b[c] for c in a if c != "split"), k

    os.makedirs(os.path.join(OUT, "images"), exist_ok=True)
    with Pool(4) as pool:
        cuts = pool.map(cut, [splits["622"][k] for k in keys], chunksize=20)
    assert len({m["file"] for m in cuts}) == len(keys), "파일 이름 중복"

    lines = [sha(os.path.join(OUT, "images", m["file"])) + "  images/" + m["file"]
             for m in sorted(cuts, key=lambda m: m["file"])]
    for name, rows in splits.items():
        os.makedirs(os.path.join(OUT, name), exist_ok=True)
        for split in ("train", "val", "test"):
            out_rows = [dict(m, split=split, label=rows[k]["label"], label2=rows[k]["label2"], label3=rows[k]["label3"])
                        for k, m in zip(keys, cuts) if rows[k]["split"] == split]
            assert len(out_rows) == EXPECT[name][split], "%s %s %d" % (name, split, len(out_rows))
            out_rows.sort(key=lambda m: (m["source"], m["id"]))
            rel = "%s/%s_manifest.csv" % (name, split)
            with open(os.path.join(OUT, rel), "w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=COLS)
                w.writeheader()
                w.writerows(out_rows)
            lines.append(sha(os.path.join(OUT, rel)) + "  " + rel)
            print(name, split, len(out_rows), dict(Counter(m["label"] for m in out_rows).most_common()))
    open(os.path.join(OUT, "SHA256SUMS.txt"), "w", encoding="utf-8").write(chr(10).join(lines) + chr(10))
    print("SHA256SUMS %d행 · 완료" % len(lines))


if __name__ == "__main__":
    main()
