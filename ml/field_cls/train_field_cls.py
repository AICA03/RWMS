# -*- coding: utf-8 -*-
"""현장 분류 학습 래퍼 — 조건은 전부 인자로 받는다 (하드코딩 금지).

사용법 (파드):
  python3 train_field_cls.py --model yolo11n-cls.pt --data /data/field_cls/ds_v2 \
      --imgsz 224 --epochs 30 --seed 42 --device 0 --out runs_cls/v2_11n_224_s42

체크포인트는 last.pt 만 쓴다 — best.pt 선택 지표(fitness)에 top5 가 섞이는 결함이
Intel 라인에서 실측돼 있다. 재현: 같은 인자 + 같은 시드 = 같은 결과 (deterministic).

--rect W H (선택): 직사각(native) 입력 학습 — 10/28 가로세로비 4-arm 용.
  학습·검증 데이터로더의 크기 변환만 (H,W) 로 교체하고 나머지 증강(HFlip·RandAugment·
  RandomErasing)·스케줄은 표준과 동일하게 유지한다. RandomResizedCrop 의 ratio 는
  출력 비율만큼 평행이동(×W/H)해 왜곡 분포를 정사각 학습과 맞춘다.
  한계: 학습 중 내부 val(fitness·곡선)은 validator 가 자체 로더를 쓰므로 정사각 그대로다
  — last.pt 고정 + 자체 하네스(eval --rect) 평가라 결과 지표에는 영향 없다 (8.4.138 실측).
"""
from __future__ import annotations

import argparse
import json
import os

RECT = None  # (H, W) — --rect 지정 시 트레이너 서브클래스가 읽는다


def make_rect_trainer():
    import torchvision.transforms as T
    from ultralytics.models.yolo.classify.train import ClassificationTrainer

    class RectClassificationTrainer(ClassificationTrainer):
        def build_dataset(self, img_path, mode="train", batch=None):
            ds = super().build_dataset(img_path, mode, batch)
            h, w = RECT
            tfs = []
            for t in ds.torch_transforms.transforms:
                if isinstance(t, T.RandomResizedCrop):
                    k = w / float(h)
                    tfs.append(T.RandomResizedCrop(
                        (h, w), scale=t.scale, ratio=(t.ratio[0] * k, t.ratio[1] * k),
                        interpolation=t.interpolation))
                elif isinstance(t, T.Resize):
                    tfs.append(T.Resize((h, w), interpolation=t.interpolation))
                elif isinstance(t, T.CenterCrop):
                    continue  # Resize 가 정확 크기를 만들므로 절단 제거
                else:
                    tfs.append(t)
            ds.torch_transforms = T.Compose(tfs)
            return ds

    return RectClassificationTrainer


def main():
    global RECT
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="yolo11n-cls.pt 같은 사전학습 가중치")
    ap.add_argument("--data", required=True, help="build_cls_dataset.py 출력 폴더")
    ap.add_argument("--imgsz", type=int, default=224)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--device", default="0")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--rect", type=int, nargs=2, metavar=("W", "H"),
                    help="직사각 입력 (예: --rect 1067 800). imgsz 는 명목값으로만 기록된다")
    ap.add_argument("--out", required=True, help="결과 폴더 (project/name 으로 분해)")
    args = ap.parse_args()

    from ultralytics import YOLO  # 느린 import 를 인자 검증 뒤로

    trainer = None
    if args.rect:
        RECT = (args.rect[1], args.rect[0])  # torchvision 순서 (H, W)
        trainer = make_rect_trainer()

    out = os.path.abspath(args.out)
    model = YOLO(args.model)
    model.train(
        trainer=trainer,
        data=os.path.abspath(args.data),
        epochs=args.epochs,
        imgsz=args.imgsz,
        seed=args.seed,
        deterministic=True,
        device=args.device,
        workers=args.workers,
        project=os.path.dirname(out),
        name=os.path.basename(out),
        exist_ok=True,
        verbose=False,
    )
    with open(os.path.join(out, "train_config.json"), "w", encoding="utf-8") as f:
        json.dump(vars(args), f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
