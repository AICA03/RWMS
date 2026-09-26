"""config대로 ultralytics 분류 모델을 학습한다. 실험 조건 숫자는 모두 config에서 온다."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import time
from pathlib import Path

from config import load_config, prepared_dir
from transforms import build_transform, size_pair

WEIGHTS = {"8": "yolov8{scale}-cls.pt", "11": "yolo11{scale}-cls.pt", "26": "yolo26{scale}-cls.pt"}


def make_trainer(cfg: dict):
    """학습·검증 데이터 모두에 config의 크기 조정만 적용하는 trainer를 만든다.

    기본 trainer는 학습 데이터에 무작위 크롭·뒤집기·색 변화·RandAugment를 켜고, 검증은 중앙 크롭한다.
    증강은 5단계의 비교 축이고 크롭은 결함을 잘라내므로, 그 전까지는 둘 다 쓰지 않는다.
    """
    from ultralytics.data import ClassificationDataset
    from ultralytics.models.yolo.classify import ClassificationTrainer

    transform = build_transform(cfg["data"]["resize_mode"], cfg["data"]["imgsz"])

    class ConfigTrainer(ClassificationTrainer):
        def build_dataset(self, img_path, mode="train", batch=None):
            dataset = ClassificationDataset(root=img_path, args=self.args, augment=False, prefix=mode)
            dataset.torch_transforms = transform
            return dataset

    return ConfigTrainer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    cfg = load_config(parser.parse_args().config)
    model_cfg, train_cfg, data_cfg = cfg["model"], cfg["train"], cfg["data"]
    if model_cfg["task"] != "cls":
        raise SystemExit("train_cls.py는 task: cls 전용이다")
    if data_cfg["augment"]["enabled"]:
        raise SystemExit("증강은 5단계에서 구현한다 — 지금은 augment.enabled: false만 지원한다")

    from ultralytics import YOLO

    dataset = prepared_dir(cfg)
    run_dir = Path(cfg["paths"]["runs_root"]) / cfg["exp"]["id"]
    weights_dir = Path(cfg["paths"]["weights_dir"])
    weights_dir.mkdir(parents=True, exist_ok=True)
    os.chdir(weights_dir)  # 사전학습 가중치가 없으면 ultralytics가 현재 폴더에 받는다 — /data 아래에 남기려고
    weights = WEIGHTS[str(model_cfg["version"])].format(scale=model_cfg["scale"])

    # ultralytics는 imgsz를 정수 하나로만 받는다. 실제 입력 모양은 make_trainer가 끼워 넣는
    # 우리 transform이 정하므로(dataset.torch_transforms를 통째로 교체한다), 여기에는 긴 변을 넘긴다.
    ul_imgsz = max(size_pair(data_cfg["imgsz"]))

    # 6단계 비교 축. ultralytics .train() 에 그대로 넘긴다.
    # 아래에서 이름으로 넘기는 인자와 겹치면 어느 값이 이겼는지 알 수 없으므로 막는다.
    hparams = dict(train_cfg.get("hparams") or {})
    named = {
        "trainer", "data", "epochs", "imgsz", "batch", "workers", "patience", "amp",
        "seed", "deterministic", "pretrained", "project", "name", "exist_ok", "plots",
    }
    clash = sorted(named & set(hparams))
    if clash:
        raise SystemExit("train.hparams 가 이미 넘기는 인자와 겹친다: %s" % clash)

    runs = []
    for seed in cfg["seed"]:
        start, t0 = dt.datetime.now().astimezone(), time.time()
        YOLO(weights).train(
            trainer=make_trainer(cfg),
            data=str(dataset),
            epochs=train_cfg["epochs"],
            imgsz=ul_imgsz,
            batch=train_cfg["batch"],
            workers=train_cfg["workers"],
            patience=train_cfg["patience"],
            amp=train_cfg["amp"],
            seed=seed,
            deterministic=True,
            pretrained=model_cfg["pretrained"],
            project=str(run_dir),
            name=f"seed{seed}",
            exist_ok=True,
            plots=True,
            **hparams,
        )
        end = dt.datetime.now().astimezone()
        runs.append(
            {
                "seed": seed,
                "start": start.isoformat(timespec="seconds"),
                "end": end.isoformat(timespec="seconds"),
                "train_seconds": round(time.time() - t0, 1),
                "pretrained_weights": weights,
                "hparams": hparams,
                "weights": str(run_dir / f"seed{seed}" / "weights" / "best.pt"),
            }
        )
        (run_dir / "train_runs.json").write_text(json.dumps(runs, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
