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

--nocrop (선택, --rect 와 함께): 학습 중 무작위 자르기(RandomResizedCrop 면적 50~100%)를 끄고 사진 전체를
  그대로 (H,W) 로 줄인다 — 11/13 팀장 지시. 기본 자르기는 화면 가장자리 3~8% 지점의 결함(비드 끝의 크레이터
  크랙)을 학습 화면의 42~71% 에서 잘라낸다(시뮬레이션). 나머지 증강(HFlip·RandAugment·RandomErasing)은 그대로다.

--nomove (선택, --rect 와 함께): RandAugment 14종 가운데 사진의 자리를 옮기는 5종(좌우·상하 이동 · 회전 · 기울이기 2)을
  끈다 — 11/18 팀장 결정("비드가 잘리면 끈다"). 좌우 이동은 폭의 13.6% 를 화면 밖으로 밀어내고 빈자리를 검정으로
  채운다(압축이 아니다). 끄는 방법 = 그 5종의 크기를 0 으로 둔다(크기 0 은 원본과 화소가 같음을 확인) — 변환이 뽑히는
  빈도와 난수 순서는 그대로라 밝기·색 변환 9종은 전과 똑같이 걸린다. 이름을 붙이면 그 변환만 끈다 —
  예: --nomove TranslateX (좌우 이동만 끔 · 11/19). 11/19 실측: 5종을 다 끄면 미검이 는다(57.0 → 70.3장).
--noerase (선택, --rect 와 함께): 무작위 지우기(RandomErasing p 0.4 · 면적 2~33%)를 뺀다 — 11/18 켬/끔 비교용.
"""
from __future__ import annotations

import argparse
import json
import os

RECT = None       # (H, W) — --rect 지정 시 트레이너 서브클래스가 읽는다
NOCROP = False    # --nocrop 지정 시: 학습 중 무작위 자르기를 Resize 로 바꾼다 (11/13)
MULTILABEL = False  # --multilabel 지정 시: 학습 타깃 멀티-핫 + BCE (11/5 two-track B)
POS_WEIGHT = None   # --pos-weight 지정 시: {클래스명: 배수} — 그 클래스 BCE 의 양성 항에 곱한다 (11/18 클래스 가중치 실험)
NOMOVE = ()       # --nomove 지정 시: 크기를 0 으로 둘 RandAugment 변환 이름들 — 값 없이 주면 자리 옮기는 5종 전부 (11/18)
NOERASE = False   # --noerase 지정 시: 무작위 지우기를 뺀다 (11/18)
BRIGHT = None     # --bright LO HI 지정 시: 학습 중 무작위 밝기 — HLS 의 L 배율을 LO~HI 균등 난수로(사진마다 새로) (11/20 밝기 곡선 B 결과로 추가)
SCALE = None      # --scale LO HI 지정 시: 학습 중 무작위 크기 — 학습 화면을 LO~HI 배율로 줄여 회색으로 채우거나(1 미만 · 비드 전체 유지) 키워 가운데를 자른다(1 초과) (11/23 팀장 지시 "크기 흔들기")
MOVE_OPS = ("ShearX", "ShearY", "TranslateX", "TranslateY", "Rotate")


class _BCECriterion:
    """v8ClassificationLoss(F.cross_entropy) 대체 — 클래스별 시그모이드 + BCE.

    학습 배치의 cls 는 (B, C) float 멀티-핫(커스텀 데이터셋), 내부 val 로더의 cls 는
    (B,) 정수 — 후자는 원-핫으로 변환해 진단 손실만 낸다(지표는 자체 하네스가 정본).
    reduction='mean' 그대로(스케일 조작 없음 — 하이퍼파라미터 기본값 원칙).
    pos_weight(클래스 인덱스 순 배수 목록)를 주면 그 클래스가 "있는" 사진의 손실에만 곱한다 —
    주지 않으면 가중치 인자 없이 부르므로 이전 런과 완전히 같다.
    """

    def __init__(self, pos_weight=None):
        self.pos_weight = pos_weight

    def __call__(self, preds, batch):
        import torch
        import torch.nn.functional as F
        preds = preds[1] if isinstance(preds, (list, tuple)) else preds  # v8 손실과 동일 언래핑
        y = batch["cls"]
        if y.dim() == 1:
            y = F.one_hot(y.long(), preds.shape[1])
        y = y.float().to(preds.device)
        if self.pos_weight is None:
            loss = F.binary_cross_entropy_with_logits(preds, y, reduction="mean")
        else:
            w = torch.tensor(self.pos_weight, dtype=preds.dtype, device=preds.device)
            loss = F.binary_cross_entropy_with_logits(preds, y, pos_weight=w, reduction="mean")
        return loss, {"loss": loss.detach()}  # v8ClassificationLoss(8.4.x)와 동일 반환 형식


def make_trainer(data_root):
    import csv
    import os

    import numpy as np
    import torchvision.transforms as T
    from ultralytics.models.yolo.classify.train import ClassificationTrainer

    multihot = None
    if MULTILABEL:
        path = os.path.join(data_root, "multihot.csv")
        with open(path, encoding="utf-8-sig", newline="") as f:
            rdr = csv.DictReader(f)
            cls_cols = [c for c in rdr.fieldnames if c not in ("file", "split")]
            multihot = {r["file"]: np.array([float(r[c]) for c in sorted(cls_cols)], dtype=np.float32)
                        for r in rdr}
        # 주의: 벡터 열 순서는 sorted(클래스명) = ultralytics 폴더 알파벳 순(클래스 인덱스)과 일치

    class _RandAugmentNoMove(T.RandAugment):
        """고른 자리 옮기는 변환(NOMOVE)의 크기만 0 으로 둔 RandAugment — 어느 변환이 뽑히는지와 난수 소비는 원본과 같다."""

        def _augmentation_space(self, num_bins, image_size):
            space = super()._augmentation_space(num_bins, image_size)
            for k in NOMOVE:
                mags, signed = space[k]
                space[k] = (mags * 0, signed)
            return space

    class _RandomBrightnessL:
        """학습 중 무작위 밝기 — HLS 의 L 채널에 LO~HI 사이 균등 난수 배율을 곱한다(사진마다 새로). 11/20 밝기 곡선(B)의 변환과 같다.
        크기 변환 바로 뒤(학습 화면 크기)에 건다 — 장수 · 학습 시간은 그대로다."""

        def __init__(self, lo, hi):
            self.lo, self.hi = float(lo), float(hi)

        def __call__(self, img):
            import cv2
            import torch
            from PIL import Image
            k = float(torch.empty(1).uniform_(self.lo, self.hi))
            hls = cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2HLS).astype(np.float32)
            hls[..., 1] = np.clip(hls[..., 1] * k, 0, 255)
            return Image.fromarray(cv2.cvtColor(hls.astype(np.uint8), cv2.COLOR_HLS2RGB))

        def __repr__(self):
            return "RandomBrightnessL(lo=%.2f, hi=%.2f)" % (self.lo, self.hi)

    class _RandomScalePad:
        """학습 중 무작위 크기 — 학습 화면(h×w)을 LO~HI 사이 균등 난수 배율로 바꾼다(사진마다 새로). 1 미만이면 전체를 줄여 회색(114)
        바탕 가운데에 놓고(자르지 않음 · 결함이 작아진다 = 검증의 큰 크롭처럼), 1 초과면 키운 뒤 가운데 h×w 를 잘라 낸다.
        크기 변환(Resize) 바로 뒤에 건다 — 장수 · 학습 시간은 그대로다. 난수는 torch 를 써서 시드에 묶인다."""

        def __init__(self, lo, hi, size):
            self.lo, self.hi = float(lo), float(hi)
            self.h, self.w = int(size[0]), int(size[1])

        def __call__(self, img):
            import torch
            from PIL import Image
            s = float(torch.empty(1).uniform_(self.lo, self.hi))
            nh, nw = max(1, int(round(self.h * s))), max(1, int(round(self.w * s)))
            if nh == self.h and nw == self.w:
                return img
            im = img.resize((nw, nh), Image.BILINEAR)
            if s < 1.0:
                canvas = Image.new(im.mode, (self.w, self.h), (114, 114, 114) if im.mode == "RGB" else 114)
                canvas.paste(im, ((self.w - nw) // 2, (self.h - nh) // 2))
                return canvas
            left, top = (nw - self.w) // 2, (nh - self.h) // 2
            return im.crop((left, top, left + self.w, top + self.h))

        def __repr__(self):
            return "RandomScalePad(lo=%.2f, hi=%.2f, size=(%d, %d))" % (self.lo, self.hi, self.h, self.w)

    class FieldClassificationTrainer(ClassificationTrainer):
        def build_dataset(self, img_path, mode="train", batch=None):
            ds = super().build_dataset(img_path, mode, batch)
            if RECT is not None:
                h, w = RECT
                tfs = []
                for t in ds.torch_transforms.transforms:
                    if isinstance(t, T.RandomResizedCrop) and NOCROP:
                        tfs.append(T.Resize((h, w), interpolation=t.interpolation))  # 자르지 않고 전체를 줄인다
                    elif isinstance(t, T.RandomResizedCrop):
                        k = w / float(h)
                        tfs.append(T.RandomResizedCrop(
                            (h, w), scale=t.scale, ratio=(t.ratio[0] * k, t.ratio[1] * k),
                            interpolation=t.interpolation))
                    elif isinstance(t, T.Resize):
                        tfs.append(T.Resize((h, w), interpolation=t.interpolation))
                    elif isinstance(t, T.CenterCrop):
                        continue  # Resize 가 정확 크기를 만들므로 절단 제거
                    elif isinstance(t, T.RandAugment) and NOMOVE:
                        tfs.append(_RandAugmentNoMove(num_ops=t.num_ops, magnitude=t.magnitude,
                                                      num_magnitude_bins=t.num_magnitude_bins,
                                                      interpolation=t.interpolation, fill=t.fill))
                    elif isinstance(t, T.RandomErasing) and NOERASE:
                        continue
                    else:
                        tfs.append(t)
                if BRIGHT and mode == "train":  # 크기 변환(첫 번째 Resize/RandomResizedCrop) 바로 뒤에 밝기 변환을 끼운다
                    i = next(j for j, t in enumerate(tfs) if isinstance(t, (T.Resize, T.RandomResizedCrop)))
                    tfs.insert(i + 1, _RandomBrightnessL(*BRIGHT))
                if SCALE and mode == "train":  # 크기 변환 바로 뒤(밝기보다 앞)에 무작위 크기를 끼운다 — 학습 화면 크기(h, w)를 그대로 유지한다
                    i = next(j for j, t in enumerate(tfs) if isinstance(t, (T.Resize, T.RandomResizedCrop)))
                    tfs.insert(i + 1, _RandomScalePad(SCALE[0], SCALE[1], (h, w)))
                ds.torch_transforms = T.Compose(tfs)
                if mode == "train":
                    print("train transforms:", ds.torch_transforms)  # 증강이 실제로 걸렸는지 로그에 남긴다
                    if NOMOVE:
                        print("nomove ops:", list(NOMOVE))  # 크기를 0 으로 둔 변환
                    if BRIGHT:
                        print("bright:", BRIGHT)  # 실제로 걸린 밝기 범위를 로그에 남긴다
                    if SCALE:
                        print("scale:", SCALE)  # 실제로 걸린 크기 배율 범위를 로그에 남긴다
            return ds

        def get_dataloader(self, *a, **k):
            # 멀티-핫 치환은 로더 생성 "뒤"에 한다 — 8.4.138 get_dataloader 가
            # max(x[1] for x in samples) 로 nc 를 추정해서, 배열이면 비교가 깨진다(게이트 실측)
            mode = k.get("mode", a[3] if len(a) > 3 else "train")
            loader = super().get_dataloader(*a, **k)
            if multihot is not None and mode == "train":
                ds = loader.dataset
                ds.samples = [list(s) for s in ds.samples]  # tuple 방어
                for s in ds.samples:
                    vec = multihot.get(os.path.basename(str(s[0])))
                    if vec is None:
                        raise KeyError("multihot.csv 에 없는 학습 파일: %s" % s[0])
                    s[1] = vec
            return loader

        def get_model(self, cfg=None, weights=None, verbose=True):
            model = super().get_model(cfg, weights, verbose)
            if MULTILABEL:
                pw = None
                if POS_WEIGHT:
                    names = self.data["names"]  # {클래스 인덱스: 클래스명} — 폴더 알파벳 순
                    unknown = sorted(set(POS_WEIGHT) - set(names.values()))
                    assert not unknown, "--pos-weight 에 없는 클래스: %s (있는 것 %s)" % (unknown, list(names.values()))
                    pw = [float(POS_WEIGHT.get(names[i], 1.0)) for i in range(len(names))]
                    print("pos_weight:", {names[i]: pw[i] for i in range(len(names))})  # 실제로 걸린 값을 로그에 남긴다
                model.criterion = _BCECriterion(pw)  # BaseModel.loss 는 기존 criterion 을 존중한다
            return model

    return FieldClassificationTrainer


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
    ap.add_argument("--multilabel", action="store_true",
                    help="트랙 B(11/5): 멀티-핫 + 클래스별 시그모이드 BCE 학습. --data 에 multihot.csv 필요")
    ap.add_argument("--nocrop", action="store_true",
                    help="학습 중 무작위 자르기를 끄고 사진 전체를 쓴다 (11/13). --rect 필수")
    ap.add_argument("--nomove", nargs="*", default=None, choices=MOVE_OPS, metavar="OP",
                    help="RandAugment 의 자리 옮기는 변환을 끈다 (11/18). 값 없이 주면 5종 전부, 이름을 주면 그것만 "
                         "(%s). --rect 필수" % " · ".join(MOVE_OPS))
    ap.add_argument("--noerase", action="store_true", help="무작위 지우기를 뺀다 (11/18). --rect 필수")
    ap.add_argument("--bright", type=float, nargs=2, default=None, metavar=("LO", "HI"),
                    help="학습 중 무작위 밝기 (11/20): 사진마다 HLS 의 L 배율을 LO~HI 사이 균등 난수로 곱한다 — "
                         "밝기 곡선(B)의 변환과 같다. 예: --bright 0.6 1.4. --rect 필수")
    ap.add_argument("--scale", type=float, nargs=2, default=None, metavar=("LO", "HI"),
                    help="학습 중 무작위 크기 배율 LO~HI (11/23). 1 미만은 줄여서 회색으로 채움(자르지 않음) · 1 초과는 키워 가운데 절단. "
                         "예: --scale 0.75 1.0. --rect 필수")
    ap.add_argument("--batch", type=int, default=16, help="배치 크기 (기본 16 = 지금까지 전 런과 같음 · 11/23 해상도 2240 용 추가)")
    ap.add_argument("--pos-weight", nargs="*", default=None, metavar="CLASS=W",
                    help="트랙 B 클래스 가중치 (11/18): 그 클래스가 있는 사진의 BCE 손실에 W 를 곱한다. "
                         "예: --pos-weight overconvex=10 (적지 않은 클래스는 1). --multilabel 필수")
    ap.add_argument("--out", required=True, help="결과 폴더 (project/name 으로 분해)")
    # 에폭×학습률 실험용(10/29). 미지정이면 ultralytics 기본(optimizer=auto)과 완전히 같다.
    # 주의: auto 는 iterations = ceil(학습 장수 / max(batch, nbs=64)) × epochs 가 10,000 을 넘으면
    #       AdamW→MuSGD(lr 0.01) 로 바뀐다(trainer.py 304행). v2345 3,464장·batch 16 은 에폭당 55회라
    #       182에폭부터다 — 60에폭은 AdamW 그대로. (10/29 13:40 정정: "217회·47에폭부터"는 nbs 를 빼먹은 오산)
    #       팀장 지시(10/29): 하이퍼파라미터는 기본값 그대로, 아래 인자는 쓰지 않고 필요 시 제안만 한다.
    ap.add_argument("--optimizer", default=None, help="예: AdamW · SGD (미지정=auto)")
    ap.add_argument("--lr0", type=float, default=None, help="초기 학습률 (auto 일 때는 무시됨)")
    # auto 의 AdamW 는 betas=(0.9, 0.999)·warmup_bias_lr=0 인데 명시 AdamW 기본은 momentum 0.937·warmup_bias_lr 0.1 이다.
    # auto 와 같은 조건을 재현하려면 --momentum 0.9 --warmup_bias_lr 0 을 같이 준다.
    ap.add_argument("--momentum", type=float, default=None, help="SGD momentum / Adam beta1")
    ap.add_argument("--warmup_bias_lr", type=float, default=None)
    ap.add_argument("--save_period", type=int, default=None, help="N 에폭마다 가중치 저장 (에폭 곡선용)")
    args = ap.parse_args()

    from ultralytics import YOLO  # 느린 import 를 인자 검증 뒤로

    global MULTILABEL, NOCROP, POS_WEIGHT, NOMOVE, NOERASE, BRIGHT, SCALE
    trainer = None
    assert args.rect or not args.nocrop, "--nocrop 은 --rect 와 함께 쓴다"
    assert args.rect or (args.nomove is None and not args.noerase), "--nomove · --noerase 는 --rect 와 함께 쓴다"
    assert args.rect or args.bright is None, "--bright 는 --rect 와 함께 쓴다"
    assert args.rect or args.scale is None, "--scale 은 --rect 와 함께 쓴다"
    assert args.batch >= 1, "--batch 는 1 이상"
    NOCROP = args.nocrop
    NOMOVE = () if args.nomove is None else tuple(args.nomove or MOVE_OPS)
    NOERASE = args.noerase
    if args.bright:
        BRIGHT = (float(args.bright[0]), float(args.bright[1]))
        assert 0 < BRIGHT[0] <= BRIGHT[1], "--bright 는 0 < LO <= HI"
    if args.scale:
        SCALE = (float(args.scale[0]), float(args.scale[1]))
        assert 0 < SCALE[0] <= SCALE[1], "--scale 은 0 < LO <= HI"
    if args.pos_weight:
        assert args.multilabel, "--pos-weight 는 --multilabel 과 함께 쓴다"
        POS_WEIGHT = {kv.split("=", 1)[0]: float(kv.split("=", 1)[1]) for kv in args.pos_weight}
        assert all(w > 0 for w in POS_WEIGHT.values()), "--pos-weight 값은 0 보다 커야 한다"
    if args.rect:
        RECT = (args.rect[1], args.rect[0])  # torchvision 순서 (H, W)
    if args.multilabel:
        MULTILABEL = True
        extra_ml = {"plots": False}  # 배치 플롯이 멀티-핫 cls 를 못 그려 스레드 예외(비치명) — 끔
    else:
        extra_ml = {}
    if args.rect or args.multilabel:
        trainer = make_trainer(os.path.abspath(args.data))

    out = os.path.abspath(args.out)
    extra = {}
    if args.optimizer is not None:
        extra["optimizer"] = args.optimizer
    if args.lr0 is not None:
        extra["lr0"] = args.lr0
    if args.momentum is not None:
        extra["momentum"] = args.momentum
    if args.warmup_bias_lr is not None:
        extra["warmup_bias_lr"] = args.warmup_bias_lr
    if args.save_period is not None:
        extra["save_period"] = args.save_period
    model = YOLO(args.model)
    model.train(
        trainer=trainer,
        **extra_ml,
        **extra,
        data=os.path.abspath(args.data),
        epochs=args.epochs,
        batch=args.batch,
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
