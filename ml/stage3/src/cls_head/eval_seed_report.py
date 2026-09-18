"""시드별 체크포인트(best.pt)를 val셋으로 재평가해 보고서용 수치를 모은다.

run_seeds.py는 학습 중 best_macro·mAP·뷰결합 지표만 체크포인트에 남긴다. 이 스크립트는
같은 val셋을 저장된 가중치로 다시 돌려서, 보고서에 필요한 클래스별 AP·F1·recall과
정상 대 이상 ROC-AUC(대리 지표)까지 채운다 — 재학습은 하지 않는다.

test셋은 다루지 않는다(B-6 시험셋 봉인 — 학습이 끝날 때까지 열지 않음).

사용:
    uv run python eval_seed_report.py --seeds-root runs/multilabel-seeds-official \
        --split-file splits/v2_661717_s42.json
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import torch
from torch.utils.data import DataLoader
from ultralytics.utils.torch_utils import get_flops, get_num_params

from dataset import WeldingImageDataset, load_official_split, sample_groups
from labels import CLASSES
from metrics import combine_views, multilabel_f1, multilabel_map
from model_io import load_checkpoint, unwrap_logits

DEFAULT_DATA_ROOT = (
    Path(__file__).parent.parent
    / "data/intel_robotic_welding_dataset/intel_robotic_welding_dataset"
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seeds-root", type=Path, required=True, help="run_seeds.py의 --out-root")
    p.add_argument("--split-file", type=Path, required=True, help="팀 공식 분할 파일")
    p.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    p.add_argument("--batch-size", type=int, default=64)
    p.add_argument("--workers", type=int, default=0)
    p.add_argument("--latency-iters", type=int, default=50, help="비용 지표 지연 측정 반복 횟수")
    p.add_argument("--out", type=Path, default=None, help="기본: <seeds-root>/full_metrics.json")
    return p.parse_args()


@torch.no_grad()
def collect_probs(model, loader: DataLoader) -> tuple[torch.Tensor, torch.Tensor]:
    model.eval()
    all_probs, all_targets = [], []
    for images, labels in loader:
        logits = unwrap_logits(model(images))
        all_probs.append(logits.sigmoid())
        all_targets.append(labels)
    return torch.cat(all_probs), torch.cat(all_targets)


def recall_per_class(probs: torch.Tensor, targets: torch.Tensor, threshold: float) -> dict:
    """클래스별 recall = TP / (TP + FN). 정답이 없는 클래스는 정의되지 않아 nan."""
    preds = (probs >= threshold).float()
    tp = (preds * targets).sum(0)
    fn = ((1 - preds) * targets).sum(0)
    n_pos = tp + fn
    recall = torch.where(n_pos > 0, tp / n_pos.clamp(min=1e-12), torch.full_like(tp, float("nan")))
    return {f"recall/{name}": recall[i].item() for i, name in enumerate(CLASSES)}


def roc_auc_binary(scores: torch.Tensor, labels: torch.Tensor) -> float:
    """정상 대 이상 ROC-AUC — Mann-Whitney U 통계량으로 직접 계산(새 의존성 없음).

    라벨은 "결함이 하나라도 있는가"(1=이상), 점수는 결함 확률 최댓값이다 — 개별 결함
    분류기를 그대로 이상 탐지기로 쓸 때의 성능을 보는 대리 지표(모델을 이 목적으로
    학습하지 않았으므로 참고용).
    """
    order = torch.argsort(scores)
    ranks = torch.empty_like(order, dtype=torch.float64)
    ranks[order] = torch.arange(1, len(scores) + 1, dtype=torch.float64)
    n_pos = labels.sum().item()
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    sum_ranks_pos = ranks[labels.bool()].sum().item()
    auc = (sum_ranks_pos - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)
    return auc


def mean_std(values: list[float]) -> dict:
    values = [v for v in values if v == v]  # nan 제외
    n = len(values)
    mean = sum(values) / n if n else float("nan")
    std = (sum((v - mean) ** 2 for v in values) / (n - 1)) ** 0.5 if n > 1 else 0.0
    return {"mean": mean, "std": std, "n": n, "values": values}


def measure_cost(model: torch.nn.Module, imgsz: int, model_path: Path, iters: int) -> dict:
    """파라미터·FLOPs·모델 크기·CPU 지연(P50/P95)·FPS — 로컬 CPU 기준(배포 GPU 재측정 필요)."""
    model.eval()
    dummy = torch.zeros(1, 3, imgsz, imgsz)
    with torch.no_grad():
        for _ in range(5):  # 워밍업 — 첫 몇 회는 캐시·스레드풀 초기화로 느림
            model(dummy)
        times_ms = []
        for _ in range(iters):
            start = time.perf_counter()
            model(dummy)
            times_ms.append((time.perf_counter() - start) * 1000)
    times_ms.sort()
    p50 = times_ms[len(times_ms) // 2]
    p95 = times_ms[int(len(times_ms) * 0.95)]
    mean_ms = sum(times_ms) / len(times_ms)
    return {
        "params": get_num_params(model),
        "gflops": get_flops(model, imgsz=imgsz),
        "model_size_mb": model_path.stat().st_size / (1024 * 1024),
        "latency_p50_ms": p50,
        "latency_p95_ms": p95,
        "fps": 1000 / mean_ms,
        "condition": "배치 1 · fp32 · 로컬 CPU",
    }


def main() -> None:
    args = parse_args()
    out_path = args.out or (args.seeds_root / "full_metrics.json")

    _, val_samples, _ = load_official_split(args.data_root, args.split_file)
    print(f"val 표본(이미지 아님, 샘플 단위): {len(val_samples)} — 5시드 공통(분할 고정)")

    seed_dirs = sorted(
        (d for d in args.seeds_root.iterdir() if d.is_dir() and d.name.startswith("seed")),
        key=lambda d: d.name,
    )
    if not seed_dirs:
        raise SystemExit(f"{args.seeds_root} 밑에 seed* 폴더가 없음")

    per_seed = []
    cost = None
    for seed_dir in seed_dirs:
        ckpt_path = seed_dir / "best.pt"
        model, ckpt = load_checkpoint(ckpt_path)
        imgsz = ckpt["imgsz"]
        threshold = ckpt["threshold"]

        val_ds = WeldingImageDataset(val_samples, train=False, imgsz=imgsz)
        val_loader = DataLoader(val_ds, batch_size=args.batch_size, num_workers=args.workers)

        t0 = time.perf_counter()
        probs, targets = collect_probs(model, val_loader)
        eval_seconds = time.perf_counter() - t0

        map_scores = multilabel_map(probs, targets)
        f1_at_thr = multilabel_f1(probs, targets, threshold=threshold)
        f1_at_050 = multilabel_f1(probs, targets, threshold=0.5)
        recall_at_thr = recall_per_class(probs, targets, threshold)

        groups = sample_groups(val_loader.dataset)
        view_probs, view_targets = combine_views(probs, targets, groups)
        view_map = multilabel_map(view_probs, view_targets)
        view_f1 = multilabel_f1(view_probs, view_targets, threshold=threshold)

        abnormal_label = (targets.sum(1) > 0).float()
        roc_auc = roc_auc_binary(probs.max(1).values, abnormal_label)

        # 저장된 학습 중 val 지표와 대조 — 크게 어긋나면 재평가 파이프라인 버그로 의심
        map_delta = abs(map_scores["map"] - ckpt.get("map", map_scores["map"]))
        macro_delta = abs(f1_at_thr["f1/macro"] - ckpt.get("best_macro", f1_at_thr["f1/macro"]))
        print(
            f"{seed_dir.name}: mAP {map_scores['map']:.4f}(Δ{map_delta:.4f}) "
            f"macro {f1_at_thr['f1/macro']:.4f}(Δ{macro_delta:.4f}) "
            f"epoch best/last {ckpt['epoch']} · val 이미지 {len(val_ds)}장"
        )
        if map_delta > 0.01 or macro_delta > 0.01:
            print("  경고: 체크포인트 기록값과 재평가 값이 0.01 이상 어긋남 — 확인 필요")

        per_seed.append(
            {
                "seed": seed_dir.name,
                "epoch": ckpt["epoch"],
                "val_images": len(val_ds),
                "val_samples": len(val_samples),
                "eval_seconds": eval_seconds,
                "threshold": threshold,
                "map": map_scores,
                "f1_at_threshold": f1_at_thr,
                "f1_at_050": f1_at_050,
                "recall_at_threshold": recall_at_thr,
                "view_map": view_map,
                "view_f1": view_f1,
                "roc_auc_normal_vs_abnormal": roc_auc,
                "checkpoint_mtime": ckpt_path.stat().st_mtime,
            }
        )

        if cost is None:  # 아키텍처·입력크기는 시드 간 동일 — 한 번만 측정
            cost = measure_cost(model, imgsz, ckpt_path, args.latency_iters)

    summary = {
        "map": mean_std([s["map"]["map"] for s in per_seed]),
        "f1_macro_at_threshold": mean_std([s["f1_at_threshold"]["f1/macro"] for s in per_seed]),
        "f1_macro_at_050": mean_std([s["f1_at_050"]["f1/macro"] for s in per_seed]),
        "f1_micro_at_threshold": mean_std([s["f1_at_threshold"]["f1/micro"] for s in per_seed]),
        "view_macro": mean_std([s["view_f1"]["f1/macro"] for s in per_seed]),
        "view_map": mean_std([s["view_map"]["map"] for s in per_seed]),
        "roc_auc_normal_vs_abnormal": mean_std([s["roc_auc_normal_vs_abnormal"] for s in per_seed]),
    }
    per_class = {}
    for name in CLASSES:
        per_class[name] = {
            "ap": mean_std([s["map"][f"ap/{name}"] for s in per_seed]),
            "f1_at_threshold": mean_std([s["f1_at_threshold"][f"f1/{name}"] for s in per_seed]),
            "recall_at_threshold": mean_std(
                [s["recall_at_threshold"][f"recall/{name}"] for s in per_seed]
            ),
        }

    result = {
        "seeds_root": str(args.seeds_root),
        "split_file": str(args.split_file),
        "n_seeds": len(per_seed),
        "summary": summary,
        "per_class": per_class,
        "cost": cost,
        "per_seed": per_seed,
    }
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n완료 — {out_path}")
    print(f"mAP {summary['map']['mean']:.4f} ± {summary['map']['std']:.4f}")
    print(
        f"macro F1@thr {summary['f1_macro_at_threshold']['mean']:.4f} "
        f"± {summary['f1_macro_at_threshold']['std']:.4f}"
    )
    print(
        f"ROC-AUC(정상 대 이상) {summary['roc_auc_normal_vs_abnormal']['mean']:.4f} "
        f"± {summary['roc_auc_normal_vs_abnormal']['std']:.4f}"
    )


if __name__ == "__main__":
    main()
