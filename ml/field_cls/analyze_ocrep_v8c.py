# -*- coding: utf-8 -*-
"""과볼록 반복 추출 실험(queue_v8c_ocrep.sh) 보고용 표 — 배수 ×1·×2·×4·×6·×8 × 시드, 트랙 A 또는 B.

회수한 런 폴더(metrics.json·preds.csv)를 rescore_preds.score_run 으로 채점해 마크다운 표를 출력한다(파일은 쓰지 않는다).
노션 11/12 🔁 토글·보고서의 표가 전부 여기서 나온다:
  ① 전 지표 표(시드 평균 ± σ, ×1 대비 ★ = 두 σ 합 초과 · ☆ = 큰 쪽 σ 초과) ② 시드별 값 ③ 임계값 스윕
  ④ 과볼록 배수별(맞힌 장수·과볼록이라 답한 장수·오답의 정답 라벨·11장의 예측 분포) ⑤ 과볼록 점수 0.5 이상 기준 장수
  ⑥ 과볼록 사진별.
×1 은 v8c 기준선(v8c{A,B}_26s_1120rectS_s*). 시드가 덜 모인 배수는 있는 시드만 쓴다(머리줄에 시드 수 표기).

  python ml/field_cls/analyze_ocrep_v8c.py --track A
  python ml/field_cls/analyze_ocrep_v8c.py --track B --manifest C:/data/dataset_v8c_roots/dataset_v7c/val_manifest.csv
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from field_labels import CLASS_TO_LABEL, GOOD, LABEL_TO_CLASS  # noqa: E402
from rescore_preds import THRESHOLDS, score_run  # noqa: E402

MULTS = [1, 2, 4, 6, 8]
SEEDS = [42, 1337, 2026]
TARGET = "overconvex"
ROWS = [("미검", "miss", "%.1f"), ("과검", "over", "%.1f"), ("정확도", "acc", "%.4f"), ("macro F1(4)", "macro", "%.4f"),
        ("기공 F1", "f1_porosity", "%.3f"), ("크랙 F1", "f1_crack", "%.3f"), ("용락 F1", "f1_burnthrough", "%.3f"),
        ("과볼록 F1", "f1_overconvex", "%.3f"), ("기공 재현율", "rec_porosity", "%.3f"), ("크랙 재현율", "rec_crack", "%.3f"),
        ("용락 재현율", "rec_burnthrough", "%.3f"), ("과볼록 재현율", "rec_overconvex", "%.3f"),
        ("종류 정답(장)", "caught_right", "%.1f"), ("부품 놓침", "part_fn", "%.1f"), ("부품 오검", "part_fp", "%.1f"),
        ("미검 40 고정 → 과검", "over@miss40", "%.1f"), ("미검 50 고정 → 과검", "over@miss50", "%.1f"),
        ("미검 60 고정 → 과검", "over@miss60", "%.1f")]


def ms(vals):
    mu = sum(vals) / len(vals)
    return mu, (sum((v - mu) ** 2 for v in vals) / len(vals)) ** 0.5  # 모표준편차(기존 보고서와 같은 정의)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", required=True, choices=["A", "B"])
    ap.add_argument("--runs-dir", default=os.path.join(HERE, "..", "outputs", "ncloud"))
    ap.add_argument("--manifest", default="C:/data/dataset_v8c_roots/dataset_v7c/val_manifest.csv")
    args = ap.parse_args()

    with open(args.manifest, encoding="utf-8-sig", newline="") as f:
        man = [r for r in csv.DictReader(f) if r["label"].strip() in LABEL_TO_CLASS]
    labels = {r["file"]: (LABEL_TO_CLASS[r["label"].strip()], (r.get("part_no") or "").strip()) for r in man}
    aux = {r["file"]: [x.strip() for x in (r["label2"], r["label3"]) if x.strip()] for r in man}
    side = {r["file"]: r.get("side", "") for r in man}

    def run_dir(m, s):
        tag = "v8c%s" % args.track if m == 1 else "v8c%soc%d" % (args.track, m)
        return os.path.join(args.runs_dir, "%s_26s_1120rectS_s%d" % (tag, s))

    met, preds = {}, {}
    for m in MULTS:
        for s in SEEDS:
            d = run_dir(m, s)
            if not os.path.isfile(os.path.join(d, "metrics.json")):
                continue
            met[(m, s)] = score_run(d, labels, [40, 50, 60])
            with open(os.path.join(d, "preds.csv"), encoding="utf-8-sig", newline="") as f:
                preds[(m, s)] = {r["file"]: r for r in csv.DictReader(f) if r["file"] in labels}
    seeds = {m: [s for s in SEEDS if (m, s) in met] for m in MULTS}
    any_m = next(iter(met.values()))
    print("트랙 %s · 평가 %d장(결함 %d · 정상 %d) · 런 %d개" % (args.track, any_m["n"], any_m["n_defect"], any_m["n_good"], len(met)))

    def cell(key, m, fmt):
        mu, sd = ms([met[(m, s)][key] for s in seeds[m]])
        mark = ""
        if m != 1:
            bmu, bsd = ms([met[(1, s)][key] for s in seeds[1]])
            diff = abs(mu - bmu)
            mark = " ★" if diff > sd + bsd else (" ☆" if diff > max(sd, bsd) else "")
        return (fmt + " ± " + fmt + "%s") % (mu, sd, mark)

    head = "| 지표 | " + " | ".join("×%d (시드 %d)" % (m, len(seeds[m])) for m in MULTS) + " |"
    print("\n" + head + "\n|---|" + "---|" * len(MULTS))
    for name, key, fmt in ROWS:
        print("| %s | %s |" % (name, " | ".join(cell(key, m, fmt) for m in MULTS)))
    print("| 잡힌 결함 중 종류 정답률 | " + " | ".join("%.1f%%" % (100 * ms(
        [met[(m, s)]["caught_right"] / (met[(m, s)]["n_defect"] - met[(m, s)]["miss"]) for s in seeds[m]])[0]) for m in MULTS) + " |")
    print()
    for name, key in (("미검", "miss"), ("과검", "over"), ("종류 정답", "caught_right")):
        print("시드별 %s: " % name + " · ".join("×%d %s" % (m, "/".join(str(met[(m, s)][key]) for s in seeds[m])) for m in MULTS))

    print("\n| t | " + " | ".join("×%d" % m for m in MULTS) + " |\n|---|" + "---|" * len(MULTS))
    for t in THRESHOLDS:
        k = "%.2f" % t
        print("| %s | %s |" % (k, " | ".join("%.1f / %.1f" % (
            ms([met[(m, s)]["sweep_miss_" + k] for s in seeds[m]])[0],
            ms([met[(m, s)]["sweep_over_" + k] for s in seeds[m]])[0]) for m in MULTS)))

    ko = {c: lab for c, lab in CLASS_TO_LABEL.items()}
    oc_files = sorted(f for f, v in labels.items() if v[0] == TARGET)
    print("\n| 배수 | %d장 중 맞힌 장수(시드별) | 과볼록이라 답한 장수(시드별) | 그중 오답의 정답 라벨(시드 합) | 과볼록 %d장의 예측(시드 합) |" % (
        len(oc_files), len(oc_files)))
    print("|---|---|---|---|---|")
    for m in MULTS:
        tp, called, wrong, dist = [], [], Counter(), Counter()
        for s in seeds[m]:
            p = preds[(m, s)]
            tp.append(sum(1 for f in oc_files if p[f]["pred_class"] == TARGET))
            c = [f for f in p if p[f]["pred_class"] == TARGET]
            called.append(len(c))
            wrong.update(ko[labels[f][0]] for f in c if labels[f][0] != TARGET)
            dist.update(ko[p[f]["pred_class"]] for f in oc_files)
        print("| ×%d | %s | %s | %s | %s |" % (m, " · ".join(map(str, tp)), " · ".join(map(str, called)),
                                           " · ".join("%s %d" % kv for kv in wrong.most_common()) or "없음",
                                           " · ".join("%s %d" % kv for kv in dist.most_common())))
    # 1등 여부와 무관하게 과볼록 점수만으로 센다 — B 는 결함마다 점수를 따로 내서 1등 기준이 과볼록+기공 사진을 놓친다
    no_oc = [f for f in labels if labels[f][0] != TARGET and ko[TARGET] not in aux[f]]
    print("\n| 배수 | 과볼록 %d장 중 과볼록 점수 0.5 이상(시드별) | 과볼록 없는 %d장 중 과볼록 점수 0.5 이상(시드별) |" % (
        len(oc_files), len(no_oc)))
    print("|---|---|---|")
    for m in MULTS:
        print("| ×%d | %s | %s |" % (m, *(" · ".join(
            str(sum(float(preds[(m, s)][f][TARGET]) >= 0.5 for f in fs)) for s in seeds[m]) for fs in (oc_files, no_oc))))
    rep = [(m, s) for m in MULTS[1:] for s in seeds[m]]
    print("\n| 사진 | 공정 | 함께 있는 결함 | ×1 맞힌 런(/%d) | 반복 맞힌 런(/%d) | 반복에서 정상으로 답한 런 | 과볼록 점수 ×1 → 반복 |" % (
        len(seeds[1]), len(rep)))
    print("|---|---|---|---|---|---|---|")
    for f in oc_files:
        b = [preds[(1, s)][f] for s in seeds[1]]
        r = [preds[k][f] for k in rep]
        print("| %s | %s | %s | %d | %d | %d | %.2f → %.2f |" % (
            f.replace(".jpg", ""), side[f], "+".join(aux[f]) or "없음",
            sum(x["pred_class"] == TARGET for x in b), sum(x["pred_class"] == TARGET for x in r),
            sum(x["pred_class"] == GOOD for x in r),
            sum(float(x[TARGET]) for x in b) / len(b), sum(float(x[TARGET]) for x in r) / max(1, len(r))))


if __name__ == "__main__":
    main()
