"""3단계 — 분류 모델의 이미지별 예측 원본을 남긴다 (축 1·2 채점과 재분석용).

두 종류를 같은 형식으로 뽑는다.
  --kind ultralytics : C(기본형)와 2단계 격자. 12클래스 softmax 를 결함 10종 점수로 환산한다
                       (환산 규칙은 ml/src/evaluate_cls.py 의 to_multilabel 과 같다)
  --kind head        : D(헤드변경형). 10헤드 sigmoid 를 그대로 쓴다

지표가 아니라 확률을 남기는 이유는, 나중에 임계값이나 지표 정의가 바뀌어도
재학습 없이 다시 채점하기 위해서다. 기존 검출 보고서가 conf 스윕을 재학습 없이
돌려 운용 임계값을 바꾼 것과 같은 방식이다.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LABELS = ["Porosity", "Spatter", "Undercut", "Overlap", "Excessive_Convexity",
          "Excessive_Penetration", "Lack_of_Fusion", "Burnthrough", "Warping", "Crater_Cracks"]
COMPOSITE = {"Porosity_w_Excessive_Penetration": ["Porosity", "Excessive_Penetration"]}


def load_images(paths: list[Path], imgsz: int) -> torch.Tensor:
    import torchvision.transforms as T
    tf = T.Compose([T.Resize((imgsz, imgsz)), T.ToTensor()])   # C·D 공통 — 정사각 눌러넣기
    return torch.stack([tf(Image.open(p).convert("RGB")) for p in paths])


def predict_ultralytics(weights: Path, paths: list[Path], imgsz: int, device: str, batch: int):
    """12클래스 softmax -> 결함 10종 점수."""
    from ultralytics import YOLO
    model = YOLO(str(weights))
    names = model.names                       # {idx: 이름}
    col = {n: i for i, n in names.items()}
    net = model.model.to(device).eval()
    out = np.zeros((len(paths), len(names)), dtype=np.float32)
    with torch.no_grad():
        for s in range(0, len(paths), batch):
            x = load_images(paths[s:s + batch], imgsz).to(device)
            y = net(x)
            if isinstance(y, (list, tuple)):
                y = y[0]
            y = y.float()
            # ultralytics 분류기는 eval 모드에서 이미 softmax 를 건 확률을 낸다.
            # 무조건 한 번 더 걸면 분포가 평평해져 이상 점수가 뭉개진다.
            # ml/src/evaluate_cls.py 와 같은 가드를 쓴다.
            if not torch.allclose(y.sum(1), torch.ones(len(y), device=y.device), atol=1e-3):
                y = y.softmax(1)
            out[s:s + batch] = y.cpu().numpy()
    scores = np.zeros((len(paths), len(LABELS)), dtype=np.float32)
    for j, lab in enumerate(LABELS):
        if lab in col:
            scores[:, j] += out[:, col[lab]]
    for comp, parts in COMPOSITE.items():
        if comp in col:
            for lab in parts:
                scores[:, LABELS.index(lab)] += out[:, col[comp]]
    return scores, out, [names[i] for i in sorted(names)]


def predict_head(weights: Path, paths: list[Path], imgsz: int, device: str, batch: int):
    """10헤드 sigmoid 를 그대로."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / "cls_head"))
    from model_io import load_checkpoint, unwrap_logits           # noqa: E402

    # 원저자의 로더를 쓴다 — 모델 크기(model_size)·상태 키 이름·전처리 버전 검증을
    # 한꺼번에 처리한다. 직접 create_model 로 만들면 크기가 어긋나도 조용히 지나간다
    # (실제로 s 로 학습한 것을 n 으로 만들어 KeyError 가 났다).
    net, ckpt = load_checkpoint(weights, device=device)
    net = net.to(device).eval()
    print(f"  체크포인트 — 크기 {ckpt.get('model_size')} · 전처리 {ckpt.get('resize')} · "
          f"증강 {ckpt.get('augment')} · draft {ckpt.get('draft')} · epoch {ckpt.get('epoch')}")
    out = np.zeros((len(paths), len(LABELS)), dtype=np.float32)
    with torch.no_grad():
        for s in range(0, len(paths), batch):
            x = load_images(paths[s:s + batch], imgsz).to(device)
            out[s:s + batch] = torch.sigmoid(unwrap_logits(net(x))).cpu().numpy()
    return out, out, LABELS


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--kind", choices=("ultralytics", "head"), required=True)
    p.add_argument("--index", type=Path, required=True, help="boxing_index.json")
    p.add_argument("--image-root", type=Path, required=True)
    p.add_argument("--part", default="val",
                   help="공식 분할에서 고를 부분 (축 1은 val). all 이면 거르지 않는다 — "
                        "조각(fold) 모델로 뽑을 때는 공식 분할이 기준이 아니므로 전체를 뽑고 "
                        "조각 소속으로 나중에 거른다")
    p.add_argument("--imgsz", type=int, default=224)
    p.add_argument("--batch", type=int, default=64)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--tag", required=True, help="결과에 붙일 이름 (예: C-seed42)")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    index = json.loads(args.index.read_text(encoding="utf-8"))
    recs = index["records"] if args.part == "all" else [r for r in index["records"] if r["official_part"] == args.part]
    paths = [args.image_root / Path(r["image"]).name for r in recs]
    missing = [p for p in paths if not p.exists()]
    if missing:
        raise SystemExit(f"이미지 {len(missing)}장을 못 찾았다: {missing[:3]}")
    print(f"[{args.tag}] {len(paths)}장 · {args.kind} · {args.device}")

    fn = predict_ultralytics if args.kind == "ultralytics" else predict_head
    scores, raw, names = fn(args.weights, paths, args.imgsz, args.device, args.batch)

    rows = []
    for i, r in enumerate(recs):
        rows.append({
            "image": r["image"], "category": r["category"], "batch": r["batch"],
            "fold": r["fold"],
            "scores": [round(float(v), 5) for v in scores[i]],
            "anomaly": round(float(scores[i].max()), 5),   # 축 1 — 10종 점수의 최댓값
            "is_defect": int(r["category"] != "Good"),
        })
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({
        "tag": args.tag, "kind": args.kind, "weights": str(args.weights),
        "labels": LABELS, "raw_class_names": names, "n": len(rows), "rows": rows,
    }, ensure_ascii=False), encoding="utf-8")
    d = [r["anomaly"] for r in rows if r["is_defect"]]
    g = [r["anomaly"] for r in rows if not r["is_defect"]]
    print(f"  결함 {len(d)}장 이상점수 중앙 {np.median(d):.4f} · 정상 {len(g)}장 중앙 {np.median(g):.4f}")
    print(f"  저장: {args.out}")


if __name__ == "__main__":
    main()
