"""여러 시드로 train.py를 반복 실행하고 결과를 평균 ± 표준편차로 모은다 (B-6: 시드 3회 이상,
로컬 정책은 5회 이상 권장).

사용 — train.py에 넘길 인자는 뒤에 그대로 이어서 적는다(--seed·--out은 이 스크립트가
시드마다 자동으로 채우므로 직접 쓰지 않는다):

    uv run python run_seeds.py --seeds 42,1337,2026,7,123 --out-root runs/multilabel-seeds \
        --epochs 30 --batch-size 64 --workers 2

각 시드는 <out-root>/seed<N>/ 에 독립적으로 저장된다 — 이미 있는 폴더는 train.py 자체의
기존-폴더 보호가 그대로 적용되어 실패한다(이어서 하려면 시드별로 직접 --resume).
전부 끝나면 best_macro·map·view_macro·view_map의 평균·표준편차를
<out-root>/seed_summary.json에 남기고 화면에도 출력한다.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from train import load_ckpt_meta_or_exit

TRAIN_PY = Path(__file__).parent / "train.py"
MIN_SEEDS = 3  # B-6 최소 기준. 로컬 정책은 5개 이상이지만, 실행을 막는 건 팀 기준선만.


def parse_seed_list(raw: str) -> list[int]:
    try:
        seeds = [int(s) for s in raw.split(",")]
    except ValueError:
        raise SystemExit(f"--seeds는 정수를 쉼표로 구분해야 함: {raw!r}") from None
    if len(seeds) < MIN_SEEDS:
        raise SystemExit(
            f"--seeds는 {MIN_SEEDS}개 이상이어야 함(B-6 최소 기준): {len(seeds)}개 받음"
        )
    if len(seeds) != len(set(seeds)):
        raise SystemExit(f"--seeds에 중복된 값이 있음: {seeds}")
    return seeds


def parse_args() -> tuple[Path, list[int], list[str]]:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--seeds", required=True, help="쉼표 구분 시드 목록, 3개 이상 (예: 42,1337,2026,7,123)"
    )
    p.add_argument("--out-root", type=Path, required=True)
    args, extra = p.parse_known_args()
    seeds = parse_seed_list(args.seeds)
    forbidden = {"--seed", "--out"} & set(extra)
    if forbidden:
        raise SystemExit(
            f"train.py에 넘길 인자에 {sorted(forbidden)}는 쓸 수 없음 — "
            "run_seeds.py가 시드마다 자동으로 지정함"
        )
    return args.out_root.resolve(), seeds, extra


def run_one(seed: int, out_root: Path, extra: list[str]) -> Path:
    out = out_root / f"seed{seed}"
    cmd = [sys.executable, str(TRAIN_PY), "--seed", str(seed), "--out", str(out), *extra]
    # flush=True — 파이프로 캡처되면(Colab 로그 등) 표준출력이 완전 버퍼링돼, 안 하면
    # 이 줄이 하위 프로세스 출력 다음에 뒤섞여 나온다 (시드마다 몇 분 걸리는 실행에서
    # 지금 뭘 실행 중인지 바로 안 보이면 혼란스럽다).
    print("실행:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    return out


def aggregate(metas: list[dict]) -> dict:
    """seed별 best.pt 메타에서 macro F1·mAP·뷰결합 지표의 평균 ± 표준편차를 낸다.

    지표 공식(metric_version)이 다르면 애초에 비교가 불가하므로 즉시 중단한다.
    구버전 체크포인트라 map·view_* 키가 없으면 그 지표만 결과에서 빠진다.
    """
    versions = {m.get("metric_version") for m in metas}
    if len(versions) > 1:
        raise SystemExit(f"시드마다 metric_version이 다름({sorted(versions, key=str)}) — 비교 불가")
    result = {}
    for key in ("best_macro", "map", "view_macro", "view_map"):
        values = [m[key] for m in metas if m.get(key) is not None]
        if not values:
            continue
        mean = sum(values) / len(values)
        std = (
            (sum((v - mean) ** 2 for v in values) / (len(values) - 1)) ** 0.5
            if len(values) > 1
            else 0.0
        )
        result[key] = {"mean": mean, "std": std, "n": len(values), "values": values}
    return result


def main() -> None:
    out_root, seeds, extra = parse_args()
    out_root.mkdir(parents=True, exist_ok=True)
    metas = []
    for seed in seeds:
        out = run_one(seed, out_root, extra)
        metas.append(load_ckpt_meta_or_exit(out / "best.pt", f"시드 {seed} 결과 집계"))

    summary = aggregate(metas)
    summary_path = out_root / "seed_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n시드 {len(seeds)}개 완료 — 요약: {summary_path}")
    for key, stat in summary.items():
        print(f"  {key}: {stat['mean']:.4f} ± {stat['std']:.4f} (n={stat['n']})")


if __name__ == "__main__":
    main()
