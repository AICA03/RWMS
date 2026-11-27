"""3단계 축 1 — 이미지 단위 이상 탐지. 네 태스크를 같은 지표로 잰다.

네 태스크를 모두 "이미지 1장 -> 이상 점수 하나" 로 환산한다.
서비스 판정 단위가 이미지 1장이므로(v2.3 B-6) 인위적인 환산이 아니라 운용 형태다.
  분류(C·D) : 결함 10종 점수의 최댓값
  검출·세그(A·B) : 예측된 박스·마스크 conf 의 최댓값 (없으면 0)

주지표는 ROC-AUC 와 AP 다. 임계값 무관이라 임계값 선택이 비교를 오염시키지 않는다.
임계값별 재현율·정밀도·F1 과 정상 판재 오탐은 함께 싣는다.

반복의 뜻이 태스크마다 다르다 — 이것을 보고서에 반드시 적는다.
  C·D : 시드 5개 (같은 데이터를 5번 학습)
  A·B : 조각 5개 (데이터를 5로 나눠 각자 학습) -> 조각별 부분집합에서 잰 값의 흔들림
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

THRESHOLDS = [0.10, 0.20, 0.30, 0.50, 0.80]


def threshold_metrics(y: np.ndarray, s: np.ndarray, thr: float) -> dict:
    pred = (s >= thr).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum()); fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    rec = tp / (tp + fn) if tp + fn else 0.0
    prec = tp / (tp + fp) if tp + fp else 0.0
    return {
        "recall": round(rec, 4), "precision": round(prec, 4),
        "f1": round(2 * rec * prec / (rec + prec), 4) if rec + prec else 0.0,
        "miss_rate": round(fn / (tp + fn), 4) if tp + fn else 0.0,      # 결함을 정상이라 한 비율
        "good_fp_rate": round(fp / (fp + tn), 4) if fp + tn else 0.0,   # 정상을 결함이라 한 비율
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }


def summarize(y: np.ndarray, s: np.ndarray) -> dict:
    out = {"n": int(len(y)), "n_defect": int(y.sum()), "n_good": int((1 - y).sum()),
           "roc_auc": round(float(roc_auc_score(y, s)), 4),
           "ap": round(float(average_precision_score(y, s)), 4),
           "thresholds": {f"{t:.2f}": threshold_metrics(y, s, t) for t in THRESHOLDS}}
    return out


def load_det(name: str, pred_dir: Path, mode: str, keep: set) -> dict:
    """조각별 예측에서 이미지별 최대 conf 를 뽑는다."""
    per_repeat = defaultdict(dict)
    for f in sorted(pred_dir.glob(f"{mode}_fold*.json")):
        for r in json.loads(f.read_text(encoding="utf-8")):
            stem = Path(r["image"]).stem
            if stem not in keep:
                continue
            per_repeat[r["fold"]][stem] = max(r["conf"]) if r["conf"] else 0.0
    return {"name": name, "repeat_kind": "fold", "scores": per_repeat}


def load_cls(name: str, files: list[Path], keep: set) -> dict:
    per_repeat = defaultdict(dict)
    for i, f in enumerate(sorted(files)):
        d = json.loads(f.read_text(encoding="utf-8"))
        tag = d.get("tag", f.stem)
        for r in d["rows"]:
            stem = Path(r["image"]).stem
            if stem in keep:
                per_repeat[tag][stem] = r["anomaly"]
    return {"name": name, "repeat_kind": "seed", "scores": per_repeat}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index", type=Path, required=True)
    p.add_argument("--det", action="append", default=[], metavar="이름:폴더:모드")
    p.add_argument("--cls", action="append", default=[], metavar="이름:글롭")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    index = json.loads(args.index.read_text(encoding="utf-8"))
    common = {Path(r["image"]).stem: r for r in index["records"] if r["official_part"] == "val"}
    truth = {k: int(v["category"] != "Good") for k, v in common.items()}
    keep = set(common)
    print(f"축 1 공통 평가셋 {len(keep)}장 (결함 {sum(truth.values())} · 정상 {len(keep) - sum(truth.values())})")

    entries = []
    for spec in args.det:
        name, folder, mode = spec.split(":")
        entries.append(load_det(name, Path(folder), mode, keep))
    for spec in args.cls:
        name, glob = spec.split(":", 1)
        entries.append(load_cls(name, sorted(Path(glob).parent.glob(Path(glob).name)), keep))

    result = {"common_eval_size": len(keep), "entries": {}}
    for e in entries:
        if not e["scores"]:
            print(f"[{e['name']}] 예측 없음 — 건너뛴다"); continue
        merged, per_repeat = {}, {}
        for rep, d in e["scores"].items():
            stems = sorted(d)
            y = np.array([truth[s] for s in stems]); sc = np.array([d[s] for s in stems])
            if len(set(y)) > 1:                       # 한 클래스뿐이면 AUC 정의 안 됨
                per_repeat[str(rep)] = summarize(y, sc)
            merged.update(d)
        stems = sorted(merged)
        y = np.array([truth[s] for s in stems]); sc = np.array([merged[s] for s in stems])
        overall = summarize(y, sc)
        aucs = [v["roc_auc"] for v in per_repeat.values()]
        aps = [v["ap"] for v in per_repeat.values()]
        overall["repeat_kind"] = e["repeat_kind"]
        overall["n_repeats"] = len(per_repeat)
        overall["roc_auc_repeat_mean"] = round(float(np.mean(aucs)), 4) if aucs else None
        overall["roc_auc_repeat_std"] = round(float(np.std(aucs)), 4) if aucs else None
        overall["ap_repeat_mean"] = round(float(np.mean(aps)), 4) if aps else None
        overall["ap_repeat_std"] = round(float(np.std(aps)), 4) if aps else None
        overall["per_repeat"] = per_repeat
        result["entries"][e["name"]] = overall
        print(f"[{e['name']:<14}] n={overall['n']:>4} ROC-AUC {overall['roc_auc']:.4f} "
              f"AP {overall['ap']:.4f}  반복({e['repeat_kind']}) {overall['n_repeats']}개 "
              f"AP {overall['ap_repeat_mean']} ± {overall['ap_repeat_std']}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {args.out}")


if __name__ == "__main__":
    main()
