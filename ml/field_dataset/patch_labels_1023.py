# -*- coding: utf-8 -*-
"""크랙 전수 재검토(10-23) 라벨 정정을 배포본 dataset v2·v3 매니페스트에 반영한다.

분할(train/val/test 소속)은 절대 바꾸지 않는다 — 라벨·보조라벨 열만 교정한다 (봉인 유지).
정본은 각 차수 merged_labels.csv (merge_labels.py / merge_labels_1020.py 의 OVERRIDES_1023 반영본).

갱신 대상:
- v2: 저장소 ml/field_dataset/{train,val,test}_manifest.csv + SHA256SUMS.txt
      배포 사본 C:/data/field_20261015/dataset_v2/ 동일 세트
- v3: 저장소 ml/field_dataset/manifests_v3/ 동일 세트
      배포 사본 C:/data/field_20261020/dataset_v3/ 동일 세트

산출: corrections_1023.csv (팀 배포용 정정 목록 — 이미 받은 zip 을 쓰는 팀원은
      이 목록으로 확인하거나 갱신 매니페스트로 교체하면 된다. 이미지 파일은 불변)
"""
import csv
import hashlib
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))

SOURCES = {
    "v2": "C:/data/field_20261015/merged_labels.csv",
    "v3": "C:/data/field_20261020/merged_labels.csv",
}
MANIFEST_SETS = [
    ("v2", os.path.join(HERE), os.path.join(HERE, "SHA256SUMS.txt")),
    ("v2", "C:/data/field_20261015/dataset_v2", "C:/data/field_20261015/dataset_v2/SHA256SUMS.txt"),
    ("v3", os.path.join(HERE, "manifests_v3"), os.path.join(HERE, "manifests_v3", "SHA256SUMS.txt")),
    ("v3", "C:/data/field_20261020/dataset_v3", "C:/data/field_20261020/dataset_v3/SHA256SUMS.txt"),
]

truth = {}
for ver, path in SOURCES.items():
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        truth[(ver, r["package"], int(r["id"]))] = (r["label"], r["label2"])

corrections = []  # 배포용 목록 (대표 1세트 기준으로만 기록)
for si, (ver, mdir, sha_path) in enumerate(MANIFEST_SETS):
    changed_files = []
    for split in ("train", "val", "test"):
        mp = os.path.join(mdir, "%s_manifest.csv" % split)
        rows = list(csv.DictReader(open(mp, encoding="utf-8-sig")))
        cols = list(rows[0].keys())
        n = 0
        for r in rows:
            key = (ver, r["package"], int(r["id"]))
            new_l, new_l2 = truth[key]
            if (r["label"], r["label2"]) != (new_l, new_l2):
                if si in (0, 2):  # 저장소 세트에서만 목록 수집 (중복 방지)
                    corrections.append({
                        "dataset": "dataset_" + ver, "split": split, "file": r["file"],
                        "package": r["package"], "id": r["id"],
                        "old_label": r["label"], "old_label2": r["label2"],
                        "new_label": new_l, "new_label2": new_l2})
                r["label"], r["label2"] = new_l, new_l2
                n += 1
        if n:
            with open(mp, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=cols)
                w.writeheader()
                w.writerows(rows)
            changed_files.append((split, n, mp))
    # SHA256SUMS 의 매니페스트 줄만 갱신
    if os.path.exists(sha_path) and changed_files:
        lines = open(sha_path, encoding="utf-8").read().splitlines()
        out = []
        for line in lines:
            h, _, name = line.partition("  ")
            base = name.strip()
            m = next((mp for sp, n, mp in changed_files
                      if base.endswith("%s_manifest.csv" % sp)), None)
            if m:
                hh = hashlib.sha256(open(m, "rb").read()).hexdigest()
                out.append(hh + "  " + base)
            else:
                out.append(line)
        open(sha_path, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("[%s @ %s] " % (ver, mdir) + (", ".join("%s %d건" % (sp, n) for sp, n, _ in changed_files) or "변경 없음"))

out_csv = os.path.join(HERE, "corrections_1023.csv")
with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["dataset", "split", "file", "package", "id",
                                      "old_label", "old_label2", "new_label", "new_label2"])
    w.writeheader()
    w.writerows(sorted(corrections, key=lambda c: (c["dataset"], c["split"], c["file"])))
print("정정 목록 %d건 -> %s" % (len(corrections), out_csv))
from collections import Counter
print("분할별:", dict(Counter((c["dataset"], c["split"]) for c in corrections)))
