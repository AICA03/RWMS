# -*- coding: utf-8 -*-
"""13차 수집(11/26) 라벨 CSV 합본 — 그룹핑 입력용(태그 · 삭제 요망 포함 전 사진). 패키지 1개(sw RH 600장) · 라벨러 2명 범위 분담.

사용법: python merge_labels_1126.py   (csv_1127/ 를 읽어 C:/data/field_20261126/labels_final_1126_<행수>.csv 생성)

12차판(merge_labels_1124.py)과 다른 점
- **범위 분담이면 범위 주인 행만 쓴다**(11-27 시작 지시). 김대호 #1~355 · 김광수 #356~600. 도구가 프리필을 통째로 불러와 내보내므로
  각 CSV 에 전 범위 행이 들어 있는데, 범위 밖 행은 합본에 쓰지 않고 사람 편집 흔적만 주인 행과 대조해 보고한다.
- **없는 행 = 라벨러가 지운 작업(백필 금지)**. 주인 범위 안에서 빠진 id 는 합본에서도 빠진다.
- 학습 매니페스트 대조는 없다(13차는 아직 데이터셋에 안 들어감).
- 프리필 = k 0.2 판(`…_ens3_hflip_k02.csv` · 작업 폴더에 있는 것). 메모의 「[모델] …」 앞부분은 떼고 사람 글만 남긴다(11 · 12차와 같음).
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")

DATA = "C:/data/field_20261126"
PKG = "labeling_iphone13pro_RH_sw_1126"
CSV_DIR = os.path.join(DATA, "csv_1127")
PREFILL = os.path.join(DATA, PKG, "labels_model_v9_11n_s480_e30_seed2026_cls_r2Bocaug2nocrop_ens3_hflip_k02.csv")
# 라벨 CSV → 주인 범위(id). 범위 주인 행만 합본에 쓴다.
RANGES = [("labels_김대호_1-355.csv", (1, 355)), ("labels_김광수_356_600.csv", (356, 600))]
BOXED_TAGS = [183, 278, 282, 293, 306, 315, 351, 397, 458]  # 박스가 쳐진 태그 메모 9장(라벨러가 박스를 지우기로 안내됨)
# 합본 뒤 정정(11-27 13:5x 팀장 확인 "네네 고쳐주세요") — 태그 메모 사진 3장이 박스는 지워진 채 모델 제안 '기공'으로 남아 있었다.
# 김광수 파일도 같은 세 장을 '라벨'로 적었다. 받은 CSV 는 손대지 않고 여기서 고친다.
FIX = {304: "라벨", 306: "라벨", 351: "라벨"}
FIX_LABELER = "김대호"
DEFECTS = {"기공", "크레이터 크랙", "용락", "과볼록", "작업 누락", "편용접", "오버랩"}
ALLOWED = DEFECTS | {"정상", "라벨", "비드가 아닌 것", "삭제 요망", "기타"}
FIELDS = ["package", "id", "file", "label", "label2", "label3", "memo", "boxes", "crop", "labeler", "source"]
LABEL_KEYS = ("label", "label2", "label3")


def is_model(labeler):
    return (labeler or "").startswith("모델(")


def canon(v):
    """도구(JS)는 0.0 을 0 으로 내보낸다 — 수치를 정규화해 비교한다(11차 교훈)."""
    try:
        return json.dumps(json.loads(v), sort_keys=True) if (v or "").strip() else ""
    except ValueError:
        return (v or "").strip()


def load_items():
    s = open(os.path.join(DATA, PKG, "items.js"), encoding="utf-8").read()
    items = json.loads(re.search(r"const ITEMS = (\[.*?\]);", s, re.S).group(1))
    return {int(it["id"]): it["file"] for it in items}


def load_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {int(r["id"]): r for r in csv.DictReader(f)}


def main():
    items = load_items()
    prefill = load_csv(PREFILL)
    files = {name: load_csv(os.path.join(CSV_DIR, name)) for name, _ in RANGES}

    rows, src_of, problems = {}, {}, []
    for name, (lo, hi) in RANGES:
        own = {i: r for i, r in files[name].items() if lo <= i <= hi}
        hole = [i for i in range(lo, hi + 1) if i not in own]
        dup = [i for i in own if i in rows]
        rows.update(own)
        src_of.update({i: name for i in own})
        mismatch = [(i, r["file"]) for i, r in own.items() if items.get(i) != r["file"].strip()]
        bad = [(i, k, r[k]) for i, r in own.items() for k in LABEL_KEYS if r[k].strip() and r[k].strip() not in ALLOWED]
        empty = [i for i, r in own.items() if not r["label"].strip()]
        print("=== %s (주인 #%d~%d) ===" % (name, lo, hi))
        print("  CSV 행 %d · 주인 범위 행 %d · 범위 밖 행 %d(쓰지 않음)" % (len(files[name]), len(own), len(files[name]) - len(own)))
        print("  주인 범위 안 빠진 행(지운 작업 · 합본에서도 뺌) %d %s" % (len(hole), hole))
        for i in hole:
            p = prefill.get(i)
            print("    #%d %s — 프리필: %s" % (i, items.get(i), ("라벨 %s · 박스 %s" % (p["label"], "있음" if p["boxes"].strip() not in ("", "[]") else "없음")) if p else "박스 0장(프리필 행 없음)"))
        print("  labeler %s" % dict(Counter("모델" if is_model(r["labeler"]) else r["labeler"].strip() for r in own.values())))
        print("  주 라벨 %s" % dict(Counter(r["label"].strip() for r in own.values()).most_common()))
        print("  id-파일명 불일치 %d · 허용 외 라벨 %d %s · 라벨 빈칸 %d %s · 범위 겹침 %d" % (len(mismatch), len(bad), bad[:5], len(empty), empty[:10], len(dup)))
        for label, n in [("id-파일명 불일치", mismatch), ("허용 외 라벨", bad), ("라벨 빈칸", empty), ("범위 겹침", dup)]:
            if n:
                problems.append("%s: %s %d건" % (name, label, len(n)))

    # 범위 밖 사람 편집 흔적 — 주인 행과 대조해 보고만 한다(합본에는 안 들어감)
    print("\n=== 범위 밖인데 사람이 손댄 행(합본에 안 씀 · 주인 행과 대조) ===")
    for name, (lo, hi) in RANGES:
        outs = {i: r for i, r in files[name].items() if not (lo <= i <= hi) and not is_model(r["labeler"])}
        print("  %s: %d건" % (name, len(outs)))
        for i in sorted(outs):
            o, m = outs[i], rows.get(i)
            if m is None:
                print("    #%d %s → 주인 파일에는 없음(지운 작업) · 이 파일: %s/%s/%s (%s)" % (i, items.get(i), o["label"], o["label2"], o["label3"], o["labeler"]))
                continue
            same_label = tuple(o[k].strip() for k in LABEL_KEYS) == tuple(m[k].strip() for k in LABEL_KEYS)
            same_box = canon(o["boxes"]) == canon(m["boxes"]) and canon(o["crop"]) == canon(m["crop"])
            print("    #%d %s → 주인(%s): %s/%s/%s · 이 파일(%s): %s/%s/%s · 라벨 %s · 박스 %s" % (
                i, items.get(i), "모델" if is_model(m["labeler"]) else m["labeler"].strip(), m["label"], m["label2"], m["label3"],
                o["labeler"], o["label"], o["label2"], o["label3"], "같음" if same_label else "다름", "같음" if same_box else "다름"))

    # 팀장 확인 정정(FIX) — 주 라벨을 바꾸고 보조 라벨은 비운다
    print("\n=== 정정(팀장 확인 11-27) ===")
    for i, lab in FIX.items():
        r = rows[i]
        print("  #%d %s: %s/%s/%s (%s · 박스 %s) → %s (%s)" % (
            i, items[i], r["label"], r["label2"], r["label3"], r["labeler"], "있음" if r["boxes"].strip() not in ("", "[]") else "없음", lab, FIX_LABELER))
        assert r["boxes"].strip() in ("", "[]"), "박스가 있는 사진은 태그 메모가 아니다 — 정정 대상 재확인"
        r["label"], r["label2"], r["label3"], r["labeler"] = lab, "", "", FIX_LABELER

    # 합본 만들기 + 프리필 대비 변경 통계
    merged, chg, human_memo = [], Counter(), []
    for i in sorted(rows):
        r = {k: (rows[i].get(k) or "").strip() for k in FIELDS[3:-1]}
        p = prefill.get(i)
        pf = (p["memo"].strip() if p else "")
        if pf and r["memo"].startswith(pf):
            r["memo"] = r["memo"][len(pf):].strip()
        if r["memo"]:
            human_memo.append((i, r["memo"]))
        if p is None:
            chg["프리필에 없던 사진(박스 0장이던 160장)"] += 1
        else:
            chg["주 라벨 바뀜"] += r["label"] != p["label"].strip()
            chg["보조 라벨 바뀜"] += (r["label2"], r["label3"]) != (p["label2"].strip(), p["label3"].strip())
            chg["박스 바뀜"] += canon(r["boxes"]) != canon(p["boxes"])
            chg["자르기 바뀜"] += canon(r["crop"]) != canon(p["crop"])
            chg["모델 제안 그대로 수용(labeler 모델)"] += is_model(r["labeler"])
        merged.append({"package": PKG.replace("labeling_", ""), "id": i, "file": items[i], **r, "source": src_of[i]})

    has_box = lambda r: r["boxes"].strip() not in ("", "[]")  # noqa: E731
    tag_rows = [m for m in merged if m["label"] == "라벨"]
    print("\n=== 합본 ===")
    print("  패키지 %d장 → 합본 %d행(빠진 %d)" % (len(items), len(merged), len(items) - len(merged)))
    print("  주 라벨 %s" % dict(Counter(m["label"] for m in merged).most_common()))
    print("  보조 라벨 있음 %d · 삭제 요망 %s · 비드가 아닌 것 %s · 기타 %s" % (
        sum(1 for m in merged if m["label2"]), [m["id"] for m in merged if m["label"] == "삭제 요망"],
        [m["id"] for m in merged if m["label"] == "비드가 아닌 것"], [m["id"] for m in merged if m["label"] == "기타"]))
    print("  태그 메모('라벨') %d장 · 그중 박스 남은 것 %s" % (len(tag_rows), [m["id"] for m in tag_rows if has_box(m)]))
    print("  박스 있는 태그 9장 지금 상태: %s" % ", ".join("#%d %s/%s" % (i, rows[i]["label"], "박스 있음" if has_box(rows[i]) else "박스 없음") if i in rows else "#%d 지움" % i for i in BOXED_TAGS))
    print("  비드 사진(정상 + 결함) %d · 박스 없는 비드 사진 %s" % (
        sum(1 for m in merged if m["label"] in DEFECTS | {"정상"}), [m["id"] for m in merged if m["label"] in DEFECTS | {"정상"} and not has_box(m)]))
    print("  프리필(박스 440장) 대비 %s" % dict(chg))
    print("  사람이 적은 메모 %d건 %s" % (len(human_memo), human_memo[:30]))

    if problems:
        print("⚠️ 문제 %d건 — 합본 파일을 쓰지 않는다:" % len(problems))
        for p in problems:
            print("  -", p)
        raise SystemExit(1)
    out = os.path.join(DATA, "labels_final_1126_%d.csv" % len(merged))
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(merged)
    print("합본 %d행 → %s" % (len(merged), out))


if __name__ == "__main__":
    main()
