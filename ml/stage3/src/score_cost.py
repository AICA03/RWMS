"""3단계 축 4 — 비용. 네 태스크를 같은 환경에서 잰다.

현장 판정 빈도가 30초~2분에 1건이라 지연은 모델 선택의 제약이 아니다.
그래도 재는 이유는 (1) 보고서 완결성 (2) 이후 단계에서 조건이 바뀌었을 때의 기준선
때문이다. 판정 1·2차 기준에는 쓰지 않는다.

주의 두 가지 — 둘 다 이 프로젝트가 실제로 당한 것이다
  GPU 지연은 배치 1에서 모델 크기를 거의 반영하지 못한다. CPU 값을 함께 본다 (4-6)
  입력 단위는 이미지 1장이다. 샘플당 5장 촬영은 촬영 구조일 뿐이다 (4-7)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def latency(fn, n: int, warm: int, cuda: bool) -> np.ndarray:
    for _ in range(warm):
        fn()
    if cuda:
        torch.cuda.synchronize()
    out = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        if cuda:
            torch.cuda.synchronize()
        out.append((time.perf_counter() - t0) * 1000)
    return np.array(out)


def measure_yolo(weights: Path, imgsz: int, sample: Path, gpu_runs: int, cpu_runs: int) -> dict:
    from ultralytics import YOLO
    m = YOLO(str(weights))
    info = m.model.info(detailed=False, verbose=False)
    if info and len(info) == 4:
        _, params, _, flops = info
    else:
        params = sum(x.numel() for x in m.model.parameters())
        from ultralytics.utils.torch_utils import get_flops
        flops = get_flops(m.model, imgsz)
    g = latency(lambda: m.predict(str(sample), imgsz=imgsz, device=0, verbose=False),
                gpu_runs, 10, cuda=True)
    m.to("cpu")
    c = latency(lambda: m.predict(str(sample), imgsz=imgsz, device="cpu", verbose=False),
                cpu_runs, 4, cuda=False)
    torch.cuda.empty_cache()
    return {"params_M": round(params / 1e6, 3), "GFLOPs": round(float(flops), 2),
            "file_MB": round(weights.stat().st_size / 1024 ** 2, 2), "imgsz": imgsz,
            "gpu_p50_ms": round(float(np.percentile(g, 50)), 2),
            "gpu_p95_ms": round(float(np.percentile(g, 95)), 2),
            "cpu_p50_ms": round(float(np.percentile(c, 50)), 2),
            "cpu_p95_ms": round(float(np.percentile(c, 95)), 2),
            "cpu_fps": round(1000 / float(np.percentile(c, 50)), 2)}


def measure_head(weights: Path, imgsz: int, sample: Path, gpu_runs: int, cpu_runs: int) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parent / "cls_head"))
    from model_io import load_checkpoint, unwrap_logits       # noqa: E402
    import torchvision.transforms as T                        # noqa: E402
    from PIL import Image                                     # noqa: E402

    # 원저자의 로더를 쓴다 — 모델 크기와 상태 키 이름을 체크포인트에서 읽는다.
    # create_model 기본값(n)으로 만들면 s 로 학습한 가중치와 어긋난다.
    net, _ = load_checkpoint(weights, device="cpu")
    net.eval()
    params = sum(x.numel() for x in net.parameters())
    try:
        from ultralytics.utils.torch_utils import get_flops
        flops = float(get_flops(net, imgsz))
    except Exception:
        flops = float("nan")
    tf = T.Compose([T.Resize((imgsz, imgsz)), T.ToTensor()])
    x = tf(Image.open(sample).convert("RGB")).unsqueeze(0)

    net_g, x_g = net.cuda(), x.cuda()
    with torch.no_grad():
        g = latency(lambda: unwrap_logits(net_g(x_g)), gpu_runs, 10, cuda=True)
        net_c, x_c = net.cpu(), x.cpu()
        c = latency(lambda: unwrap_logits(net_c(x_c)), cpu_runs, 4, cuda=False)
    torch.cuda.empty_cache()
    return {"params_M": round(params / 1e6, 3), "GFLOPs": round(flops, 2),
            "file_MB": round(weights.stat().st_size / 1024 ** 2, 2), "imgsz": imgsz,
            "gpu_p50_ms": round(float(np.percentile(g, 50)), 2),
            "gpu_p95_ms": round(float(np.percentile(g, 95)), 2),
            "cpu_p50_ms": round(float(np.percentile(c, 50)), 2),
            "cpu_p95_ms": round(float(np.percentile(c, 95)), 2),
            "cpu_fps": round(1000 / float(np.percentile(c, 50)), 2)}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--entry", action="append", required=True,
                   metavar="이름:종류:가중치:입력크기", help="종류 = yolo | head")
    p.add_argument("--sample", type=Path, required=True)
    p.add_argument("--gpu-runs", type=int, default=100)
    p.add_argument("--cpu-runs", type=int, default=20)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    result = {}
    for spec in args.entry:
        name, kind, wpath, imgsz = spec.split(":")
        w = Path(wpath)
        if not w.exists():
            print(f"[{name}] 가중치 없음 — 건너뛴다 ({w})"); continue
        fn = measure_yolo if kind == "yolo" else measure_head
        result[name] = fn(w, int(imgsz), args.sample, args.gpu_runs, args.cpu_runs)
        r = result[name]
        print(f"[{name:<10}] {r['params_M']:>7.3f}M · {r['GFLOPs']:>7.2f} GFLOPs · "
              f"GPU {r['gpu_p50_ms']:>6.2f}ms · CPU {r['cpu_p50_ms']:>7.2f}ms")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({
        "note": "GPU 지연은 배치 1에서 크기를 거의 반영하지 못한다. CPU 값을 함께 본다.",
        "input_unit": "이미지 1장 (v2.3 B-6)",
        "entries": result,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {args.out}")


if __name__ == "__main__":
    main()
