# -*- coding: utf-8 -*-
"""11/13 팀장 지시 증강 세 갈래(queue_v11_aug.sh) 보고용 표 — 기준(데이터셋 811 · 과볼록 ×6 · 트랙 B)과 같은 811 검증 1,205장.

회수한 런 폴더(metrics.json·preds.csv)를 rescore_preds.score_run 으로 채점해 마크다운 표를 출력한다(파일은 쓰지 않는다).
끝난 런만 집계하므로 큐가 도는 중에도 돌릴 수 있다.

  ① 서버 metrics.json 대조(방법 검증)
  ② 전 지표 표(조건별 시드 평균 ± σ) + 시드별 값
  ③ 짝 비교: 같은 시드에서 조건 − 기준, 변형본 − 반복(같은 배수)
  ④ 결함별: 종류 정답 · 정상으로 놓침 · 다른 결함으로 답함
  ⑤ 기준 세 시드가 모두 놓친 결함 사진을 몇 장 되찾았나 · 기준이 모두 잡던 사진을 몇 장 새로 놓쳤나
  ⑥ 과볼록 상세

  python ml/field_cls/analyze_v11_aug.py
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from field_labels import GOOD, LABEL_TO_CLASS  # noqa: E402
from rescore_preds import score_run  # noqa: E402

BASE = "Boc6"
CONDS = [("Boc6", "기준(과볼록 반복 ×6)"), ("Boc6nocrop", "자르기 끔"), ("Boc6cb2", "크랙·용락 반복 ×2"),
         ("Boc6cb4", "크랙·용락 반복 ×4"), ("Bocaug2", "과볼록 변형본 ×2"), ("Bocaug4", "과볼록 변형본 ×4"),
         ("Bocaug6", "과볼록 변형본 ×6"), ("Bocaug8", "과볼록 변형본 ×8"), ("Boc4", "과볼록 반복 ×4")]
AUG_VS_REP = [("Bocaug4", "Boc4"), ("Bocaug6", "Boc6")]  # 같은 배수의 변형본 − 반복
SEEDS = [42, 1337, 2026]
FIX = [60, 75, 90]
KO = {"porosity": "기공", "crack": "크레이터 크랙", "burnthrough": "용락", "overconvex": "과볼록"}
ROWS = [("미검", "miss", "%.1f"), ("과검", "over", "%.1f"), ("정확도", "acc", "%.4f"), ("macro F1(4)", "macro", "%.4f"),
        ("기공 F1", "f1_porosity", "%.3f"), ("크랙 F1", "f1_crack", "%.3f"), ("용락 F1", "f1_burnthrough", "%.3f"),
        ("과볼록 F1", "f1_overconvex", "%.3f"), ("기공 재현율", "rec_porosity", "%.3f"), ("크랙 재현율", "rec_crack", "%.3f"),
        ("용락 재현율", "rec_burnthrough", "%.3f"), ("과볼록 재현율", "rec_overconvex", "%.3f"),
        ("종류 정답(장)", "caught_right", "%.1f"), ("부품 놓침", "part_fn", "%.1f"), ("부품 오검", "part_fp", "%.1f")] + [
        ("미검 %d 고정 → 과검" % m, "over@miss%d" % m, "%.1f") for m in FIX]
PAIR = [("미검", "miss"), ("과검", "over"), ("정확도", "acc"), ("macro F1(4)", "macro"), ("크랙 재현율", "rec_crack"),
        ("기공 재현율", "rec_porosity"), ("용락 재현율", "rec_burnthrough"), ("과볼록 F1", "f1_overconvex"),
        ("미검 75 고정 → 과검", "over@miss75")]


def ms(vals):
    mu = sum(vals) / len(vals)
    return mu, (sum((v - mu) ** 2 for v in vals) / len(vals)) ** 0.5  # 모표준편차(기존 보고서와 같은 정의)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", default=os.path.join(HERE, "..", "outputs", "ncloud"))
    ap.add_argument("--v8c-val", default="C:/data/dataset_v8c_roots/dataset_v7c/val_manifest.csv")
    ap.add_argument("--add-val", default="C:/data/dataset_v11add/811/val_manifest.csv")
    args = ap.parse_args()

    labels, aux = {}, {}
    for path in (args.v8c_val, args.add_val):
        with open(path, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                labels[r["file"]] = (LABEL_TO_CLASS[r["label"].strip()], (r.get("part_no") or "").strip())
                aux[r["file"]] = {LABEL_TO_CLASS[x.strip()] for x in (r["label2"], r["label3"]) if x.strip() in LABEL_TO_CLASS}

    def run_dir(tag, s):
        return os.path.join(args.runs_dir, "v11_811_%s_26s_1120rectS_s%d" % (tag, s))

    met, preds = {}, {}
    for tag, _ in CONDS:
        for s in SEEDS:
            d = run_dir(tag, s)
            if not os.path.isfile(os.path.join(d, "metrics.json")):
                continue
            m = score_run(d, labels, FIX)
            a = json.load(open(os.path.join(d, "metrics.json"), encoding="utf-8"))["argmax"]
            assert (m["miss"], m["over"]) == (a["miss"], a["over"]) and abs(m["macro"] - a["macro_f1_present"]) < 1e-4, (tag, s)
            met[(tag, s)] = m
            with open(os.path.join(d, "preds.csv"), encoding="utf-8-sig", newline="") as f:
                preds[(tag, s)] = {r["file"]: r for r in csv.DictReader(f)}
    conds = [(t, n) for t, n in CONDS if any((t, s) in met for s in SEEDS)]
    seeds = {t: [s for s in SEEDS if (t, s) in met] for t, _ in conds}
    any_m = next(iter(met.values()))
    print("서버 metrics.json 대조 통과: %d런 · 평가 %d장(결함 %d · 정상 %d)" % (
        len(met), any_m["n"], any_m["n_defect"], any_m["n_good"]))

    print("\n### 전 지표 (811 검증 · 시드 평균 ± σ)\n")
    print("| 지표 | " + " | ".join("%s (시드 %d)" % (n, len(seeds[t])) for t, n in conds) + " |")
    print("|---|" + "---|" * len(conds))
    for name, key, fmt in ROWS:
        print("| %s | %s |" % (name, " | ".join((fmt + " ± " + fmt) % ms([met[(t, s)][key] for s in seeds[t]]) for t, _ in conds)))
    print()
    for name, key in (("미검", "miss"), ("과검", "over"), ("종류 정답", "caught_right"), ("미검 75 고정 → 과검", "over@miss75")):
        print("- 시드별(%s) %s: " % ("/".join(map(str, SEEDS)), name) + " · ".join(
            "%s %s" % (n, "/".join(str(met[(t, s)][key]) for s in seeds[t])) for t, n in conds))

    def pairs(title, pair_list):
        cols = [(a, b, s) for a, b in pair_list for s in SEEDS if (a, s) in met and (b, s) in met]
        if not cols:
            return
        names = dict(CONDS)
        print("\n### %s\n" % title)
        print("| 지표 | " + " | ".join("%s s%d" % (names[a], s) for a, b, s in cols) + " |")
        print("|---|" + "---|" * len(cols))
        for name, key in PAIR:
            fmt = "%+.0f" if key in ("miss", "over", "over@miss75") else "%+.4f"
            print("| %s | %s |" % (name, " | ".join(fmt % (met[(a, s)][key] - met[(b, s)][key]) for a, b, s in cols)))

    pairs("짝 비교 — 같은 시드에서 조건 − 기준", [(t, BASE) for t, _ in conds if t not in (BASE, "Boc4")])
    pairs("짝 비교 — 같은 배수 · 같은 시드에서 변형본 − 반복", AUG_VS_REP)

    print("\n### 결함별 — 종류 정답 / 정상으로 놓침 / 다른 결함으로 답함 (시드 평균 · 장)\n")
    print("| 조건 | " + " | ".join("%s (%d장)" % (KO[c], sum(v[0] == c for v in labels.values())) for c in KO) + " | 결함 전체 |")
    print("|---|" + "---|" * (len(KO) + 1))
    for t, n in conds:
        cells = []
        for c in list(KO) + [None]:
            cnt = [0, 0, 0]
            for s in seeds[t]:
                for f, (g, _) in labels.items():
                    if g == GOOD or (c and g != c):
                        continue
                    p = preds[(t, s)][f]["pred_class"]
                    cnt[0 if p == g else 1 if p == GOOD else 2] += 1
            cells.append(" / ".join("%.1f" % (v / len(seeds[t])) for v in cnt))
        print("| %s | %s |" % (n, " | ".join(cells)))

    if all((BASE, s) in met for s in SEEDS):
        defects = [f for f, (g, _) in labels.items() if g != GOOD]
        lost = [f for f in defects if all(preds[(BASE, s)][f]["pred_class"] == GOOD for s in SEEDS)]
        kept = [f for f in defects if all(preds[(BASE, s)][f]["pred_class"] != GOOD for s in SEEDS)]
        print("\n### 기준 세 시드가 모두 놓친 결함 %d장 · 모두 잡던 결함 %d장이 어떻게 됐나 (시드별)\n" % (len(lost), len(kept)))
        print("| 조건 | 모두 놓치던 %d장 중 잡은 장수 | 그중 크랙 · 기공 | 모두 잡던 %d장 중 놓친 장수 |" % (len(lost), len(kept)))
        print("|---|---|---|---|")
        for t, n in conds:
            if t == BASE:
                continue
            got = [[f for f in lost if preds[(t, s)][f]["pred_class"] != GOOD] for s in seeds[t]]
            print("| %s | %s | %s | %s |" % (
                n, " · ".join(str(len(g)) for g in got),
                " · ".join("%d/%d" % (sum(labels[f][0] == "crack" for f in g), sum(labels[f][0] == "porosity" for f in g)) for g in got),
                " · ".join(str(sum(preds[(t, s)][f]["pred_class"] == GOOD for f in kept)) for s in seeds[t])))

    oc = sorted(f for f, v in labels.items() if v[0] == "overconvex")
    print("\n### 과볼록 (검증 %d장 · 시드별)\n" % len(oc))
    print("| 조건 | 맞힌 장수 | 과볼록이라 답한 장수 | 과볼록 점수 0.5 이상 |")
    print("|---|---|---|---|")
    for t, n in conds:
        print("| %s | %s | %s | %s |" % (
            n, " · ".join(str(sum(preds[(t, s)][f]["pred_class"] == "overconvex" for f in oc)) for s in seeds[t]),
            " · ".join(str(sum(r["pred_class"] == "overconvex" for r in preds[(t, s)].values())) for s in seeds[t]),
            " · ".join(str(sum(float(preds[(t, s)][f]["overconvex"]) >= 0.5 for f in oc)) for s in seeds[t])))


if __name__ == "__main__":
    main()
