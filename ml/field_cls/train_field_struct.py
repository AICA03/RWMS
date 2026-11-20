# -*- coding: utf-8 -*-
"""구조 비교 2단계 학습 래퍼 (11/18 팀장 지시 · 「신규구조」 세션) — train_field_cls.py 를 그대로 부르고 세 가지만 얹는다.

  --box-mode mask|tight  비드 박스 기준 입력(bead_view.py — A 검정 블록 / B 가변 입력). 학습 사진에만 건다 —
                         학습 중 내부 검증은 원래 입력 그대로다(지표는 last.pt + eval_field_cls.py 가 정본).
  --group-batches        크기가 비슷한 사진끼리 묶는다. 배치 크기는 그대로다(기본 16 — 지금까지의 모든 런과 같다).
                         비교하는 조건들이 "같은 사진 16장 · 같은 순서"로 학습하도록, 박스 입력을 쓰지 않는 기준 조건도
                         이 옵션으로 돌린다. 묶는 기준 = 가변 입력이 실제로 넣는 크기(박스 표의 tw · th 에 --max-pixels 적용)라,
                         **비교할 조건들에는 같은 --max-pixels 를 준다**(tight 가 아니면 사진은 안 줄이고 묶는 데만 쓴다).
  --max-pixels N         tight 에서 화소 수가 N 을 넘는 사진만 비율을 지켜 줄인다 — 배치 16 이 GPU 메모리에 들어가게 하는 상한.
  --fit-box W H          tight 에서 가로·세로가 W×H 안에 들어가게만 비율을 지켜 줄인다(11/20 — 3단계). --group-batches 없이
                         보통(무작위) 묶음으로 돌릴 때 쓴다: 묶음은 안에서 가장 큰 가로 × 가장 큰 세로로 검정을 채우므로
                         한 묶음의 화소는 W×H×배치를 넘지 않는다.
  --tv-norm              torchvision 백본(ResNet · EfficientNet)용 — ImageNet 평균·표준편차 정규화를 백본 첫 층으로 넣는다
                         (사전학습 가중치가 그 입력으로 학습됐다. 모델 안에 들어가므로 평가 코드는 그대로다).
나머지 인자는 전부 train_field_cls.py 로 넘어간다(--rect · --nocrop · --nomove · --noerase · --multilabel …).

  python3 train_field_struct.py --bead-boxes bead_boxes_811c.csv --box-mode tight --max-pixels 2500000 --group-batches \
      --model yolo26s-cls.pt --data ds_v11_811oc6 --imgsz 1120 --rect 1493 1120 --multilabel --nocrop --nomove \
      --epochs 30 --seed 42 --device 0 --workers 4 --out runs_cls/<런 이름>
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import train_field_cls as tf  # noqa: E402
from bead_view import base_name, bead_view, load_boxes, tight_size  # noqa: E402

# 버킷: 가로 순으로 W_CHUNK 장씩 → 그 안에서 세로 순으로 H_CHUNK 장씩. 둘 다 16 의 배수라 자투리 묶음은 에폭에 하나뿐이다.
W_CHUNK, H_CHUNK = 800, 160
IMAGENET_MEAN, IMAGENET_STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def extend(base_cls, s):
    import cv2
    import numpy as np
    import torch
    import torchvision.transforms as T
    from PIL import Image
    from torch.utils.data.dataloader import default_collate
    from ultralytics.data.build import InfiniteDataLoader, seed_worker
    from ultralytics.data.dataset import ClassificationDataset
    from ultralytics.utils import RANK

    boxes = load_boxes(s.bead_boxes) if s.bead_boxes else None

    class BeadDataset(ClassificationDataset):
        """ClassificationDataset 과 같되 사진을 읽은 직후 비드 박스 기준 입력으로 바꾼다."""

        def __getitem__(self, i):
            f, j, fn, im = self.samples[i]
            im = Image.fromarray(cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2RGB))
            im = bead_view(im, boxes[base_name(f)], s.box_mode, s.max_pixels, s.fit_box)
            return {"img": self.torch_transforms(im), "cls": j}

    class BucketBatchSampler:
        """크기가 비슷한 사진끼리 묶는다. 버킷은 고정이고, 버킷 안에서 누구와 묶이는지와 묶음 순서는 에폭마다
        씨앗으로 다시 섞는다 — 사진 목록과 씨앗이 같으면 조건이 달라도 묶음이 같다."""

        def __init__(self, sizes, batch_size, seed):
            self.bs = batch_size
            order = sorted(range(len(sizes)), key=lambda i: (sizes[i][0], sizes[i][1], i))
            self.buckets = []
            for a in range(0, len(order), W_CHUNK):
                chunk = sorted(order[a:a + W_CHUNK], key=lambda i: (sizes[i][1], sizes[i][0], i))
                self.buckets += [chunk[b:b + H_CHUNK] for b in range(0, len(chunk), H_CHUNK)]
            self.rng = np.random.RandomState(seed)
            self.n = sum(int(math.ceil(len(b) / float(batch_size))) for b in self.buckets)

        def __iter__(self):
            batches = []
            for b in self.buckets:
                p = [b[k] for k in self.rng.permutation(len(b))]
                batches += [p[k:k + self.bs] for k in range(0, len(p), self.bs)]
            for k in self.rng.permutation(len(batches)):
                yield batches[k]

        def __len__(self):
            return self.n

    def pad_collate(batch):
        """크기가 다른 사진을 묶음 안에서 가장 큰 가로·세로에 맞춰 오른쪽·아래를 검정으로 채운다."""
        hh = max(b["img"].shape[1] for b in batch)
        ww = max(b["img"].shape[2] for b in batch)
        imgs = torch.zeros(len(batch), batch[0]["img"].shape[0], hh, ww)
        for k, b in enumerate(batch):
            t = b["img"]
            imgs[k, :, :t.shape[1], :t.shape[2]] = t
        return {"img": imgs, "cls": default_collate([b["cls"] for b in batch])}

    class StructTrainer(base_cls):
        def build_dataset(self, img_path, mode="train", batch=None):
            ds = super().build_dataset(img_path, mode, batch)
            if mode == "train" and s.box_mode:
                assert not ds.cache_ram and not ds.cache_disk, "캐시 경로는 비드 박스 입력을 거치지 않는다"
                if s.box_mode == "tight":  # 크기를 하나로 맞추는 Resize 를 뺀다 — 사진마다 원본 크기 그대로
                    ds.torch_transforms = T.Compose(
                        [t for t in ds.torch_transforms.transforms if not isinstance(t, T.Resize)])
                    print("train transforms(tight):", ds.torch_transforms)
                    ds.collate_fn = pad_collate  # 보통(무작위) 묶음도 크기가 다른 사진을 검정으로 채워 쌓는다(build_dataloader 가 읽는다)
                ds.__class__ = BeadDataset
                print("bead view: mode=%s max_pixels=%d fit_box=%s boxes=%d" % (s.box_mode, s.max_pixels, s.fit_box, len(boxes)))
            return ds

        def get_dataloader(self, dataset_path, batch_size=16, rank=0, mode="train"):
            loader = super().get_dataloader(dataset_path, batch_size=batch_size, rank=rank, mode=mode)
            if mode == "train" and s.box_mode == "tight" and not s.group_batches:  # 보통 묶음 — 한계만 적어 둔다
                sz = [tight_size(*boxes[base_name(x[0])][4:6], s.max_pixels, s.fit_box) for x in loader.dataset.samples]
                raw = [boxes[base_name(x[0])][4:6] for x in loader.dataset.samples]
                n_small = sum(1 for a, b in zip(sz, raw) if a != tuple(b))
                print("random batches: 사진 %d · 묶음 %d(크기 %d) · 가장 큰 묶음 한계 %.1f백만 화소 · 줄어드는 사진 %d(%.1f%%)" % (
                    len(sz), len(loader), batch_size, max(w for w, h in sz) * max(h for w, h in sz) * batch_size / 1e6,
                    n_small, 100.0 * n_small / len(sz)))
            if mode != "train" or not s.group_batches:
                return loader
            ds = loader.dataset
            # 묶는 기준 = 가변 입력(B)이 실제로 넣는 크기(박스 표의 tw · th 에 --max-pixels 상한을 적용) — 박스 입력을 쓰지 않는
            # 조건도 같은 --max-pixels 를 주면 같은 버킷 · 같은 묶음이 된다.
            sizes = [tight_size(*boxes[base_name(x[0])][4:6], s.max_pixels, s.fit_box) for x in ds.samples]
            sampler = BucketBatchSampler(sizes, batch_size, self.args.seed)
            first = [i for b in copy.deepcopy(sampler) for i in b]  # 첫 에폭 묶음 계획(사본으로 — 난수 상태를 안 건드린다)
            bound = max(max(sizes[i][0] for i in b) * max(sizes[i][1] for i in b) for b in sampler.buckets) * batch_size
            print("group batches: 사진 %d · 버킷 %d · 묶음 %d(크기 %d) · 가장 큰 묶음 한계 %.1f백만 화소 · 첫 에폭 계획 crc %08x" % (
                len(sizes), len(sampler.buckets), len(sampler), batch_size, bound / 1e6,
                zlib.crc32(",".join(map(str, first)).encode()) & 0xFFFFFFFF))
            g = torch.Generator()
            g.manual_seed((6148914691236517205 + RANK + torch.initial_seed() - RANK - 1) % (1 << 64))  # build_dataloader 와 같다
            nw = loader.num_workers
            new = InfiniteDataLoader(
                dataset=ds, batch_sampler=sampler, num_workers=nw, prefetch_factor=4 if nw > 0 else None,
                pin_memory=loader.pin_memory, collate_fn=pad_collate if s.box_mode == "tight" else None,
                worker_init_fn=seed_worker, generator=g)
            object.__setattr__(new, "batch_size", batch_size)  # 트레이너가 마지막 묶음 크기를 셀 때 읽는다(batch_sampler 면 None)
            loader.close()  # 표준 로더의 워커를 정리한다
            return new

        def get_model(self, cfg=None, weights=None, verbose=True):
            model = super().get_model(cfg, weights, verbose)
            if s.tv_norm:
                m0 = model.model[0]
                assert type(m0).__name__ == "TorchVision", "--tv-norm 은 torchvision 백본 설정에만 쓴다"
                m0.m = torch.nn.Sequential(T.Normalize(IMAGENET_MEAN, IMAGENET_STD), *m0.m)
                print("tv-norm: ImageNet 정규화를 백본 첫 층으로 넣었다")
            return model

    return StructTrainer


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--bead-boxes", default="", help="make_bead_boxes.py 가 만든 박스 표")
    ap.add_argument("--box-mode", choices=["mask", "tight"], default="")
    ap.add_argument("--max-pixels", type=int, default=0, help="tight 에서 이보다 큰 사진만 비율을 지켜 줄인다")
    ap.add_argument("--fit-box", type=int, nargs=2, metavar=("W", "H"), default=None,
                    help="tight 에서 가로·세로가 W×H 안에 들어가게만 줄인다 — 보통(무작위) 묶음의 메모리 상한")
    ap.add_argument("--group-batches", action="store_true")
    ap.add_argument("--tv-norm", action="store_true")
    s, rest = ap.parse_known_args()
    assert s.bead_boxes or not (s.box_mode or s.group_batches), "--box-mode · --group-batches 는 --bead-boxes 가 필요하다"
    assert s.box_mode != "tight" or s.group_batches or s.fit_box, \
        "tight 를 보통 묶음으로 돌리려면 --fit-box 로 가로·세로 상한을 둔다(묶음을 가장 큰 가로 × 세로로 채운다) — 아니면 --group-batches"
    assert not s.max_pixels or s.group_batches or s.box_mode == "tight", "--max-pixels 는 tight 거나 --group-batches 와 함께 쓴다"
    assert not s.fit_box or s.box_mode == "tight", "--fit-box 는 tight 에서만 쓴다"

    base_make = tf.make_trainer
    tf.make_trainer = lambda data_root: extend(base_make(data_root), s)
    sys.argv = [sys.argv[0]] + rest
    tf.main()
    out = os.path.abspath(rest[rest.index("--out") + 1])
    with open(os.path.join(out, "train_config_struct.json"), "w", encoding="utf-8") as f:
        json.dump(vars(s), f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
