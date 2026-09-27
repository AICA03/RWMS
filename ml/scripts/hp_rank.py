"""2·3단계 선별 결과를 순위대로 출력한다. 4단계 후보를 고르는 데 쓴다.

선별은 조각 0 하나이므로 판정이 아니다 — 후보를 줄이는 데만 쓴다.
채택은 5조각에서 `평균차이 > 0.015` + `부호 5/5` 로만 한다.

사용:
    python scripts/hp_rank.py            # 표
    python scripts/hp_rank.py --top 2    # 이름만 2개 (스크립트용)
"""

from __future__ import annotations

import argparse
import glob
import json
import os

RUNS = "/data/runs/fp_output"


def rows() -> list:
    out = []
    for path in glob.glob("%s/hp[23]-*-f0/seed42/eval_last/metrics.json" % RUNS):
        run_id = os.path.basename(path.split("/seed42")[0])
        name = run_id.split("-", 1)[1].rsplit("-f0", 1)[0]
        m = json.load(open(path, encoding="utf-8"))
        out.append({
            "name": name,
            "f1": m["metrics"]["macro"]["f1@0.80"],
            "map": m["metrics"]["map"],
            "auc": m["metrics"]["roc_auc_binary"],
            "burn": m["metrics"]["per_label"]["Burnthrough"]["f1@0.80"],
            "epochs": (m.get("conditions") or {}).get("epochs_ran"),
            "hparams": (m.get("conditions") or {}).get("hparams") or {},
        })
    return sorted(out, key=lambda r: -r["f1"])


def baseline():
    path = "%s/hp1-f0/seed42/eval_last/metrics.json" % RUNS
    if not os.path.exists(path):
        return None
    m = json.load(open(path, encoding="utf-8"))
    return m["metrics"]["macro"]["f1@0.80"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=None, help="상위 N개 이름만 한 줄로 출력한다")
    args = parser.parse_args()
    data = rows()
    if args.top:
        print(" ".join(r["name"] for r in data[: args.top]))
        return
    base = baseline()
    print("2·3단계 선별 — 조각 0 · last.pt 기준 (선별은 판정이 아니다)")
    if base is not None:
        print("1단계 기준선 macro F1@0.80 = %.4f\n" % base)
    print("%-8s %10s %9s %8s %8s %7s  %s" % ("후보", "macroF1", "기준선대비", "mAP", "AUC", "에폭", "바꾼 것"))
    for r in data:
        delta = ("%+.4f" % (r["f1"] - base)) if base is not None else "-"
        changed = " ".join("%s=%s" % (k, v) for k, v in sorted(r["hparams"].items())
                           if k not in ("momentum",))
        print("%-8s %10.4f %9s %8.4f %8.4f %7s  %s"
              % (r["name"], r["f1"], delta, r["map"], r["auc"], r["epochs"], changed))


if __name__ == "__main__":
    main()
