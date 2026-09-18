"""학습된 체크포인트로 이미지 판정 — best.pt를 실제로 쓰는 방법의 기준 코드.

    uv run python predict.py runs/multilabel/best.pt 이미지1.jpg 이미지2.jpg

출력: 이미지별 판정(결함 목록 / 정상)과 그 판정에 해당하는 클래스의 확률.
정상 판정이면 상위 3개 확률을 표시한다 — 결함이 없다는 근거를 작업자가 직접 볼 수 있게
한다(차터: 심각도 수동 판단).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import torch

from dataset import build_transforms, load_image
from labels import CLASSES, NORMAL, decode_prediction
from model_io import load_checkpoint, normalize_device, unwrap_logits


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkpoint", type=Path)
    p.add_argument("images", type=Path, nargs="+")
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = p.parse_args()
    args.device = normalize_device(args.device)
    return args


@torch.no_grad()
def main() -> None:
    args = parse_args()
    model, checkpoint = load_checkpoint(args.checkpoint, device=args.device)
    model.eval()
    # 학습과 동일한 전처리 필수 — draft 축소 디코딩(load_image)까지 포함해서 같아야
    # 체크포인트에 기록된 임계값 캘리브레이션이 유지된다.
    imgsz = checkpoint["imgsz"]  # 필수 키 — load_checkpoint가 결측 시 안내로 거부한다
    transform = build_transforms(train=False, imgsz=imgsz)
    threshold = checkpoint["threshold"]
    print(f"체크포인트: epoch {checkpoint['epoch']}, 임계값 {threshold:.2f}")

    for path in args.images:
        image = load_image(path, imgsz)
        out = model(transform(image).unsqueeze(0).to(args.device))
        logits = unwrap_logits(out)
        probs = logits.sigmoid().squeeze(0).cpu()
        verdict = decode_prediction(probs, threshold=threshold)
        if verdict == [NORMAL]:
            # 전 클래스가 임계값 미만 — 빈 dict 대신 상위 3개 확률을 보여줘야
            # 작업자가 "Porosity가 0.01 차이로 미달" 같은 판단 근거를 가질 수 있다
            top = probs.topk(3)
            shown = {
                CLASSES[i]: round(v, 3) for v, i in zip(top.values.tolist(), top.indices.tolist())
            }
        else:
            # verdict가 결함 목록인 경우 — 판정에 포함된 클래스의 확률만 표시
            shown = {name: round(probs[CLASSES.index(name)].item(), 3) for name in verdict}
        print(f"{path}: {', '.join(verdict)}  {shown}")


if __name__ == "__main__":
    main()
