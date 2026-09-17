"""학습된 모델의 CPU 추론 지연을 잰다. 서버 GPU 측정(evaluate_cls.cost_metrics)과 같은 방식이다.

같은 방식이어야 GPU 수치와 나란히 놓을 수 있다 — 배치 1, fp32, 이미 만들어진 텐서로
모델 forward 만 재고, 워밍업 뒤 여러 번 돌려 P50·P95를 낸다.

실제 서비스 지연은 이 값보다 크다. 이미지 읽기·JPEG 디코드·크기 조정·후처리가 빠져 있다.
그 부분은 --with-preprocess 로 따로 잰다 (Intel 원본이 아니라 합성 이미지를 쓴다).

사용: python scripts/bench_cpu.py
     python scripts/bench_cpu.py --threads 4        # 컨테이너 4코어 흉내
     python scripts/bench_cpu.py --with-preprocess  # 전처리 포함 단건 지연도 함께
"""

from __future__ import annotations

import argparse
import platform
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (표시 이름, 가중치 경로) — 서버에서 회수한 seed42 가중치
MODELS = [
    ("v8-n", "outputs/exp-0018/seed42/weights/best.pt"),
    ("v11-m", "outputs/exp-0014/seed42/weights/best.pt"),
    ("v8-x", "outputs/exp-0022/seed42/weights/best.pt"),
]
IMGSZ = 224
WARMUP = 20
RUNS = 200


def bench_forward(model, x, warmup: int, runs: int) -> list:
    import torch

    times = []
    with torch.no_grad():
        for _ in range(warmup):
            model(x)
        for _ in range(runs):
            t0 = time.perf_counter()
            model(x)
            times.append((time.perf_counter() - t0) * 1000)
    return times


def bench_preprocess(imgsz: int, runs: int) -> list:
    """이미지 한 장을 읽어 모델 입력 텐서로 만들기까지. Intel 원본 대신 합성 JPEG 을 쓴다."""
    import io as _io

    import numpy as np
    import torch
    from PIL import Image

    rng = np.random.default_rng(0)
    raw = rng.integers(0, 255, (720, 1600, 3), dtype=np.uint8)  # 원본 종횡비에 가깝게
    buf = _io.BytesIO()
    Image.fromarray(raw).save(buf, format="JPEG", quality=90)
    blob = buf.getvalue()

    times = []
    for _ in range(runs):
        t0 = time.perf_counter()
        img = Image.open(_io.BytesIO(blob)).convert("RGB")
        img = img.resize((imgsz, imgsz), Image.BILINEAR)   # 늘리기(stretch) — 학습과 같은 방식
        arr = np.asarray(img, dtype=np.float32) / 255.0
        t = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0)
        times.append((time.perf_counter() - t0) * 1000)
    return times


def summarize(times: list) -> dict:
    import numpy as np

    a = np.array(times)
    return {"p50": float(np.percentile(a, 50)), "p95": float(np.percentile(a, 95)), "mean": float(a.mean())}


def main() -> None:
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--threads", type=int, default=None, help="torch 스레드 수. 컨테이너 코어 제한을 흉내낼 때 쓴다")
    ap.add_argument("--runs", type=int, default=RUNS)
    ap.add_argument("--with-preprocess", action="store_true")
    args = ap.parse_args()

    import torch
    from ultralytics import YOLO

    if args.threads:
        torch.set_num_threads(args.threads)
    print("환경: %s · torch %s · 스레드 %d" % (platform.processor() or platform.machine(),
                                             torch.__version__, torch.get_num_threads()))
    print("측정: 배치 1 · fp32 · CPU · 워밍업 %d · 반복 %d회 (서버 GPU 측정과 같은 방식)" % (WARMUP, args.runs))
    print()

    x = torch.zeros(1, 3, IMGSZ, IMGSZ)
    print("%-8s %10s %10s %9s %12s" % ("모델", "P50(ms)", "P95(ms)", "FPS", "파라미터"))
    for name, rel in MODELS:
        path = ROOT / rel
        if not path.exists():
            print("%-8s 가중치 없음: %s" % (name, rel))
            continue
        model = YOLO(str(path)).model.float().eval()
        for p in model.parameters():          # 학습 불가 상태로 로드되므로 추론에는 무관하지만 명시해 둔다
            p.requires_grad_(False)
        s = summarize(bench_forward(model, x, WARMUP, args.runs))
        n = sum(p.numel() for p in model.parameters()) / 1e6
        print("%-8s %10.2f %10.2f %9.1f %10.2fM" % (name, s["p50"], s["p95"], 1000.0 / s["mean"], n))

    if args.with_preprocess:
        print()
        s = summarize(bench_preprocess(IMGSZ, min(args.runs, 100)))
        print("전처리(읽기+디코드+크기조정+텐서화) 단건: P50 %.2f ms · P95 %.2f ms" % (s["p50"], s["p95"]))
        print("  ※ 합성 JPEG 1600x720 기준. Intel 원본을 쓰지 않는다 (BR-01)")


if __name__ == "__main__":
    main()
