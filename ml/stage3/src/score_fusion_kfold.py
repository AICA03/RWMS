"""융합 이득을 조각 기준으로 다시 잰다 — 217장에서 1,031장으로 넓힌다. 학습 0회.

왜 다시 재나
  6차에서 "분류가 놓친 결함을 검출이 구제한다 — 미검출률 0.158 -> 0.013"을 얻었고,
  이것이 3단계 결론(주 채널 = 분류 · 보조 채널 = 검출)의 근거다. 스크럼 안건 3번이 여기 걸려 있다.
  그런데 그 측정은 **박싱 ∩ 공식 val = 217장** 단일 분할 결과였다.

  13차 이후 모든 세션이 조각 하나에서 정확히 한 번 평가되므로, 박싱 1,031장 **전부**를
  쓸 수 있다(시험셋 배치는 0장 — v9 는 이미 정리돼 있다). 4.75배다.

누수 방지 — 이미지마다 두 예측을 서로 다른 분할에서 가져온다.
  분류: 그 이미지의 배치가 val 인 조각(kfold5)의 모델
  검출: 그 이미지가 속한 검출 조각의 모델(box_fold*)
  둘 다 그 이미지를 학습하지 않았다. 두 분할이 서로 다른 것은 문제되지 않는다.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index", default="/data/work/stage3/data/boxing_index.json")
    p.add_argument("--cls-dir", default="/data/runs/stage3/preds_cls")
    p.add_argument("--cls-prefix", default="kf")
    p.add_argument("--det-dir", default="/data/runs/stage3/predictions")
    p.add_argument("--splits", default="/data/fp_output/splits/kfold5_s42test_f%d.json")
    p.add_argument("--folds", type=int, default=5)
    p.add_argument("--cls-th", type=float, default=0.80)
    p.add_argument("--det-th", type=float, default=0.20)
    p.add_argument("--out", required=True)
    a = p.parse_args()

    idx = json.loads(Path(a.index).read_text(encoding="utf-8"))
    meta = {r["image"]: r for r in idx["records"]}

    fold_of = {}
    for k in range(a.folds):
        sp = json.loads(Path(a.splits % k).read_text(encoding="utf-8"))
        for d in sp["splits"]["val"]:
            fold_of[d] = k

    # 분류 — 배치가 val 인 조각의 예측만 고른다
    cls = {}
    for k in range(a.folds):
        doc = json.loads((Path(a.cls_dir) / ("%s%d.json" % (a.cls_prefix, k))).read_text(encoding="utf-8"))
        for row in doc["rows"]:
            m = meta.get(row["image"])
            if m and fold_of.get(m["batch"]) == k:
                cls[row["image"]] = row

    # 검출 — 그 이미지가 속한 검출 조각의 예측
    det = {}
    for k in range(a.folds):
        f = Path(a.det_dir) / ("box_fold%d.json" % k)
        if not f.exists():
            continue
        for row in json.loads(f.read_text(encoding="utf-8")):
            det[row["image"]] = max(row.get("conf") or [0.0])

    # 분류는 "train/이름.jpg", 검출은 "이름.jpg" 로 키를 쓴다. 파일명으로 맞춘다.
    det_by_name = {Path(d).name: v for d, v in det.items()}
    rows, no_det = [], []
    for im, c in sorted(cls.items()):
        d = det_by_name.get(Path(im).name)
        if d is None:
            no_det.append(im)
            continue
        rows.append({
            "image": im, "category": meta[im]["category"],
            "is_defect": meta[im]["category"] != "Good",
            "cls": float(c["anomaly"]), "det": float(d),
        })
    if no_det:
        print("검출 예측이 없어 제외: %d장" % len(no_det))

    n_def = sum(1 for r in rows if r["is_defect"])
    miss_cls = [r for r in rows if r["is_defect"] and r["cls"] < a.cls_th]
    rescued = [r for r in miss_cls if r["det"] >= a.det_th]
    still = [r for r in miss_cls if r["det"] < a.det_th]

    per = defaultdict(lambda: {"n": 0, "missed": 0, "rescued": 0})
    for r in rows:
        if not r["is_defect"]:
            continue
        s = per[r["category"]]
        s["n"] += 1
        if r["cls"] < a.cls_th:
            s["missed"] += 1
            if r["det"] >= a.det_th:
                s["rescued"] += 1

    good = [r for r in rows if not r["is_defect"]]
    fp_cls = sum(1 for r in good if r["cls"] >= a.cls_th)
    fp_fuse = sum(1 for r in good if r["cls"] >= a.cls_th or r["det"] >= a.det_th)

    print("=" * 74)
    print("융합 이득 — 조각 기준 (이미지 %d장 · 결함 %d · 정상 %d)" % (len(rows), n_def, len(good)))
    print("비교: 6차는 217장 단일 분할이었다. 지금은 %.1f배다." % (len(rows) / 217))
    print("=" * 74)
    print("%-26s %6s %8s %8s %12s %12s" % ("클래스", "결함", "분류놓침", "검출구제", "분류 미검출", "융합 미검출"))
    for c in sorted(per, key=lambda c: -per[c]["missed"] / max(per[c]["n"], 1)):
        s = per[c]
        m0 = s["missed"] / s["n"]
        m1 = (s["missed"] - s["rescued"]) / s["n"]
        print("%-26s %6d %8d %8d %12.3f %12.3f" % (c, s["n"], s["missed"], s["rescued"], m0, m1))
    print("-" * 74)
    print("%-26s %6d %8d %8d %12.3f %12.3f"
          % ("합계", n_def, len(miss_cls), len(rescued), len(miss_cls) / n_def, len(still) / n_def))
    print()
    print("정상 오탐 — 분류 단독 %d/%d (%.3f) · 융합 %d/%d (%.3f)"
          % (fp_cls, len(good), fp_cls / len(good), fp_fuse, len(good), fp_fuse / len(good)))
    print()
    print("=" * 74)
    print("검출 임계값 스윕 — 융합은 공짜가 아니다")
    print("=" * 74)
    print("미검출을 줄이면 오탐이 는다. 어느 지점에서 쓸지는 현장 비용이 정한다.")
    print("(분류 임계값은 %.2f 고정)" % a.cls_th)
    print()
    print("%8s %14s %14s %12s %12s" % ("검출임계", "융합 미검출", "구제 장수", "정상 오탐", "오탐 장수"))
    print("%8s %14.3f %14s %12.3f %12d" % ("없음", len(miss_cls) / n_def, "-", fp_cls / len(good), fp_cls))
    sweep = []
    for th in [0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90]:
        resc = sum(1 for r in miss_cls if r["det"] >= th)
        miss = (len(miss_cls) - resc) / n_def
        fp = sum(1 for r in good if r["cls"] >= a.cls_th or r["det"] >= th)
        sweep.append({"det_th": th, "miss_rate": miss, "rescued": resc, "fp_rate": fp / len(good), "fp": fp})
        mark = "  <- 현행" if abs(th - a.det_th) < 1e-9 else ""
        print("%8.2f %14.3f %14d %12.3f %12d%s" % (th, miss, resc, fp / len(good), fp, mark))
    print()
    print("분류 단독 대비 오탐이 2배를 넘지 않는 가장 낮은 검출 임계값:")
    cand = [x for x in sweep if x["fp"] <= 2 * fp_cls]
    if cand:
        b = min(cand, key=lambda x: x["det_th"])
        print("  검출 %.2f — 미검출 %.3f (단독 %.3f) · 오탐 %.3f (단독 %.3f)"
              % (b["det_th"], b["miss_rate"], len(miss_cls) / n_def, b["fp_rate"], fp_cls / len(good)))
    else:
        print("  없음 — 어느 임계값에서도 오탐이 2배를 넘는다")
    print()
    print("임계값 — 분류 %.2f · 검출 %.2f" % (a.cls_th, a.det_th))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({
        "n": len(rows), "n_defect": n_def, "cls_th": a.cls_th, "det_th": a.det_th,
        "missed_cls": len(miss_cls), "rescued": len(rescued), "still_missed": len(still),
        "miss_rate_cls": len(miss_cls) / n_def, "miss_rate_fused": len(still) / n_def,
        "fp_cls": fp_cls, "fp_fused": fp_fuse, "n_good": len(good),
        "per_class": dict(per), "det_sweep": sweep,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("저장: %s" % a.out)


if __name__ == "__main__":
    main()
