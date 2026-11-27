"""학습한 분류 모델을 평가한다 — 보고 지표 A~E와 비용 지표를 JSON·그림으로 남긴다.

채점 단위는 이미지 1장이다(v2.3 B-6). 12클래스 softmax 출력을 결함 10종 다중 라벨로 환산해
라벨별 F1·AP를 계산하고, 정상 대 이상 이진 AUC도 함께 낸다.

사용: python src/evaluate_cls.py --config experiments/configs/exp-0001.yaml [--seed 42]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import platform
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from PIL import Image
from sklearn.metrics import average_precision_score, confusion_matrix, f1_score, precision_recall_curve, roc_auc_score
from torch.utils.data import DataLoader, Dataset

from config import load_config, prepared_dir
from transforms import build_transform, size_pair

ROOT = Path(__file__).resolve().parent.parent


class ImageList(Dataset):
    """index.csv의 이미지 목록을 학습과 같은 변환으로 읽는다."""

    def __init__(self, rows: list, transform):
        self.rows = rows
        self.transform = transform

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, i: int):
        with Image.open(self.rows[i]["path"]) as im:
            return self.transform(im.convert("RGB")), i


def read_index(prepared: Path, part: str) -> list:
    with open(prepared / "index.csv", encoding="utf-8", newline="") as f:
        return [row for row in csv.DictReader(f) if row["part"] == part]


def predict(model, loader, device, n_classes: int) -> np.ndarray:
    probs = np.zeros((len(loader.dataset), n_classes), dtype=np.float32)
    with torch.no_grad():
        for batch, idx in loader:
            out = model(batch.to(device))
            if isinstance(out, (list, tuple)):
                out = out[0]
            out = out.float()
            if not torch.allclose(out.sum(1), torch.ones(len(out), device=out.device), atol=1e-3):
                out = out.softmax(1)  # 버전에 따라 로짓이 나올 수 있다
            probs[idx.numpy()] = out.cpu().numpy()
    return probs


def to_multilabel(probs: np.ndarray, rows: list, names: dict, labels: list, composite: dict):
    """12클래스 확률과 정답을 결함 10종 다중 라벨로 바꾼다. 복합 클래스는 두 라벨로 나눈다."""
    col = {name: i for i, name in names.items()}
    lab_idx = {lab: j for j, lab in enumerate(labels)}
    scores = np.zeros((len(rows), len(labels)), dtype=np.float32)
    truth = np.zeros((len(rows), len(labels)), dtype=np.int8)
    for lab, j in lab_idx.items():
        if lab in col:
            scores[:, j] += probs[:, col[lab]]
    for comp, parts in composite.items():
        if comp in col:
            for lab in parts:
                scores[:, lab_idx[lab]] += probs[:, col[comp]]
    for i, row in enumerate(rows):
        cls = row["class"]
        for lab in [cls] if cls in lab_idx else composite.get(cls, []):
            truth[i, lab_idx[lab]] = 1
    return scores, truth


def label_metrics(scores: np.ndarray, truth: np.ndarray, labels: list, thresholds: list) -> dict:
    """지표 A — 라벨별 F1·recall·AP와 macro/micro 평균."""
    out = {"per_label": {}, "macro": {}, "micro": {}}
    for j, lab in enumerate(labels):
        support = int(truth[:, j].sum())
        entry = {"support": support}
        entry["ap"] = float(average_precision_score(truth[:, j], scores[:, j])) if support else None
        for th in thresholds:
            pred = (scores[:, j] >= th).astype(np.int8)
            entry["f1@%.2f" % th] = float(f1_score(truth[:, j], pred, zero_division=0))
            entry["recall@%.2f" % th] = float((pred & truth[:, j]).sum() / support) if support else None
        out["per_label"][lab] = entry
    aps = [v["ap"] for v in out["per_label"].values() if v["ap"] is not None]
    out["map"] = float(np.mean(aps)) if aps else None
    for th in thresholds:
        pred = (scores >= th).astype(np.int8)
        out["macro"]["f1@%.2f" % th] = float(f1_score(truth, pred, average="macro", zero_division=0))
        out["micro"]["f1@%.2f" % th] = float(f1_score(truth, pred, average="micro", zero_division=0))
    return out


def group_metrics(probs, rows, names, scores, truth, groups, threshold) -> dict:
    """교란 요인 확인 — 두께 3mm 3종끼리의 구분, 정상의 이음 형태별 오검출."""
    col = {name: i for i, name in names.items()}
    result = {}
    three = groups.get("thickness_3mm") or []
    idx = [i for i, row in enumerate(rows) if row["class"] in three]
    if idx and all(c in col for c in three):
        sub = probs[np.ix_(idx, [col[c] for c in three])]
        true_sub = np.array([three.index(rows[i]["class"]) for i in idx])
        pred_sub = sub.argmax(1)
        result["thickness_3mm"] = {
            "classes": three,
            "n": len(idx),
            "accuracy_within_group": float((pred_sub == true_sub).mean()),
            "recall": {
                c: float((pred_sub[true_sub == k] == k).mean()) for k, c in enumerate(three) if (true_sub == k).any()
            },
        }
    if groups.get("good_by_weld_type"):
        flagged = (scores >= threshold).any(1)
        good = {}
        for i, row in enumerate(rows):
            if truth[i].sum() == 0:  # 정상 이미지
                stat = good.setdefault(row.get("weld_type", "unknown"), {"n": 0, "false_positive": 0})
                stat["n"] += 1
                stat["false_positive"] += int(flagged[i])
        for stat in good.values():
            stat["false_positive_rate"] = round(stat["false_positive"] / stat["n"], 4)
        result["good_by_weld_type"] = good
    return result


def cost_metrics(model, device, imgsz: int | list[int], warmup: int, runs: int, weights: Path) -> dict:
    """지표 C — 추론 지연·처리량·모델 크기."""
    height, width = size_pair(imgsz)
    x = torch.zeros(1, 3, height, width, device=device)
    times = []
    with torch.no_grad():
        for _ in range(warmup):
            model(x)
        if device.type == "cuda":
            torch.cuda.synchronize()
        for _ in range(runs):
            t0 = time.perf_counter()
            model(x)
            if device.type == "cuda":
                torch.cuda.synchronize()
            times.append((time.perf_counter() - t0) * 1000)
    arr = np.array(times)
    gflops = None
    try:
        from ultralytics.utils.torch_utils import get_flops

        gflops = round(float(get_flops(model, [height, width])), 3)
    except Exception:
        pass
    return {
        "latency_ms_p50": round(float(np.percentile(arr, 50)), 2),
        "latency_ms_p95": round(float(np.percentile(arr, 95)), 2),
        "fps": round(1000.0 / float(arr.mean()), 1),
        "params_m": round(sum(p.numel() for p in model.parameters()) / 1e6, 2),
        "gflops": gflops,
        "model_size_mb": round(weights.stat().st_size / 1e6, 2),
        "batch": 1,
        "precision": "fp32",
    }


def save_plots(out_dir: Path, probs, rows, names, scores, truth, labels) -> dict:
    """지표 E — 혼동행렬과 PR 곡선. Intel 원본 이미지는 저장하지 않는다 (BR-01)."""
    order = [names[i] for i in sorted(names)]
    y_true = [order.index(row["class"]) for row in rows]
    cm = confusion_matrix(y_true, probs.argmax(1), labels=list(range(len(order))))
    np.savetxt(str(out_dir / "confusion_matrix.csv"), cm, fmt="%d", delimiter=",", header=",".join(order))

    fig, ax = plt.subplots(figsize=(9, 8))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(order)))
    ax.set_yticks(range(len(order)))
    ax.set_xticklabels(order, rotation=90, fontsize=7)
    ax.set_yticklabels(order, fontsize=7)
    ax.set_xlabel("predicted")
    ax.set_ylabel("true")
    for i in range(len(order)):
        for j in range(len(order)):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=6)
    fig.tight_layout()
    fig.savefig(str(out_dir / "confusion_matrix.png"), dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 6))
    for j, lab in enumerate(labels):
        if truth[:, j].sum():
            precision, recall, _ = precision_recall_curve(truth[:, j], scores[:, j])
            ax.plot(recall, precision, label=lab, linewidth=1)
    ax.set_xlabel("recall")
    ax.set_ylabel("precision")
    ax.legend(fontsize=6)
    fig.tight_layout()
    fig.savefig(str(out_dir / "pr_curves.png"), dpi=150)
    plt.close(fig)
    return {
        "confusion_matrix": "confusion_matrix.png",
        "confusion_matrix_csv": "confusion_matrix.csv",
        "pr_curves": "pr_curves.png",
        "misclassified": "misclassified.json",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="평가할 시드 하나. 생략하면 config의 시드를 전부 평가한다 "
        "(예전에는 첫 시드만 평가해서, 큐 스크립트가 조용히 단일 시드 결과를 냈다)",
    )
    parser.add_argument(
        "--checkpoint",
        default="best",
        choices=["best", "last"],
        help="어느 체크포인트를 평가할지. ultralytics는 정확도로 best를 고르는데 우리는 mAP로 "
        "순위를 매긴다 — 그 차이가 순위를 흔드는지 보려면 last도 같은 잣대로 재야 한다. "
        "last는 eval_last/ 아래에 따로 쓴다 (best 결과를 덮지 않는다)",
    )
    args = parser.parse_args()
    cfg = load_config(args.config)
    seeds = [args.seed] if args.seed is not None else list(cfg["seed"])
    if len(seeds) > 1:
        print("시드 %d개를 평가한다: %s" % (len(seeds), seeds))
    for seed in seeds:
        evaluate_one(cfg, seed, args.checkpoint)


def evaluate_one(cfg: dict, seed: int, checkpoint: str) -> None:
    """한 시드를 평가하고 metrics.json 을 쓴다."""
    data_cfg, eval_cfg = cfg["data"], cfg["eval"]

    prepared = prepared_dir(cfg)
    run_dir = Path(cfg["paths"]["runs_root"]) / cfg["exp"]["id"] / ("seed%d" % seed)
    weights = run_dir / "weights" / ("%s.pt" % checkpoint)
    if not weights.exists():
        raise SystemExit("가중치가 없다: %s" % weights)
    out_dir = run_dir if checkpoint == "best" else run_dir / ("eval_%s" % checkpoint)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 조기 종료가 통제되지 않아 같은 조건이 조각·시드에 따라 11~30에폭으로 벌어진다.
    # 보고서에서 그 잡음을 읽을 수 있게 실제로 돈 에폭 수를 남긴다.
    results_csv = run_dir / "results.csv"
    epochs_ran = (sum(1 for _ in results_csv.open(encoding="utf-8")) - 1) if results_csv.exists() else None

    rows = read_index(prepared, eval_cfg["part"])
    if not rows:
        raise SystemExit("평가할 이미지가 없다: %s / %s" % (prepared, eval_cfg["part"]))

    import ultralytics
    from ultralytics import YOLO

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    yolo = YOLO(str(weights))
    names = {int(k): v for k, v in yolo.names.items()}
    model = yolo.model.float().to(device).eval()

    loader = DataLoader(
        ImageList(rows, build_transform(data_cfg["resize_mode"], data_cfg["imgsz"])),
        batch_size=eval_cfg["batch"],
        num_workers=cfg["train"]["workers"],
        shuffle=False,
    )
    start = dt.datetime.now().astimezone()
    t0 = time.time()
    probs = predict(model, loader, device, len(names))

    labels = data_cfg["labels"]["classes"]
    composite = data_cfg["labels"]["composite_expand"]
    scores, truth = to_multilabel(probs, rows, names, labels, composite)
    metrics = label_metrics(scores, truth, labels, eval_cfg["report_thresholds"])

    order = [names[i] for i in sorted(names)]
    true_col = np.array([order.index(row["class"]) for row in rows])
    good_col = [i for i, n in names.items() if n == "Good"]
    metrics["roc_auc_binary"] = (
        float(roc_auc_score((truth.sum(1) > 0).astype(np.int8), 1.0 - probs[:, good_col[0]])) if good_col else None
    )
    metrics["accuracy_%dclass" % len(order)] = float((probs.argmax(1) == true_col).mean())
    metrics["groups"] = group_metrics(probs, rows, names, scores, truth, eval_cfg["separate_groups"], eval_cfg["threshold"])
    metrics["files"] = save_plots(out_dir, probs, rows, names, scores, truth, labels)

    worst = np.argsort(probs[np.arange(len(rows)), true_col])[: eval_cfg["misclassified_samples"]]
    misclassified = [
        {
            "path": rows[i]["path"],
            "true": rows[i]["class"],
            "predicted": order[int(probs[i].argmax())],
            "true_prob": round(float(probs[i][true_col[i]]), 4),
        }
        for i in worst
    ]
    (out_dir / "misclassified.json").write_text(json.dumps(misclassified, ensure_ascii=False, indent=2), encoding="utf-8")

    # 다중 라벨 점수와 정답을 그대로 남긴다.
    # k-fold 에서 희귀 클래스는 fold 당 평가 세션이 1~2개뿐이라, 그런 작은 표본의 AP 를
    # 평균하는 것과 전체를 모아 한 번 계산하는 것은 다른 추정량이다. 후자가 맞다.
    # 각 fold 는 자기를 학습하지 않은 모델이 예측하므로 그대로 이어 붙일 수 있다.
    np.savez_compressed(
        out_dir / "scores.npz",
        scores=scores.astype(np.float32),
        truth=truth.astype(np.int8),
        labels=np.array(labels),
        directories=np.array([r.get("directory", "") for r in rows]),
    )

    split = json.loads((ROOT / data_cfg["split"]["file"]).read_text(encoding="utf-8"))
    result = {
        "exp": cfg["exp"],
        "seed": seed,
        "evaluated_part": eval_cfg["part"],
        "checkpoint": checkpoint,
        "n_images": len(rows),
        "eval_start": start.isoformat(timespec="seconds"),
        "eval_seconds": round(time.time() - t0, 1),
        "metrics": metrics,
        "cost": cost_metrics(model, device, data_cfg["imgsz"], eval_cfg["latency_warmup"], eval_cfg["latency_runs"], weights),
        "conditions": {
            "split_file": data_cfg["split"]["file"],
            "split_created": split["created"],
            "manifest_sha256_head": split["manifest_sha256"][:16],
            "ratios": split["ratios"],
            "split_totals": split["totals"],
            "imgsz": data_cfg["imgsz"],
            "resize_mode": data_cfg["resize_mode"],
            "augment": data_cfg["augment"]["enabled"],
            "model": "yolo%s%s-cls" % (cfg["model"]["version"], cfg["model"]["scale"]),
            "epochs": cfg["train"]["epochs"],
            "epochs_ran": epochs_ran,
            "patience": cfg["train"]["patience"],
            "hparams": cfg["train"].get("hparams") or {},
            "batch": cfg["train"]["batch"],
            "amp": cfg["train"]["amp"],
            "threshold": eval_cfg["threshold"],
        },
        "environment": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "ultralytics": ultralytics.__version__,
            "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
            "host": platform.node(),
        },
    }
    (out_dir / "metrics.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("저장: %s" % (out_dir / "metrics.json"))
    print(
        "macro F1@0.80 %s | mAP %s | 이상탐지 AUC %s"
        % (
            round(metrics["macro"].get("f1@0.80", 0.0), 4),
            round(metrics["map"], 4) if metrics["map"] else "n/a",
            round(metrics["roc_auc_binary"], 4) if metrics["roc_auc_binary"] else "n/a",
        )
    )


if __name__ == "__main__":
    main()
