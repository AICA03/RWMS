# -*- coding: utf-8 -*-
"""11/13~14 팀장 지시 증강 실험(queue_v11_aug.sh) 보고용 표 — 전부 데이터셋 811 · 트랙 B · 811 검증 1,205장.

11/18 부터 채점 라벨의 기본값은 811c(놓침 재검 정정 — 검증 10행 · 결함 347 → 351)다. 보고서 v11_aug_1116.md 의 표는
재검 전 라벨로 뽑은 것이다 — 그 표를 다시 내려면 --v8c-val · --add-val 에 --srv-* 의 기본 경로를 준다.

회수한 런 폴더(metrics.json·preds.csv)를 rescore_preds.score_run 으로 채점해 마크다운 표를 출력한다(파일은 쓰지 않는다).
끝난 런만 집계하므로 큐가 도는 중에도 돌릴 수 있다. 조건은 학습 중 무작위 자르기 유무로 두 묶음이다 —
자르기 있음(11/13 까지의 조건 · 기준 Boc6) / 자르기 끔(11/14 팀장 확정 조건 · 기준 Boc6nocrop).

  ① 서버 metrics.json 대조(방법 검증)
  ② 묶음별 전 지표 표(조건별 시드 평균 ± σ) + 시드별 값
  ③ 짝 비교: 같은 시드에서 조건 − 그 묶음의 기준, 변형본 − 반복(같은 배수)
  ④ 결함별: 종류 정답 · 정상으로 놓침 · 다른 결함으로 답함
  ⑤ 묶음의 기준 세 시드가 모두 놓친 결함 사진을 몇 장 되찾았나 · 모두 잡던 사진을 몇 장 새로 놓쳤나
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

# (묶음 이름, 기준 태그, [(태그, 표기)], [(변형본, 반복)] — 같은 배수 짝)
GROUPS = [
    ("자르기 있음", "Boc6",
     [("Boc6", "기준(과볼록 반복 ×6)"), ("Boc6cb2", "크랙·용락 반복 ×2"), ("Boc6cb4", "크랙·용락 반복 ×4"),
      ("Bocaug4", "과볼록 변형본 ×4"), ("Bocaug6", "과볼록 변형본 ×6"), ("Boc4", "과볼록 반복 ×4")],
     [("Bocaug4", "Boc4"), ("Bocaug6", "Boc6")]),
    ("자르기 끔", "Boc6nocrop",
     [("Boc6nocrop", "기준(과볼록 반복 ×6)"), ("Boc6c4nocrop", "크랙만 반복 ×4"), ("Boc6b4nocrop", "용락만 반복 ×4"),
      ("Bocaug2nocrop", "과볼록 변형본 ×2"), ("Bocaug4nocrop", "과볼록 변형본 ×4"), ("Bocaug6nocrop", "과볼록 변형본 ×6"),
      ("Bocaug8nocrop", "과볼록 변형본 ×8"), ("Boc2nocrop", "과볼록 반복 ×2"), ("Boc4nocrop", "과볼록 반복 ×4"),
      ("Boc8nocrop", "과볼록 반복 ×8")],
     [("Bocaug2nocrop", "Boc2nocrop"), ("Bocaug4nocrop", "Boc4nocrop"), ("Bocaug6nocrop", "Boc6nocrop"),
      ("Bocaug8nocrop", "Boc8nocrop")]),
]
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
    # 채점 라벨 = 811c(11/18 놓침 재검 정정 — 검증 10행). 서버 metrics.json 은 런을 돌린 때의 라벨로 쓰였으므로
    # 방법 검증(①)은 재검 전 라벨(--srv-*)과도 맞춰 본다 — 둘 중 하나와 같으면 통과.
    ap.add_argument("--v8c-val", default="C:/data/dataset_v11c_roots/dataset_v7cc/val_manifest.csv")
    ap.add_argument("--add-val", default="C:/data/dataset_v11c_roots/811c/val_manifest.csv")
    ap.add_argument("--srv-v8c-val", default="C:/data/dataset_v8c_roots/dataset_v7c/val_manifest.csv")
    ap.add_argument("--srv-add-val", default="C:/data/dataset_v11add/811/val_manifest.csv")
    args = ap.parse_args()

    def load_labels(paths):
        out = {}
        for path in paths:
            with open(path, encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    out[r["file"]] = (LABEL_TO_CLASS[r["label"].strip()], (r.get("part_no") or "").strip())
        return out

    labels = load_labels((args.v8c_val, args.add_val))
    srv_labels = load_labels((args.srv_v8c_val, args.srv_add_val))
    defects = [f for f, (g, _) in labels.items() if g != GOOD]

    def run_dir(tag, s):
        return os.path.join(args.runs_dir, "v11_811_%s_26s_1120rectS_s%d" % (tag, s))

    met, preds = {}, {}
    for tag in sorted({t for _, _, conds, _ in GROUPS for t, _ in conds}):
        for s in SEEDS:
            d = run_dir(tag, s)
            if not os.path.isfile(os.path.join(d, "metrics.json")):
                continue
            m = score_run(d, labels, FIX)
            a = json.load(open(os.path.join(d, "metrics.json"), encoding="utf-8"))["argmax"]
            assert any((c["miss"], c["over"]) == (a["miss"], a["over"]) and abs(c["macro"] - a["macro_f1_present"]) < 1e-4
                       for c in (m, score_run(d, srv_labels, FIX))), (tag, s)
            met[(tag, s)] = m
            with open(os.path.join(d, "preds.csv"), encoding="utf-8-sig", newline="") as f:
                preds[(tag, s)] = {r["file"]: r for r in csv.DictReader(f)}
    any_m = next(iter(met.values()))
    print("서버 metrics.json 대조 통과: %d런 · 평가 %d장(결함 %d · 정상 %d)" % (
        len(met), any_m["n"], any_m["n_defect"], any_m["n_good"]))

    for gname, base, all_conds, aug_rep in GROUPS:
        conds = [(t, n) for t, n in all_conds if any((t, s) in met for s in SEEDS)]
        if not conds:
            continue
        names = dict(all_conds)
        seeds = {t: [s for s in SEEDS if (t, s) in met] for t, _ in conds}
        print("\n\n## %s\n" % gname)
        print("### 전 지표 (811 검증 · 시드 평균 ± σ)\n")
        print("| 지표 | " + " | ".join("%s (시드 %d)" % (n, len(seeds[t])) for t, n in conds) + " |")
        print("|---|" + "---|" * len(conds))
        for name, key, fmt in ROWS:
            print("| %s | %s |" % (name, " | ".join(
                (fmt + " ± " + fmt) % ms([met[(t, s)][key] for s in seeds[t]]) for t, _ in conds)))
        print()
        for name, key in (("미검", "miss"), ("과검", "over"), ("종류 정답", "caught_right"), ("미검 75 고정 → 과검", "over@miss75")):
            print("- 시드별(%s) %s: " % ("/".join(map(str, SEEDS)), name) + " · ".join(
                "%s %s" % (n, "/".join(str(met[(t, s)][key]) for s in seeds[t])) for t, n in conds))

        def pairs(title, pair_list):
            cols = [(a, b, s) for a, b in pair_list for s in SEEDS if (a, s) in met and (b, s) in met]
            if not cols:
                return
            print("\n### %s\n" % title)
            print("| 지표 | " + " | ".join("%s s%d" % (names[a], s) for a, b, s in cols) + " |")
            print("|---|" + "---|" * len(cols))
            for name, key in PAIR:
                fmt = "%+.0f" if key in ("miss", "over", "over@miss75") else "%+.4f"
                print("| %s | %s |" % (name, " | ".join(fmt % (met[(a, s)][key] - met[(b, s)][key]) for a, b, s in cols)))

        reps = {b for _, b in aug_rep}
        pairs("짝 비교 — 같은 시드에서 조건 − 기준", [(t, base) for t, _ in conds if t != base and t not in reps])
        pairs("짝 비교 — 같은 배수 · 같은 시드에서 변형본 − 반복", aug_rep)

        print("\n### 결함별 — 종류 정답 / 정상으로 놓침 / 다른 결함으로 답함 (시드 평균 · 장)\n")
        print("| 조건 | " + " | ".join("%s (%d장)" % (KO[c], sum(v[0] == c for v in labels.values())) for c in KO) + " | 결함 전체 |")
        print("|---|" + "---|" * (len(KO) + 1))
        for t, n in conds:
            cells = []
            for c in list(KO) + [None]:
                cnt = [0, 0, 0]
                for s in seeds[t]:
                    for f in defects:
                        g = labels[f][0]
                        if c and g != c:
                            continue
                        p = preds[(t, s)][f]["pred_class"]
                        cnt[0 if p == g else 1 if p == GOOD else 2] += 1
                cells.append(" / ".join("%.1f" % (v / len(seeds[t])) for v in cnt))
            print("| %s | %s |" % (n, " | ".join(cells)))

        if all((base, s) in met for s in SEEDS):
            lost = [f for f in defects if all(preds[(base, s)][f]["pred_class"] == GOOD for s in SEEDS)]
            kept = [f for f in defects if all(preds[(base, s)][f]["pred_class"] != GOOD for s in SEEDS)]
            print("\n### 이 묶음의 기준 세 시드가 모두 놓친 결함 %d장 · 모두 잡던 결함 %d장이 어떻게 됐나 (시드별)\n" % (len(lost), len(kept)))
            print("| 조건 | 모두 놓치던 %d장 중 잡은 장수 | 그중 크랙 · 기공 | 모두 잡던 %d장 중 놓친 장수 |" % (len(lost), len(kept)))
            print("|---|---|---|---|")
            for t, n in conds:
                if t == base:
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

    # 자르기 끔 − 자르기 있음 (같은 데이터 · 같은 시드)
    cols = [s for s in SEEDS if ("Boc6nocrop", s) in met and ("Boc6", s) in met]
    if cols:
        print("\n\n## 자르기 끔 − 자르기 있음 (과볼록 반복 ×6 · 같은 시드)\n")
        print("| 지표 | " + " | ".join("s%d" % s for s in cols) + " |")
        print("|---|" + "---|" * len(cols))
        for name, key in PAIR:
            fmt = "%+.0f" if key in ("miss", "over", "over@miss75") else "%+.4f"
            print("| %s | %s |" % (name, " | ".join(fmt % (met[("Boc6nocrop", s)][key] - met[("Boc6", s)][key]) for s in cols)))


if __name__ == "__main__":
    main()
