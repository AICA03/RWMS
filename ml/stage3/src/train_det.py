"""3단계 — 검출(A)·세그멘테이션(B) 5조각 학습과 예측 원본 저장.

원본은 `detect_seg/code/colab_box_v9.ipynb` 다. Colab 전용 부분(드라이브 마운트,
MyDrive·/content 경로, 셸 매직)을 걷어내고 우리 파드에서 돌도록 옮겼다.
학습 설정(250에폭·imgsz 640·batch 8·patience 40·시드 42+k)은 원본 그대로 둔다.

우리 환경에 맞춰 바꾼 것
  - 경로를 전부 인자로 받는다 (WELD_ROOT 기본값 없음)
  - workers 8 -> 4 (컨테이너 CPU 한도가 4코어)
  - 예측을 conf 0.01 로 저장한다. 원본은 0.10 이었다.
    임계값을 낮춰 두면 재학습 없이 어떤 임계값으로도 다시 채점할 수 있다.
  - 예측 원본을 JSON 으로 남긴다 (축 1·3 채점과 시각화가 이것만 읽는다)
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path

import yaml

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WEIGHTS = {"box": "yolo11s.pt", "seg": "yolo11s-seg.pt"}


def build_cv(boxing: Path, cv_root: Path, folds: list[list[str]], mode: str,
             label_dir: str | None = None) -> None:
    """조각별 train/val 폴더를 심볼릭 링크로 만든다. 원본은 복사하지 않는다."""
    label_dir = label_dir or ("labels" if mode == "box" else "labels_seg")
    shutil.rmtree(cv_root / mode, ignore_errors=True)
    for k in range(len(folds)):
        base = cv_root / mode / f"fold{k}"
        for split in ("train", "val"):
            (base / "images" / split).mkdir(parents=True, exist_ok=True)
            (base / "labels" / split).mkdir(parents=True, exist_ok=True)
        for j, fold in enumerate(folds):
            split = "val" if j == k else "train"
            for rel in fold:
                name = rel.split("/")[-1]
                stem = Path(name).stem
                src_img = boxing / "images" / "train" / name
                dst_img = base / "images" / split / name
                if not dst_img.exists():
                    os.symlink(src_img, dst_img)
                src_lab = boxing / label_dir / "train" / f"{stem}.txt"
                dst_lab = base / "labels" / split / f"{stem}.txt"
                if src_lab.exists() and not dst_lab.exists():
                    os.symlink(src_lab, dst_lab)
        (base / "data.yaml").write_text(yaml.safe_dump({
            "path": str(base), "train": "images/train", "val": "images/val",
            "names": {0: "defect"},
        }), encoding="utf-8")
        n_tr = len(list((base / "images" / "train").iterdir()))
        n_va = len(list((base / "images" / "val").iterdir()))
        print(f"  조각{k}  train {n_tr:>4} · val {n_va:>4}")


def dump_predictions(model_path: Path, images: list[Path], mode: str, conf: float,
                     dest: Path, fold: int) -> None:
    """예측을 전부 JSON 으로 남긴다. 낮은 conf 로 뽑아 두면 나중에 임계값을 바꿔도 재추론이 없다."""
    from ultralytics import YOLO

    model = YOLO(str(model_path))
    rows = []
    for res in model.predict([str(p) for p in images], imgsz=640, conf=conf,
                             device=0, verbose=False, stream=True):
        h, w = res.orig_shape
        boxes = res.boxes
        item = {
            "image": Path(res.path).name,
            "fold": fold,
            "width": int(w), "height": int(h),
            "boxes": [[round(float(v), 2) for v in b] for b in boxes.xyxy.cpu().numpy()],
            "conf": [round(float(c), 4) for c in boxes.conf.cpu().numpy()],
        }
        if mode == "seg" and res.masks is not None:
            item["polygons"] = [[[round(float(x), 1), round(float(y), 1)] for x, y in poly]
                                for poly in res.masks.xy]
        rows.append(item)
    dest.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(f"  예측 저장 {dest.name} — {len(rows)}장")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=("box", "seg"), required=True)
    p.add_argument("--boxing-root", type=Path, required=True, help="zip 을 푼 폴더 (images/ labels/ folds.json)")
    p.add_argument("--work", type=Path, required=True, help="조각 폴더와 학습 결과를 둘 곳")
    p.add_argument("--weights-dir", type=Path, required=True, help="사전학습 가중치를 받을 곳")
    p.add_argument("--epochs", type=int, default=250)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--patience", type=int, default=40)
    p.add_argument("--workers", type=int, default=4, help="컨테이너 CPU 한도가 4코어다")
    p.add_argument("--dump-conf", type=float, default=0.01)
    p.add_argument("--folds", default="", help="쉼표로 지정하면 그 조각만 (예: 0 — 사전 점검용)")
    p.add_argument("--label-dir", help="라벨 폴더 이름. 같은 이미지에 라벨이 여러 벌일 때 쓴다")
    p.add_argument("--name", help="결과 폴더·예측 파일 이름 (기본: --mode 값)")
    args = p.parse_args()

    folds_def = json.loads((args.boxing_root / "folds.json").read_text(encoding="utf-8"))
    folds = folds_def["folds"]
    targets = [int(x) for x in args.folds.split(",")] if args.folds else list(range(len(folds)))

    cv_root = args.work / "cv"
    runs = args.work / "runs"
    dumps = args.work / "predictions"
    dumps.mkdir(parents=True, exist_ok=True)
    args.weights_dir.mkdir(parents=True, exist_ok=True)

    name = args.name or args.mode
    print(f"[{name}] 조각 폴더 생성")
    build_cv(args.boxing_root, cv_root, folds, args.mode, args.label_dir)

    os.chdir(args.weights_dir)  # 사전학습 가중치가 현재 폴더에 받아진다
    from ultralytics import YOLO

    log = []
    for k in targets:
        base = cv_root / args.mode / f"fold{k}"
        print(f"\n[{name}] 조각 {k} 학습 시작")
        t0 = time.time()
        YOLO(WEIGHTS[args.mode]).train(
            data=str(base / "data.yaml"),
            epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
            patience=args.patience, seed=42 + k, device=0, workers=args.workers,
            project=str(runs), name=f"{name}_cv{k}", exist_ok=True, verbose=False,
        )
        secs = round(time.time() - t0, 1)
        best = runs / f"{name}_cv{k}" / "weights" / "best.pt"
        print(f"[{name}] 조각 {k} 학습 끝 — {secs}초")

        images = sorted((base / "images" / "val").glob("*.jpg"))
        dump_predictions(best, images, args.mode, args.dump_conf,
                         dumps / f"{name}_fold{k}.json", k)
        log.append({"mode": args.mode, "name": name, "label_dir": args.label_dir, "fold": k, "seconds": secs,
                    "weights": str(best), "n_val": len(images),
                    "epochs": args.epochs, "imgsz": args.imgsz, "batch": args.batch,
                    "patience": args.patience, "seed": 42 + k})
        (args.work / f"train_log_{name}.json").write_text(
            json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
