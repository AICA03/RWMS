# -*- coding: utf-8 -*-
r"""manifests_v12_val12 = 「12차 검증」 데이터셋 (11-25 팀장 "검증용 넣은 버전의 데이터셋 하나 만들어주시고").

사용법: python make_manifests_v12.py            (건수 · 검사만 출력 — 파일을 쓰지 않는다)
        python make_manifests_v12.py --write    (manifests_v12_val12/ 생성)

- 학습 = 2~11차 전부 12,183장 = manifests_v11_811c 의 train · val · test 를 split 만 train 으로 바꿔 합친 것
  (11-24 팀장 확정: 시험셋도 해체해 학습에 · 검증은 12차로 새로). 행 내용은 811c 그대로다.
- 검증 = 12차(11-24 촬영) 5클래스 1,620장(324부품 전부 5장). 라벨 = labels_final_1124_2187.csv(merge_labels_1124.py),
  부품 = part_groups.csv(part_grouping_1124.py · 11-25 확정). 시험 = 없음(머리만 있는 파일).
- 같은 부품이 학습과 검증에 나뉘지 않는다(12차는 차수 전체가 검증). 12차 부품이 2~11차 부품과 같은 실물인지는
  부품 번호가 없어 대조할 수 없다(11-25 팀장 "그루핑 필요 없음" 때와 같은 한계).
- 앞 차수 제거 비교(2-11 · 3-11 · 4-11 · 5-11)는 이 학습 매니페스트를 round 열로 거르면 된다.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
WRITE = "--write" in sys.argv
HERE = Path(__file__).resolve().parent
SRC = HERE / "manifests_v11_811c"
OUT = HERE / "manifests_v12_val12"
R12 = Path(r"C:/data/field_20261124")
TRAINED_V12 = Path(r"C:/data/dataset_v12add/all/train_manifest.csv")   # 실험 ② 에 들어간 12차 행 — 라벨 대조용
USE5 = {"정상", "기공", "크레이터 크랙", "용락", "과볼록"}
SIDE = {"iphone13_RH_dh_1124": "RH", "iphone13pro_LH_sw_1124": "LH"}


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    cols = list(read(SRC / "train_manifest.csv")[0].keys())
    train = []
    for s in ("train", "val", "test"):
        for r in read(SRC / f"{s}_manifest.csv"):
            train.append({**r, "split": "train"})

    part_of = {}
    groups12 = [g for g in read(R12 / "part_groups.csv") if int(g["실사용_장수"]) > 0]
    for g in groups12:
        assert g["판정"].startswith("확정") and g["실사용_장수"] == "5", g["part_no"]
        for i in g["실사용_id"].split():
            part_of[(g["package"], int(i))] = g["part_no"]
    val = []
    for r in read(R12 / "labels_final_1124_2187.csv"):
        if r["label"] not in USE5:
            continue
        pkg = r["package"]
        val.append({"split": "val", "round": "12차", "source": "field_20261124", "package": "labeling_" + pkg,
                    "id": r["id"], "file": r["file"], "part_no": part_of[(pkg, int(r["id"]))], "side": SIDE[pkg],
                    "label": r["label"], "label2": r["label2"], "label3": r["label3"], "crop": r["crop"],
                    "boxes": r["boxes"], "labeler": r["labeler"]})

    # 검사: 건수 · 부품 5장 · 학습/검증 부품 겹침 · 실험 ② 에 들어간 12차 라벨과 같음 · 자르기 값 있음
    assert len(train) == 12183, len(train)
    assert len(part_of) == len(val) == 1620, (len(part_of), len(val))
    assert set(Counter(r["part_no"] for r in val).values()) == {5}
    assert not {r["part_no"] for r in train} & {r["part_no"] for r in val}
    trained = {(m["package"], m["id"]): (m["label"], m["label2"], m["label3"], m["orig_file"], m["crop"]) for m in read(TRAINED_V12)}
    assert all(trained[(r["package"], r["id"])] == (r["label"], r["label2"], r["label3"], r["file"], r["crop"]) for r in val)
    assert all(r["crop"].strip() for r in val)

    gcols = list(read(SRC / "part_groups_v11_811c.csv")[0].keys())
    groups = [{**g, "split": "train"} for g in read(SRC / "part_groups_v11_811c.csv")]
    for g in groups12:
        groups.append({"round": "12차", "package": "labeling_" + g["package"], "part_no": g["part_no"], "split": "val",
                       "n": g["실사용_장수"], "side": SIDE[g["package"]], "판정": g["판정"], "분할풀": g["분할풀"],
                       "실사용_id": g["실사용_id"], "라벨요약": g["라벨요약"]})

    print("train %d %s" % (len(train), dict(Counter(r["round"] for r in train))))
    print("  주 라벨 %s" % dict(Counter(r["label"] for r in train).most_common()))
    print("val %d (부품 %d · %s) 주 라벨 %s" % (len(val), len({r["part_no"] for r in val}),
                                          dict(Counter(r["side"] for r in val)), dict(Counter(r["label"] for r in val).most_common())))
    print("그룹표 %d행 (12차 %d)" % (len(groups), len(groups12)))
    if not WRITE:
        print("(--write 없이 실행 — 파일을 쓰지 않았다)")
        return
    OUT.mkdir(exist_ok=True)
    for name, rows in (("train", train), ("val", val), ("test", [])):
        with open(OUT / f"{name}_manifest.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
    with open(OUT / "part_groups_v12_val12.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=gcols)
        w.writeheader()
        w.writerows(groups)
    print("산출:", OUT)


if __name__ == "__main__":
    main()
