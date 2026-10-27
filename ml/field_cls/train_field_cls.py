# -*- coding: utf-8 -*-
"""현장 분류 학습 래퍼 — 조건은 전부 인자로 받는다 (하드코딩 금지).

사용법 (파드):
  python3 train_field_cls.py --model yolo11n-cls.pt --data /data/field_cls/ds_v2 \
      --imgsz 224 --epochs 30 --seed 42 --device 0 --out runs_cls/v2_11n_224_s42

체크포인트는 last.pt 만 쓴다 — best.pt 선택 지표(fitness)에 top5 가 섞이는 결함이
Intel 라인에서 실측돼 있다. 재현: 같은 인자 + 같은 시드 = 같은 결과 (deterministic).
"""
from __future__ import annotations

import argparse
import json
import os


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="yolo11n-cls.pt 같은 사전학습 가중치")
    ap.add_argument("--data", required=True, help="build_cls_dataset.py 출력 폴더")
    ap.add_argument("--imgsz", type=int, default=224)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--device", default="0")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", required=True, help="결과 폴더 (project/name 으로 분해)")
    args = ap.parse_args()

    from ultralytics import YOLO  # 느린 import 를 인자 검증 뒤로

    out = os.path.abspath(args.out)
    model = YOLO(args.model)
    model.train(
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
