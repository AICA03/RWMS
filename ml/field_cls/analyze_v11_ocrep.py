# -*- coding: utf-8 -*-
"""데이터셋 622·811 × 과볼록 ×4·×6 × 트랙 B(queue_v11_ocrep.sh) 보고용 표 — 공통 평가셋(811 검증 1,205장) 기준.

회수한 런 폴더(metrics.json·preds.csv)를 rescore_preds.score_run 으로 채점해 마크다운 표를 출력한다(파일은 쓰지 않는다).
811 검증 ⊂ 622 검증이라 622 런의 preds.csv(1,580장)에서 811 검증에 든 사진만 다시 채점하면 두 분할을 같은 사진으로 비교할 수 있다.
811 런을 622 검증으로 채점하면 누설이다(622 에만 있는 검증 375장은 811 의 학습).

  ① 자기 검증셋 채점값이 서버 metrics.json 과 같은지 대조(방법 검증)
  ② 공통 평가셋 전 지표 표(조건 4개 · 시드 평균 ± σ) + 시드별 값
  ③ 짝 비교: 같은 배수·시드에서 811 − 622, 같은 분할·시드에서 ×6 − ×4
  ④ 차수별 분해: 2~8차(v8c 검증 820장) / 9~11차 추가분(385장)
  ⑤ 과볼록: 맞힌 장수 · 과볼록이라 답한 장수 · 과볼록 점수 0.5 이상

  python ml/field_cls/analyze_v11_ocrep.py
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
from field_labels import LABEL_TO_CLASS  # noqa: E402
from rescore_preds import score_run  # noqa: E402

CONDS = [("622", 4), ("622", 6), ("811", 4), ("811", 6)]
SEEDS = [42, 1337, 2026]
FIX = [60, 75, 90]
TARGET = "overconvex"
ROWS = [("미검", "miss", "%.1f"), ("과검", "over", "%.1f"), ("정확도", "acc", "%.4f"), ("macro F1(4)", "macro", "%.4f"),
        ("기공 F1", "f1_porosity", "%.3f"), ("크랙 F1", "f1_crack", "%.3f"), ("용락 F1", "f1_burnthrough", "%.3f"),
        ("과볼록 F1", "f1_overconvex", "%.3f"), ("기공 재현율", "rec_porosity", "%.3f"), ("크랙 재현율", "rec_crack", "%.3f"),
        ("용락 재현율", "rec_burnthrough", "%.3f"), ("과볼록 재현율", "rec_overconvex", "%.3f"),
        ("종류 정답(장)", "caught_right", "%.1f"), ("부품 놓침", "part_fn", "%.1f"), ("부품 오검", "part_fp", "%.1f")] + [
        ("미검 %d 고정 → 과검" % m, "over@miss%d" % m, "%.1f") for m in FIX]
PAIR = [("미검", "miss"), ("과검", "over"), ("정확도", "acc"), ("macro F1(4)", "macro"), ("과볼록 F1", "f1_overconvex"),
        ("미검 75 고정 → 과검", "over@miss75")]


def ms(vals):
    mu = sum(vals) / len(vals)
    return mu, (sum((v - mu) ** 2 for v in vals) / len(vals)) ** 0.5  # 모표준편차(기존 보고서와 같은 정의)


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["file"]: (LABEL_TO_CLASS[r["label"].strip()], (r.get("part_no") or "").strip())
                for r in csv.DictReader(f) if r["label"].strip() in LABEL_TO_CLASS}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", default=os.path.join(HERE, "..", "outputs", "ncloud"))
    ap.add_argument("--v8c-val", default="C:/data/dataset_v8c_roots/dataset_v7c/val_manifest.csv")
    ap.add_argument("--add-root", default="C:/data/dataset_v11add", help="make_dataset_v11.py 산출 폴더")
    args = ap.parse_args()

    old = load(args.v8c_val)  # 2~8차 검증(두 분할 공통)
    new = {sp: load(os.path.join(args.add_root, sp, "val_manifest.csv")) for sp in ("622", "811")}
    assert set(new["811"]) <= set(new["622"]), "포함 구조가 아니다"
    common = dict(old, **new["811"])

    def run_dir(sp, oc, s):
        return os.path.join(args.runs_dir, "v11_%s_Boc%d_26s_1120rectS_s%d" % (sp, oc, s))

    done = [(sp, oc, s) for sp, oc in CONDS for s in SEEDS if os.path.isfile(os.path.join(run_dir(sp, oc, s), "metrics.json"))]
    for sp, oc, s in done:  # ① 자기 검증셋으로 채점한 값이 서버 값과 같아야 한다
        m = score_run(run_dir(sp, oc, s), dict(old, **new[sp]), FIX)
        a = json.load(open(os.path.join(run_dir(sp, oc, s), "metrics.json"), encoding="utf-8"))["argmax"]
        assert (m["miss"], m["over"]) == (a["miss"], a["over"]) and abs(m["macro"] - a["macro_f1_present"]) < 1e-4, (sp, oc, s)
    print("서버 metrics.json 대조 통과: %d런(자기 검증셋 — 622 %d장 · 811 %d장)" % (
        len(done), len(old) + len(new["622"]), len(old) + len(new["811"])))

    def table(labels, title, rows=ROWS):
        met = {k: score_run(run_dir(*k), labels, FIX) for k in done}
        seeds = {c: [s for s in SEEDS if c + (s,) in met] for c in CONDS}
        any_m = next(iter(met.values()))
        print("\n### %s — %d장(결함 %d · 정상 %d)" % (title, any_m["n"], any_m["n_defect"], any_m["n_good"]))
        print("\n| 지표 | " + " | ".join("%s ×%d (시드 %d)" % (sp, oc, len(seeds[(sp, oc)])) for sp, oc in CONDS) + " |")
        print("|---|" + "---|" * len(CONDS))
        for name, key, fmt in rows:
            print("| %s | %s |" % (name, " | ".join(
                (fmt + " ± " + fmt) % ms([met[c + (s,)][key] for s in seeds[c]]) for c in CONDS)))
        return met, seeds

    met, seeds = table(common, "공통 평가셋(811 검증)")
    print()
    for name, key in (("미검", "miss"), ("과검", "over"), ("종류 정답", "caught_right")):
        print("시드별 %s: " % name + " · ".join(
            "%s×%d %s" % (sp, oc, "/".join(str(met[(sp, oc, s)][key]) for s in seeds[(sp, oc)])) for sp, oc in CONDS))

    def pairs(title, a_of, b_of, groups):
        print("\n| %s | " % title + " | ".join("%s s%d" % g for g in groups) + " | 평균 | 부호(+/−/0) |")
        print("|---|" + "---|" * (len(groups) + 2))
        for name, key in PAIR:
            d = [met[b_of(g)][key] - met[a_of(g)][key] for g in groups]
            fmt = "%+.4f" if key in ("acc", "macro", "f1_overconvex") else "%+.0f"
            print("| %s | %s | %s | %d/%d/%d |" % (name, " | ".join(fmt % v for v in d), ("%+.4f" if "4f" in fmt else "%+.1f") % (
                sum(d) / len(d)), sum(v > 0 for v in d), sum(v < 0 for v in d), sum(v == 0 for v in d)))

    both = [s for s in SEEDS if all(c + (s,) in met for c in CONDS)]
    pairs("811 − 622 (같은 배수·시드)", lambda g: ("622", int(g[0][1:]), g[1]), lambda g: ("811", int(g[0][1:]), g[1]),
          [("×%d" % oc, s) for oc in (4, 6) for s in both])
    pairs("×6 − ×4 (같은 분할·시드)", lambda g: (g[0], 4, g[1]), lambda g: (g[0], 6, g[1]),
          [(sp, s) for sp in ("622", "811") for s in both])

    sub = [r for r in ROWS if not r[1].startswith("over@")]  # 고정 미검 장수는 부분집합마다 뜻이 달라 뺀다
    table(old, "차수별 — 2~8차(v8c 검증)", sub)
    table(new["811"], "차수별 — 9~11차 추가분(811 검증)", sub)

    oc_files = sorted(f for f, v in common.items() if v[0] == TARGET)
    print("\n| 조건 | 과볼록 %d장 중 맞힌 장수(시드별) | 과볼록이라 답한 장수(시드별) | 과볼록 점수 0.5 이상(시드별) |" % len(oc_files))
    print("|---|---|---|---|")
    for sp, oc in CONDS:
        hit, called, head = [], [], []
        for s in seeds[(sp, oc)]:
            with open(os.path.join(run_dir(sp, oc, s), "preds.csv"), encoding="utf-8-sig", newline="") as f:
                p = {r["file"]: r for r in csv.DictReader(f) if r["file"] in common}
            hit.append(sum(p[f]["pred_class"] == TARGET for f in oc_files))
            called.append(sum(r["pred_class"] == TARGET for r in p.values()))
            head.append(sum(float(p[f][TARGET]) >= 0.5 for f in oc_files))
        print("| %s ×%d | %s | %s | %s |" % (sp, oc, *(" · ".join(map(str, v)) for v in (hit, called, head))))

    # ⑥ 결함 사진만: 종류까지 맞힌 비율(주 라벨 기준) · 정상으로 놓친 비율 · 다른 결함으로 답한 비율, 전체와 결함별
    aux = {}
    for path in (args.v8c_val, os.path.join(args.add_root, "811", "val_manifest.csv")):
        with open(path, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                aux[r["file"]] = {LABEL_TO_CLASS[x.strip()] for x in (r["label2"], r["label3"]) if x.strip() in LABEL_TO_CLASS}
    ko = {"porosity": "기공", "crack": "크레이터 크랙", "burnthrough": "용락", "overconvex": "과볼록"}
    conf = {g: {p: 0 for p in list(ko) + ["good"]} for g in ko}  # 정답 라벨 → 답 (전 런 합)
    print("\n| 조건 | 결함 | 장수 | 종류 정답 | 정상으로 놓침 | 다른 결함으로 답함 | 그중 보조 라벨과 일치 |")
    print("|---|---|---|---|---|---|---|")
    for sp, oc in CONDS:
        cnt = {g: [0, 0, 0, 0] for g in list(ko) + ["all"]}  # 정답 · 정상 · 다른 결함 · 다른 결함 중 보조 라벨 일치
        for s in seeds[(sp, oc)]:
            with open(os.path.join(run_dir(sp, oc, s), "preds.csv"), encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    g = common.get(r["file"], ("good",))[0]
                    if g == "good":
                        continue
                    p = r["pred_class"]
                    conf[g][p] += 1
                    i = 0 if p == g else 1 if p == "good" else 2
                    for k in (g, "all"):
                        cnt[k][i] += 1
                        cnt[k][3] += i == 2 and p in aux[r["file"]]
        n_seed = len(seeds[(sp, oc)])
        for g in ["all"] + list(ko):
            n = sum(cnt[g][:3]) / n_seed
            print("| %s ×%d | %s | %d | %s | %.1f장 |" % (sp, oc, "결함 전체" if g == "all" else ko[g], n, " | ".join(
                "%.1f장 (%.1f%%)" % (v / n_seed, 100 * v / n_seed / n) for v in cnt[g][:3]), cnt[g][3] / n_seed))
    print("\n| 정답 라벨 \\ 답 (전 런 합 %d런) | " % len(done) + " | ".join(ko.values()) + " | 정상 |")
    print("|---|" + "---|" * (len(ko) + 1))
    for g in ko:
        print("| %s | %s |" % (ko[g], " | ".join(str(conf[g][p]) for p in list(ko) + ["good"])))


if __name__ == "__main__":
    main()
