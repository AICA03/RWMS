# -*- coding: utf-8 -*-
"""비드 박스 검출 데이터셋 v5 빌드 — 분할 정본 = manifests_v8 + 9차 전량 train (2026-11-09).

build_bbox_dataset_1022.py(v4) 의 후속. v4가 "cls 매니페스트가 분할 정본" 원칙으로
세대별 증분을 쌓았다면, v5는 v7 전면 재분할 이후의 현행 정본(manifests_v8)으로
전체를 다시 굽는다 (v4 산출물 패치 방식은 TAG 역추적이 필요해 버린다).

구성 (팀장 결정 11/9):
- train  = manifests_v8 train 6,896 + 9차(labels_final_1106_1872.csv) 실사용 전량
           − val2nd 70 사진 (가교 오염 방지)
- val    = manifests_v8 val 825 (cls val 과 동일 사진 — 분할 정본 정렬)
- val2nd = bbox_v4/images/val2nd 70 바이트 복사 (10-19 이후 세대 가교 전용, 동결)
- 제외   = manifests_v8 test 720 (cls 봉인 시험셋 — 검출 학습·검증에서도 쓰지 않는다,
           v3·v4 와 동일 원칙)

처리는 v4 와 동일: EXIF 회전 → RGB → 긴 변 1280 초과 시 축소(LANCZOS) → q95 JPEG,
박스는 YOLO 클래스 0(bead) 중심 xywh. 파일명 = make_dataset_v7/v8 의 TAG_id04d.jpg.

산출: C:/data/bbox_v5/ (images·labels × train/val/val2nd + manifest_bbox_v5.csv)
"""
import csv
import json
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor

from PIL import Image, ImageOps

DATA = r"C:/data"
REPO_DS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "field_dataset")
MAN = os.path.join(REPO_DS, "manifests_v8")
CSV9 = os.path.join(DATA, "field_20261106", "labels_final_1106_1872.csv")
V4 = os.path.join(DATA, "field_20261022", "bbox_v4")
OUT = os.path.join(DATA, "bbox_v5")
MAX_SIDE = 1280
WORKERS = 8

TAG = {
    "labeling_dslr_dahye": "dslr2", "labeling_iphone13_somin": "sm2",
    "labeling_iphone13pro_sungwoo": "sw2",
    "labeling_galaxy_s25_gs_1020": "gx3", "labeling_galaxy_s25_gs_boryu_1020": "gx3b",
    "labeling_iphone13pro_sungwoo_1020": "sw3", "labeling_iphone13pro_sungwoo_boryu_1020": "sw3b",
    "labeling_iphone13_dh_1022": "dh4", "labeling_galaxy_s25_gs_1022": "gx4", "labeling_pegijang_1022": "pg4",
    "labeling_iphone13_dh_1027": "dh5", "labeling_galaxy25_gs_1027": "gx5", "labeling_폐기장_1027": "pg5",
    "labeling_iphone13_dh_1029": "dh6", "labeling_galaxy25_gs_1029v2": "gx6", "labeling_폐기장_1029": "pg6",
    "labeling_iphone13_dh_1102": "dh7", "labeling_iphone13pro_sw_1102": "sw7",
    "labeling_iphone13_dh_1103": "dh8", "labeling_iphone13pro_sw_1103": "sw8", "labeling_폐기장_1103": "pg8",
    # 9차 합본은 package 에 labeling_ 접두사가 없다 (merge_labels_1106.py 산출 그대로)
    "galaxy25_RH_gs_1106": "gx9", "iphone13_RH_dh_1106": "dh9",
    "iphone13pro_LH_sw_1106": "sw9",
}
ORIG = {
    "field_20261015": {"labeling_iphone13pro_sungwoo": "아이폰13pro_성우",
                       "labeling_dslr_dahye": "DSLR_김다혜",
                       "labeling_iphone13_somin": "아이폰13_소민"},
    "field_20261020": ("iphone_13pro_sw", "galaxy_s25_gs", "폐기장"),
    "field_20261022": ("iphone13_dh", "galaxy_s25_gs", "폐기장"),
    "field_20261027": ("iphone13_dh", "galaxy25_gs", "폐기장"),
    "field_20261029": ("Iphone13_dh", "Galaxy_25_gs", "폐기장"),
    "field_20261102": ("iphone13_dh", "iphone13pro_sw"),
    "field_20261103": ("iphone13_dh", "iphone13pro_sw", "폐기장"),
    "field_20261106": ("Galaxy_25_RH_gs", "iphone13_RH_dh", "iphone13pro_LH_sw"),
}
# val2nd 파일명 접두사 → 패키지 (bbox_v2 세대 명명)
V2ND_PFX = {"sw": "labeling_iphone13pro_sungwoo", "dslr": "labeling_dslr_dahye",
            "sm": "labeling_iphone13_somin", "somin": "labeling_iphone13_somin"}
NON_BEAD9 = ("라벨", "삭제 요망", "비드가 아닌 것")


def build_index():
    index = {}
    for folder, spec in ORIG.items():
        root = os.path.join(DATA, folder)
        if isinstance(spec, dict):
            for pkg, d in spec.items():
                dp = os.path.join(root, d)
                for f in os.listdir(dp):
                    index[(folder, pkg, f)] = os.path.join(dp, f)
        else:
            by_name = {}
            for d in spec:
                dp = os.path.join(root, d)
                if not os.path.isdir(dp):
                    sys.exit("원본 폴더 없음: %s" % dp)
                for f in os.listdir(dp):
                    if f in by_name:
                        sys.exit("파일명 충돌: %s / %s" % (by_name[f], os.path.join(dp, f)))
                    by_name[f] = os.path.join(dp, f)
            index[(folder, None)] = by_name
    return index


def lookup(index, folder, pkg, fname):
    return index.get((folder, pkg, fname)) or index.get((folder, None), {}).get(fname)


def process_one(job):
    src, dst = job
    if os.path.exists(dst):
        return 0
    im = ImageOps.exif_transpose(Image.open(src))
    if im.mode != "RGB":
        im = im.convert("RGB")
    if max(im.size) > MAX_SIDE:
        s = MAX_SIDE / max(im.size)
        im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
    im.save(dst, quality=95)
    return 1


def main():
    index = build_index()

    man = {}
    for sp in ("train", "val", "test"):
        with open(os.path.join(MAN, "%s_manifest.csv" % sp), encoding="utf-8-sig", newline="") as f:
            man[sp] = list(csv.DictReader(f))
    assert (len(man["train"]), len(man["val"]), len(man["test"])) == (6896, 825, 720), \
        "v8 매니페스트 행수 변동 — 확인 필요"

    test_keys = {(r["package"], int(r["id"])) for r in man["test"]}
    val_keys = {(r["package"], int(r["id"])) for r in man["val"]}

    # val2nd 70: 바이트 복사 + 키 파싱 (train 오염 방지용)
    v2nd_keys = set()
    for sp in ("images", "labels"):
        os.makedirs(os.path.join(OUT, sp, "val2nd"), exist_ok=True)
    v2nd_files = sorted(os.listdir(os.path.join(V4, "images", "val2nd")))
    assert len(v2nd_files) == 70, "val2nd %d != 70" % len(v2nd_files)
    for f in v2nd_files:
        base = os.path.splitext(f)[0]
        pfx, num = base.rsplit("_", 1)
        if pfx not in V2ND_PFX:
            sys.exit("val2nd 접두사 미상: %s" % f)
        v2nd_keys.add((V2ND_PFX[pfx], int(num)))
        shutil.copy2(os.path.join(V4, "images", "val2nd", f), os.path.join(OUT, "images", "val2nd", f))
        shutil.copy2(os.path.join(V4, "labels", "val2nd", base + ".txt"),
                     os.path.join(OUT, "labels", "val2nd", base + ".txt"))

    # 9차: 실사용(비드) 행만 전량 train
    rows9, skip9 = [], {"라벨": 0, "삭제 요망": 0, "비드가 아닌 것": 0, "박스없음": 0}
    label9 = {}
    with open(CSV9, encoding="utf-8-sig", newline="") as f:
        all9 = list(csv.DictReader(f))
    assert len(all9) == 1872, "9차 합본 %d != 1872" % len(all9)
    for r in all9:
        if r["label"] in NON_BEAD9:
            skip9[r["label"]] += 1
            continue
        if not r["boxes"].strip() or r["boxes"] == "[]":
            skip9["박스없음"] += 1
            print("  ⚠ 9차 비드인데 박스 없음:", r["package"], r["id"], r["label"])
            continue
        label9[r["label"]] = label9.get(r["label"], 0) + 1
        rows9.append({"split": "train", "round": "9차", "source": "field_20261106",
                      "package": r["package"], "id": r["id"], "file": r["file"], "boxes": r["boxes"]})

    # train·val 구성
    excluded = {"val2nd": 0, "test중복": 0}
    out_rows = {"train": [], "val": []}
    for sp in ("train", "val"):
        for r in man[sp]:
            key = (r["package"], int(r["id"]))
            if key in test_keys:
                sys.exit("매니페스트 %s 에 test 키 존재: %s" % (sp, key))
            if sp == "train" and key in v2nd_keys:
                excluded["val2nd"] += 1
                continue
            out_rows[sp].append(r)
    for r in rows9:
        key = (r["package"], int(r["id"]))
        assert key not in test_keys and key not in val_keys and key not in v2nd_keys
        out_rows["train"].append(r)

    # 이미지·라벨 생성
    manifest, jobs = [], []
    seen = set()
    for sp in ("train", "val"):
        for d in ("images", "labels"):
            os.makedirs(os.path.join(OUT, d, sp), exist_ok=True)
        nbox = 0
        for r in out_rows[sp]:
            name = "%s_%04d.jpg" % (TAG[r["package"]], int(r["id"]))
            assert name not in seen, "파일명 중복: %s" % name
            seen.add(name)
            src = lookup(index, r["source"], r["package"], r["file"])
            if src is None:
                sys.exit("원본 못 찾음: %s %s %s" % (r["source"], r["package"], r["file"]))
            jobs.append((src, os.path.join(OUT, "images", sp, name)))
            boxes = json.loads(r["boxes"])
            lines = ["0 %.6f %.6f %.6f %.6f" % (x + w / 2, y + h / 2, w, h) for x, y, w, h in boxes]
            with open(os.path.join(OUT, "labels", sp, os.path.splitext(name)[0] + ".txt"), "w") as f:
                f.write("\n".join(lines) + "\n")
            nbox += len(boxes)
            manifest.append({"file": name, "split": sp, "round": r.get("round", ""),
                             "package": r["package"], "id": r["id"], "orig_file": r["file"]})
        print("%s: %d장 / 박스 %d개" % (sp, len(out_rows[sp]), nbox))

    print("이미지 처리 %d건 (워커 %d)..." % (len(jobs), WORKERS))
    done = 0
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        for i, _ in enumerate(ex.map(process_one, jobs, chunksize=32)):
            done += 1
            if done % 1000 == 0:
                print("  %d/%d" % (done, len(jobs)))

    with open(os.path.join(OUT, "manifest_bbox_v5.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["file", "split", "round", "package", "id", "orig_file"])
        w.writeheader()
        w.writerows(manifest)

    # 검산 출력
    print("\n== bbox_v5 검산 ==")
    print("train %d (v8train %d − val2nd중복 %d + 9차 %d) / val %d / val2nd 70 / test 제외 720"
          % (len(out_rows["train"]), len(man["train"]), excluded["val2nd"], len(rows9),
             len(out_rows["val"])))
    print("9차 포함 라벨 분포:", sorted(label9.items(), key=lambda kv: -kv[1]))
    print("9차 제외:", skip9)
    rc = {}
    for m in manifest:
        if m["split"] == "train":
            rc[m["round"]] = rc.get(m["round"], 0) + 1
    print("train 차수 분포:", sorted(rc.items()))
    for sp in ("train", "val", "val2nd"):
        ni = len(os.listdir(os.path.join(OUT, "images", sp)))
        nl = len(os.listdir(os.path.join(OUT, "labels", sp)))
        print("  %-6s 이미지 %5d / 라벨 %5d%s" % (sp, ni, nl, "" if ni == nl else "  ⚠ 불일치"))
    print("산출:", OUT)


if __name__ == "__main__":
    main()
