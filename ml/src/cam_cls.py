"""분류 모델에서 CAM(Class Activation Map)을 뽑아 "어디를 보고 판단했나"를 잰다.

왜 하는가
  요구사항이 "어디에 어떤 결함이 있는지"인데, 검출 채널의 박스는 위치를 말하지 못한다 —
  박싱 기준이 "비드 전체에 박스 하나"라서 1,031장 전부 이미지당 박스 1개이고
  정답 박스 중심이 x 0.488 ± 0.062 · y 0.366 ± 0.070 한 곳에 몰려 있다(6차).

  CAM 은 라벨이 전혀 필요 없다. 이미 학습된 분류 모델에서 바로 나오고,
  검출이 1,031장에 묶여 있는 것과 달리 20,185장 전부를 쓴다.

  ultralytics Classify 헤드는 conv -> GAP -> linear 구조라 고전 CAM 이 그대로 성립한다.
    CAM_c(h,w) = Σ_k linear.weight[c,k] · conv_out[k,h,w]

무엇을 재나
  클래스마다 CAM 의 최대점·무게중심·퍼짐·집중도를 낸다. **클래스마다 다른 곳을 보면**
  박스가 못 하던 위치 구분을 CAM 이 할 수 있다는 뜻이다.

Intel 원본을 가공한 이미지는 저장하지 않는다(BR-01). 집계 수치만 남긴다.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import load_config  # noqa: E402
from transforms import build_transform  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class Images(Dataset):
    def __init__(self, rows, transform):
        self.rows, self.t = rows, transform

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        with Image.open(self.rows[i]["path"]) as im:
            return self.t(im.convert("RGB")), i


def cam_stats(cam: np.ndarray) -> dict:
    """CAM 한 장에서 위치 통계를 뽑는다. 좌표는 0~1 정규화."""
    h, w = cam.shape
    c = cam - cam.min()
    s = c.sum()
    if s <= 0:
        return None
    p = c / s
    ys, xs = np.mgrid[0:h, 0:w]
    xn, yn = (xs + 0.5) / w, (ys + 0.5) / h
    cx, cy = float((p * xn).sum()), float((p * yn).sum())
    sx = float(np.sqrt((p * (xn - cx) ** 2).sum()))
    sy = float(np.sqrt((p * (yn - cy) ** 2).sum()))
    pi, pj = np.unravel_index(int(c.argmax()), c.shape)
    # 집중도 — 상위 10% 셀이 전체 에너지의 몇 %를 갖나. 1에 가까울수록 국소적
    k = max(1, int(round(0.1 * h * w)))
    conc = float(np.sort(p.ravel())[::-1][:k].sum())
    return {
        "peak_x": float((pj + 0.5) / w), "peak_y": float((pi + 0.5) / h),
        "cx": cx, "cy": cy, "spread_x": sx, "spread_y": sy, "conc10": conc,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--limit", type=int, default=0, help="클래스당 최대 장수 (0=전부)")
    args = parser.parse_args()

    cfg = load_config(args.config)
    data_cfg, eval_cfg = cfg["data"], cfg["eval"]
    seed = args.seed if args.seed is not None else cfg["seed"][0]
    prepared = Path(cfg["paths"]["prepared_root"]) / Path(data_cfg["split"]["file"]).stem
    weights = Path(cfg["paths"]["runs_root"]) / cfg["exp"]["id"] / ("seed%d" % seed) / "weights" / "best.pt"
    if not weights.exists():
        raise SystemExit("가중치가 없다: %s" % weights)

    with open(prepared / "index.csv", encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["part"] == eval_cfg["part"]]
    if args.limit:
        seen = defaultdict(int)
        keep = []
        for r in rows:
            if seen[r["class"]] < args.limit:
                keep.append(r)
                seen[r["class"]] += 1
        rows = keep

    from ultralytics import YOLO

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    yolo = YOLO(str(weights))
    names = {int(k): v for k, v in yolo.names.items()}
    model = yolo.model.float().to(device).eval()
    head = model.model[-1]
    W = head.linear.weight.detach()  # (n_class, 1280)

    feat = {}
    head.conv.register_forward_hook(lambda m, i, o: feat.__setitem__("x", o))

    loader = DataLoader(
        Images(rows, build_transform(data_cfg["resize_mode"], data_cfg["imgsz"])),
        batch_size=eval_cfg["batch"], num_workers=cfg["train"]["workers"], shuffle=False,
    )
    per = defaultdict(list)
    fmap_shape = None
    with torch.no_grad():
        for batch, idx in loader:
            model(batch.to(device))
            fm = feat["x"]                      # (B, 1280, h, w)
            fmap_shape = tuple(fm.shape[-2:])
            for b, i in enumerate(idx.tolist()):
                cls = rows[i]["class"]
                ci = next((k for k, v in names.items() if v == cls), None)
                if ci is None:
                    continue                    # 복합 라벨 등 헤드에 없는 것은 건너뛴다
                cam = torch.einsum("k,khw->hw", W[ci], fm[b]).cpu().numpy()
                st = cam_stats(cam)
                if st:
                    per[cls].append(st)

    out = {
        "exp": cfg["exp"]["id"], "seed": seed, "n_images": len(rows),
        "feature_map": fmap_shape, "imgsz": data_cfg["imgsz"], "resize_mode": data_cfg["resize_mode"],
        "note": "CAM 은 정답 클래스 기준. Intel 원본 가공 이미지는 저장하지 않는다(BR-01)",
        "per_class": {
            c: {
                "n": len(v),
                **{k: [round(float(np.mean([x[k] for x in v])), 4), round(float(np.std([x[k] for x in v])), 4)]
                   for k in ("peak_x", "peak_y", "cx", "cy", "spread_x", "spread_y", "conc10")},
            }
            for c, v in sorted(per.items())
        },
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("저장: %s  (이미지 %d장 · 특징맵 %s)" % (args.out, len(rows), fmap_shape))


if __name__ == "__main__":
    main()
