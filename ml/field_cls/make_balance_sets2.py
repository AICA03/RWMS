# -*- coding: utf-8 -*-
"""정상:결함 비율 촘촘 스캔 — 신규 3점 ds_v234bal{70,78,80} 증분 생성 (10/28 팀장 지시).

왜 별도 스크립트인가: make_balance_sets.py 에 레벨을 끼워 넣으면 '전 레벨 이상 보장'의
prev_quota 사슬이 바뀌어 **기존 bal75 구성이 달라질 수 있다**(최대 잔여법 반올림이 레벨마다
독립이라서). 기존 5점의 측정 결과를 그대로 쓰려면 기존 집합은 바이트 단위로 보존해야 한다.

방법: 선택이 층별 셔플 prefix 임을 이용해(원 스크립트 실측), 기존 build_stats.json 의
층별 쿼터를 출발점으로 **사이만 증분**한다 —
  q70 = q66 + 최대잔여법(need, 가중치 q75-q66, 상한 q75)   → 66 ⊂ 70 ⊂ 75
  q78 = q75 + 최대잔여법(need, 가중치 전체-q75, 상한 전체)  → 75 ⊂ 78
  q80 = q78 + 최대잔여법(need, 가중치 전체-q78, 상한 전체)  → 78 ⊂ 80 ⊂ 전체(83.2%)
생성 후 기존 balance_train_{66,75}.csv 와 파일 집합 일치를 검증한다(불일치 시 중단).

레벨: 70%(2.333:1) · 78%(3.5:1, 실제 77.8%) · 80%(4:1) — 과검·미검은 작동점 트레이드오프로
두고 **정확도·macro F1 의 급락 지점**을 찾는 것이 목적(10/28 팀장).

사용법 (파드): python3 make_balance_sets2.py   # /data/field_cls 에서, 멱등
"""
from __future__ import annotations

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
SEED_TAG = "bal42"   # 원 스크립트와 동일 — 같은 셔플을 재현한다
NEW_LEVELS = [(70, 7.0 / 3.0), (78, 3.5), (80, 4.0)]  # (레벨, 정상/결함 배수)


def load_rows(split):
    rows = []
    for root, gen in SRCS:
        with open(os.path.join(root, "%s_manifest.csv" % split), encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                cls = LABEL_TO_CLASS.get(r["label"].strip())
                if cls is None:
                    continue
                rows.append({"file": r["file"], "src_root": root, "gen": gen,
                             "source": r.get("source", gen), "cls": cls})
    return rows


def link(row, split, out_root):
    src = os.path.join(row["src_root"], split, "images", row["file"])
    if not os.path.isfile(src):
        raise FileNotFoundError(src)
    dst = os.path.join(out_root, split, row["cls"], row["file"])
    if not os.path.lexists(dst):
        os.symlink(os.path.abspath(src), dst)


def largest_remainder(base, need, weight, cap):
    """base 에서 need 개를 weight 비례로 더하되 cap 을 넘지 않는다."""
    q = dict(base)
    total_w = sum(weight.values())
    if total_w <= 0:
        raise SystemExit("가중치 0 — 증분 여지가 없다")
    rema, used = [], 0
    for k, w in weight.items():
        exact = need * w / float(total_w)
        add = int(exact)
        add = min(add, cap[k] - q[k])
        q[k] += add
        used += add
        rema.append((exact - int(exact), k))
    rema.sort(reverse=True)
    i = 0
    while used < need and i < len(rema) * 2:
        k = rema[i % len(rema)][1]
        if q[k] < cap[k]:
            q[k] += 1
            used += 1
        i += 1
    if used != need:
        raise SystemExit("배분 실패: need %d, used %d" % (need, used))
    return q


def main():
    train = load_rows("train")
    val = load_rows("val")
    defects = [r for r in train if r["cls"] != "good"]
    good_v2 = [r for r in train if r["cls"] == "good" and r["gen"] == "v2"]
    good_v34 = [r for r in train if r["cls"] == "good" and r["gen"] != "v2"]
    n_def = len(defects)

    strata = {}
    for r in good_v34:
        strata.setdefault(r["source"], []).append(r)
    for key in strata:
        strata[key].sort(key=lambda r: r["file"])
        random.Random("%s:%s" % (SEED_TAG, key)).shuffle(strata[key])
    size = {k: len(v) for k, v in strata.items()}

    # 기존 레벨 쿼터 적재 + 재현 검증 (셔플 prefix 가 기존 CSV 와 일치해야 한다)
    q_old = {}
    for lv in (66, 75):
        q_old[lv] = json.load(open(os.path.join(BASE, "ds_v234bal%d" % lv, "build_stats.json"),
                                   encoding="utf-8"))["quota"]
        regen = {r["file"] for k, rows in strata.items() for r in rows[: q_old[lv][k]]}
        regen |= {r["file"] for r in defects + good_v2}
        exist = {r["file"] for r in csv.DictReader(
            open(os.path.join(BASE, "balance_train_%d.csv" % lv), encoding="utf-8-sig"))}
        if regen != exist:
            raise SystemExit("bal%d 재현 불일치 (%d vs %d) — 셔플 재현 실패, 중단"
                             % (lv, len(regen), len(exist)))
        print("bal%d 재현 검증 통과 (%d장)" % (lv, len(exist)))

    prev_q = q_old[66]
    prev_total = sum(q_old[66].values())
    for level, mult in NEW_LEVELS:
        target_good = int(round(mult * n_def))
        need_total = target_good - len(good_v2)
        if level < 75:
            cap = dict(q_old[75])
            weight = {k: q_old[75][k] - prev_q[k] for k in strata}
        else:
            # 75 를 넘는 첫 레벨은 기준을 q75 로 올린다 — 안 올리면 75 ⊂ 78 이 깨진다
            if prev_total < sum(q_old[75].values()):
                prev_q = dict(q_old[75])
                prev_total = sum(q_old[75].values())
            cap = size
            weight = {k: size[k] - prev_q[k] for k in strata}
        q = largest_remainder(prev_q, need_total - prev_total, weight, cap)
        picked = []
        for k, rows in strata.items():
            picked.extend(rows[: q[k]])
        # 중첩 검증
        prev_set = {r["file"] for k, rows in strata.items() for r in rows[: prev_q[k]]}
        new_set = {r["file"] for r in picked}
        assert prev_set <= new_set, "중첩 깨짐 bal%d" % level

        out_root = os.path.join(BASE, "ds_v234bal%d" % level)
        sel = defects + good_v2 + picked
        for split in ("train", "val"):
            for cls in LABEL_TO_CLASS.values():
                os.makedirs(os.path.join(out_root, split, cls), exist_ok=True)
        for r in sel:
            link(r, "train", out_root)
        for r in val:
            link(r, "val", out_root)
        with open(os.path.join(BASE, "balance_train_%d.csv" % level), "w", newline="",
                  encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["file", "gen", "source", "cls"])
            w.writeheader()
            for r in sorted(sel, key=lambda r: r["file"]):
                w.writerow({k: r[k] for k in ("file", "gen", "source", "cls")})
        n_good = len(good_v2) + len(picked)
        print("bal%d: train %d = 정상 %d(%.1f%%) + 결함 %d · 중첩 %d→%d" % (
            level, len(sel), n_good, 100.0 * n_good / len(sel), n_def,
            len(prev_set), len(new_set)))
        with open(os.path.join(out_root, "build_stats.json"), "w", encoding="utf-8") as f:
            json.dump({"level": level, "train_total": len(sel), "good": n_good,
                       "defect": n_def, "sampled_v34": len(picked), "quota": q},
                      f, ensure_ascii=False, indent=1)
        prev_q, prev_total = q, need_total

    # 75 ⊂ 78 최종 확인
    s75 = {r["file"] for r in csv.DictReader(open(os.path.join(BASE, "balance_train_75.csv"), encoding="utf-8-sig"))}
    s78 = {r["file"] for r in csv.DictReader(open(os.path.join(BASE, "balance_train_78.csv"), encoding="utf-8-sig"))}
    s80 = {r["file"] for r in csv.DictReader(open(os.path.join(BASE, "balance_train_80.csv"), encoding="utf-8-sig"))}
    assert s75 <= s78 <= s80, "최종 중첩 검증 실패"
    print("중첩 사슬 검증: 75 ⊂ 78 ⊂ 80 OK")


if __name__ == "__main__":
    main()
