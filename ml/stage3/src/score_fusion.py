"""3단계 보론 — 분류와 검출을 합치면 이득이 있는가, 그리고 박스가 위치를 말하는가.

추가 학습이 없다. 예측 원본만 읽는다.

측정 1 — 융합 이득 (축 1)
  분류 단독 · 검출 단독 · 융합(max·평균)을 같은 217장에서 ROC-AUC·AP 로 비교한다.

측정 2 — 미검출 구제 (요구사항에 직결)
  분류가 "정상"이라고 놓친 장을 검출이 잡아내는가. 클래스별로 센다.
  변형·융합불량에서 분류가 40%·33% 놓치는 것을 검출이 얼마나 줄이는지가 핵심이다.

측정 3 — 박스가 위치를 말하는가
  박싱 기준이 "비드 전체에 박스 하나"다. 그러면 결함 종류가 달라도 박스가
  같은 자리에 같은 크기로 그려진다. 그 경우 박스는 "결함이 있다"는 신호일 뿐
  "어디에 있다"를 말하지 못한다. 정답 박스의 위치·크기 분산을 재서 확인한다.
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


def load_cls(glob_pat: str, keep: set) -> dict:
    """시드별 이상 점수를 이미지마다 평균한다."""
    acc = defaultdict(list)
    files = sorted(Path(glob_pat).parent.glob(Path(glob_pat).name))
    for f in files:
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            stem = Path(r["image"]).stem
            if stem in keep:
                acc[stem].append(r["anomaly"])
    return {k: float(np.mean(v)) for k, v in acc.items()}, len(files)


def load_det(pred_dir: Path, mode: str, keep: set) -> dict:
    out = {}
    for f in sorted(pred_dir.glob(f"{mode}_fold*.json")):
        for r in json.loads(f.read_text(encoding="utf-8")):
            stem = Path(r["image"]).stem
            if stem in keep:
                out[stem] = max(r["conf"]) if r["conf"] else 0.0
    return out


def summarize(y: np.ndarray, s: np.ndarray) -> dict:
    return {"roc_auc": round(float(roc_auc_score(y, s)), 4),
            "ap": round(float(average_precision_score(y, s)), 4)}


def gt_geometry(label_dir: Path, stems: list, meta: dict) -> dict:
    """정답 박스의 중심·크기 분산 — 박스가 위치를 구분하는지 본다."""
    rows = []
    for stem in stems:
        p = label_dir / f"{stem}.txt"
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            t = line.split()
            if len(t) >= 5:
                cx, cy, bw, bh = (float(v) for v in t[1:5])
                rows.append({"cls": meta[stem]["category"], "cx": cx, "cy": cy,
                             "area": bw * bh})
    if not rows:
        return {}
    allc = np.array([[r["cx"], r["cy"], r["area"]] for r in rows])
    out = {"n_boxes": len(rows),
           "center_x": {"mean": round(float(allc[:, 0].mean()), 4),
                        "std": round(float(allc[:, 0].std()), 4)},
           "center_y": {"mean": round(float(allc[:, 1].mean()), 4),
                        "std": round(float(allc[:, 1].std()), 4)},
           "area": {"mean": round(float(allc[:, 2].mean()), 4),
                    "std": round(float(allc[:, 2].std()), 4)},
           "per_class": {}}
    for cls in sorted({r["cls"] for r in rows}):
        v = np.array([[r["cx"], r["cy"], r["area"]] for r in rows if r["cls"] == cls])
        out["per_class"][cls] = {"n": len(v),
                                 "cx": round(float(v[:, 0].mean()), 4),
                                 "cy": round(float(v[:, 1].mean()), 4),
                                 "area": round(float(v[:, 2].mean()), 4)}
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index", type=Path, required=True)
    p.add_argument("--cls-glob", required=True)
    p.add_argument("--predictions", type=Path, required=True)
    p.add_argument("--boxing-root", type=Path, required=True)
    p.add_argument("--cls-threshold", type=float, default=0.80, help="분류 운용 임계값")
    p.add_argument("--det-threshold", type=float, default=0.20, help="검출 운용 임계값")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    index = json.loads(args.index.read_text(encoding="utf-8"))
    meta = {Path(r["image"]).stem: r for r in index["records"] if r["official_part"] == "val"}
    keep = set(meta)
    truth = {k: int(v["category"] != "Good") for k, v in meta.items()}

    cls, n_seeds = load_cls(args.cls_glob, keep)
    det = load_det(args.predictions, "box", keep)
    stems = sorted(set(cls) & set(det))
    print(f"공통 {len(stems)}장 · 분류 시드 {n_seeds}개 평균 · 검출 5조각")

    y = np.array([truth[s] for s in stems])
    c = np.array([cls[s] for s in stems])
    d = np.array([det[s] for s in stems])

    # ── 측정 1: 융합 이득 ────────────────────────────────────────
    variants = {"분류 단독": c, "검출 단독": d,
                "융합 max": np.maximum(c, d), "융합 평균": (c + d) / 2}
    print(f"\n=== 측정 1 · 융합 이득 (공통 {len(stems)}장) ===")
    fusion = {}
    for name, s in variants.items():
        fusion[name] = summarize(y, s)
        print(f"  {name:<10} ROC-AUC {fusion[name]['roc_auc']:.4f} · AP {fusion[name]['ap']:.4f}")

    # ── 측정 2: 미검출 구제 ─────────────────────────────────────
    print(f"\n=== 측정 2 · 미검출 구제 (분류 임계값 {args.cls_threshold} · 검출 {args.det_threshold}) ===")
    rescue = {}
    per_cls = defaultdict(lambda: {"n": 0, "cls_miss": 0, "rescued": 0})
    for s in stems:
        if not truth[s]:
            continue
        cat = meta[s]["category"]
        per_cls[cat]["n"] += 1
        if cls[s] < args.cls_threshold:                 # 분류가 "정상"이라고 놓침
            per_cls[cat]["cls_miss"] += 1
            if det[s] >= args.det_threshold:            # 검출은 잡음
                per_cls[cat]["rescued"] += 1
    print(f"  {'클래스':<24} {'결함':>5} {'분류미검출':>10} {'검출이구제':>10} {'구제후미검출':>12}")
    tot_n = tot_miss = tot_res = 0
    for cat, v in sorted(per_cls.items(), key=lambda x: -x[1]["cls_miss"]):
        after = v["cls_miss"] - v["rescued"]
        rescue[cat] = {**v, "miss_rate": round(v["cls_miss"] / v["n"], 4),
                       "miss_rate_after": round(after / v["n"], 4)}
        tot_n += v["n"]; tot_miss += v["cls_miss"]; tot_res += v["rescued"]
        print(f"  {cat:<24} {v['n']:>5} {v['cls_miss']:>10} {v['rescued']:>10} "
              f"{after:>12}  ({v['cls_miss']/v['n']:.3f} → {after/v['n']:.3f})")
    print(f"  {'합계':<24} {tot_n:>5} {tot_miss:>10} {tot_res:>10} {tot_miss-tot_res:>12}"
          f"  ({tot_miss/tot_n:.3f} → {(tot_miss-tot_res)/tot_n:.3f})")

    # ── 측정 3: 박스가 위치를 말하는가 ──────────────────────────
    geo = gt_geometry(args.boxing_root / "labels" / "train", stems, meta)
    print(f"\n=== 측정 3 · 정답 박스 기하 (박스 {geo.get('n_boxes', 0)}개) ===")
    if geo:
        print(f"  중심 x  평균 {geo['center_x']['mean']:.3f} ± {geo['center_x']['std']:.3f}")
        print(f"  중심 y  평균 {geo['center_y']['mean']:.3f} ± {geo['center_y']['std']:.3f}")
        print(f"  면적    평균 {geo['area']['mean']:.4f} ± {geo['area']['std']:.4f}")
        print(f"\n  {'클래스':<24} {'박스':>5} {'중심x':>8} {'중심y':>8} {'면적':>8}")
        for cls_name, v in sorted(geo["per_class"].items()):
            print(f"  {cls_name:<24} {v['n']:>5} {v['cx']:>8.3f} {v['cy']:>8.3f} {v['area']:>8.4f}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({
        "n_common": len(stems), "n_cls_seeds": n_seeds,
        "cls_threshold": args.cls_threshold, "det_threshold": args.det_threshold,
        "fusion": fusion, "rescue": rescue, "gt_geometry": geo,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {args.out}")


if __name__ == "__main__":
    main()
