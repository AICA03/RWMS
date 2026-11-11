# -*- coding: utf-8 -*-
"""저장된 preds.csv 를 다른 라벨 매니페스트로 다시 채점한다 — 재추론 없이(이미지별 예측은 라벨과 무관).

용도: 라벨 정정(v8 → v8c) 전후 비교. 정정 전 라벨로 학습한 v8 모델과 정정 라벨로 학습한 v8c 모델을
**같은 평가 라벨(v8c val 820)** 로 나란히 놓는다. 지표 정의는 eval_field_cls.py 와 같다
(argmax 미검·과검·정확도·클래스별 F1·macro·부품 단위·임계값 스윕) + 동일 미검 작동점의 과검.

  python ml/field_cls/rescore_preds.py --manifest C:/data/dataset_v8c_roots/dataset_v7c/val_manifest.csv \
      --runs ml/outputs/ncloud/v8A_26s_1120rectS_s42 ... [--check-metrics] [--fix-miss 40 50]

--check-metrics: 런 폴더의 metrics.json(학습 당시 라벨 기준)과 같은 값이 나오는지 대조한다.
  그 매니페스트로 채점했을 때만 의미가 있다(방법 검증용).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from field_labels import GOOD, LABEL_TO_CLASS  # noqa: E402

THRESHOLDS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]


def f1(tp, fp, fn):
    d = 2 * tp + fp + fn
    return 2 * tp / d if d else 0.0


def score_run(run_dir, labels, fix_miss):
    """labels: file → (클래스명, part_no). preds.csv 에만 있고 labels 에 없는 파일은 뺀다(삭제분)."""
    with open(os.path.join(run_dir, "preds.csv"), encoding="utf-8-sig", newline="") as f:
        preds = [r for r in csv.DictReader(f) if r["file"] in labels]
    assert len(preds) == len(labels), "%s: preds %d행 vs 라벨 %d행" % (run_dir, len(preds), len(labels))
    miss = over = correct = 0
    tp, fp, fn = defaultdict(int), defaultdict(int), defaultdict(int)
    parts = {}
    for r in preds:
        gt, pn = labels[r["file"]]
        top = r["pred_class"]
        correct += top == gt
        miss += gt != GOOD and top == GOOD
        over += gt == GOOD and top != GOOD
        if top == gt and gt != GOOD:
            tp[gt] += 1
        elif top != gt:
            if gt != GOOD:
                fn[gt] += 1
            if top != GOOD:
                fp[top] += 1
        if pn:
            g, d = parts.get(pn, (False, False))
            parts[pn] = (g or gt != GOOD, d or top != GOOD)
    present = sorted({gt for gt, _ in labels.values() if gt != GOOD})
    cls_f1 = {c: f1(tp[c], fp[c], fn[c]) for c in present}
    ds_def = sorted(float(r["defect_score"]) for r in preds if labels[r["file"]][0] != GOOD)
    ds_good = [float(r["defect_score"]) for r in preds if labels[r["file"]][0] == GOOD]
    out = {
        "n": len(preds), "n_defect": len(ds_def), "n_good": len(ds_good),
        "miss": miss, "over": over, "acc": correct / len(preds),
        "macro": sum(cls_f1.values()) / len(cls_f1),
        "part_fn": sum(1 for g, d in parts.values() if g and not d),
        "part_fp": sum(1 for g, d in parts.values() if not g and d),
        "caught_right": sum(tp.values()),
    }
    for c in present:
        out["f1_" + c] = cls_f1[c]
        out["rec_" + c] = tp[c] / max(1, tp[c] + fn[c])
    for t in THRESHOLDS:
        out["sweep_miss_%.2f" % t] = sum(s < t for s in ds_def)
        out["sweep_over_%.2f" % t] = sum(s >= t for s in ds_good)
    for m in fix_miss:  # 결함 점수 하위 m장을 놓치도록 임계값을 잡았을 때의 과검
        thr = ds_def[m]
        out["over@miss%d" % m] = sum(s >= thr for s in ds_good)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True, help="채점에 쓸 <split>_manifest.csv (file·label·part_no 열)")
    ap.add_argument("--runs", nargs="+", required=True, help="preds.csv 가 든 런 폴더들 (이름 끝 _s<시드>)")
    ap.add_argument("--fix-miss", type=int, nargs="*", default=[40, 50], help="동일 미검 작동점")
    ap.add_argument("--check-metrics", action="store_true", help="metrics.json 과 대조(같은 라벨로 채점할 때만)")
    ap.add_argument("--json", default="", help="런별 결과를 저장할 JSON 경로")
    args = ap.parse_args()

    with open(args.manifest, encoding="utf-8-sig", newline="") as f:
        labels = {r["file"]: (LABEL_TO_CLASS[r["label"].strip()], (r.get("part_no") or "").strip())
                  for r in csv.DictReader(f) if r["label"].strip() in LABEL_TO_CLASS}

    by_tag, per_run = defaultdict(list), {}
    for run in args.runs:
        name = os.path.basename(os.path.normpath(run))
        m = score_run(run, labels, args.fix_miss)
        per_run[name] = m
        by_tag[re.sub(r"_s\d+$", "", name)].append(m)
        if args.check_metrics:
            ref = json.load(open(os.path.join(run, "metrics.json"), encoding="utf-8"))
            a = ref["argmax"]
            assert (m["miss"], m["over"]) == (a["miss"], a["over"]), (name, m["miss"], m["over"], a["miss"], a["over"])
            assert abs(m["acc"] - a["image_accuracy"]) < 1e-4 and abs(m["macro"] - a["macro_f1_present"]) < 1e-4, name
            assert (m["part_fn"], m["part_fp"]) == (ref["per_part"]["fn"], ref["per_part"]["fp"]), name
            for t in THRESHOLDS:
                k = "%.2f" % t
                assert (m["sweep_miss_" + k], m["sweep_over_" + k]) == (
                    ref["sweep_defect_score"][k]["miss"], ref["sweep_defect_score"][k]["over"]), (name, k)
    if args.check_metrics:
        print("metrics.json 대조 통과: %d런 (미검·과검·정확도·macro·부품·스윕 전 임계값)" % len(per_run))

    any_run = next(iter(per_run.values()))
    print("평가: %d장 (결함 %d · 정상 %d) — %s" % (any_run["n"], any_run["n_defect"], any_run["n_good"], args.manifest))
    keys = ["miss", "over", "acc", "macro"] + sorted(k for k in any_run if k.startswith("f1_")) \
        + sorted(k for k in any_run if k.startswith("rec_")) + ["caught_right", "part_fn", "part_fp"] \
        + ["over@miss%d" % m for m in args.fix_miss]
    for tag, ms in by_tag.items():
        print("\n[%s] 시드 %d" % (tag, len(ms)))
        for k in keys:
            vals = [x[k] for x in ms]
            mean = sum(vals) / len(vals)
            sd = (sum((v - mean) ** 2 for v in vals) / len(vals)) ** 0.5   # 모표준편차(기존 보고서와 같은 정의)
            fmt = "%.4f" if isinstance(vals[0], float) else "%.1f"
            print(("  %-18s " + fmt + " ± " + fmt + "   (%s)") % (
                k, mean, sd, " / ".join(("%.3f" % v) if isinstance(v, float) else str(v) for v in vals)))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(per_run, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
