# -*- coding: utf-8 -*-
"""과볼록 저장형 증강본 생성 — (나)안: 조명 세기·음영·화질 (11/12 팀장 지시).

train 주 라벨 과볼록(manifests_v8c) 추출본에 조명 세기·음영·화질 변형을 무작위로 얹어 장당 K개의 변형본을 저장한다.
(가)안(make_ocrep_v8c.py)의 반복 링크 자리에 넣어 같은 장수로 비교하려는 것이다.
구도(자르기 흔들기·원근)·회전·상하 반전은 넣지 않는다(팀장 결정) — 그래서 원본 사진은 필요 없다.

- 조명 세기·음영·화질: 각각 확률 0.6(하나도 안 뽑히면 하나를 강제). 값 범위는 아래 상수.
- 변형은 (추출본 파일명, k) 로 시드를 고정해 재현된다. 출력 크기 = 추출본과 같은 픽셀 크기, JPEG q95.

  python ml/field_cls/make_ocaug_v8c.py --out C:/data/증강_20261112_과볼록 [--k 7] [--preview-only 6]

데이터셋 811(11/13 — 과볼록 101장 × 7 = 707장):
  python ml/field_cls/make_ocaug_v8c.py --out C:/data/증강_20261113_과볼록_811 --roots C:/data/dataset_v8c_roots/dataset_v7c \
      C:/data/dataset_v8c_roots/dataset_v8addc C:/data/dataset_v11add/811=C:/data/dataset_v11add/images
"""
from __future__ import annotations

import argparse
import base64
import csv
import math
import os
import sys
import zlib

import cv2
import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
TARGET = "과볼록"      # --target 으로 바꾼다 (11/20 크랙 격자: "크레이터 크랙")
NO_QUALITY = False   # --no-quality: 화질 변형(흐림·손떨림·노이즈·JPEG·해상도)을 빼고 조명·음영만 — 작은 크랙이 흐림·축소에 지워지지 않게 (11/20)
REF_W = 1493.0  # 모델 입력 가로 — 흐림·노이즈 크기를 이 해상도 기준 px 로 정한다

GAMMA, TEMP = (0.70, 1.40), 0.08                         # 조명 세기: 감마 · 색온도(R/B 이득 ±)
GRAD_AMP, SHADOW_DARK, SHADOW_AXIS = (0.15, 0.35), (0.20, 0.45), (0.20, 0.45)  # 음영: 기울기 진폭 · 그림자 농도·반지름
BLUR_SIGMA, MOTION_LEN, NOISE_SIGMA = (0.8, 2.0), (5, 11), (4.0, 10.0)       # 화질(기준 해상도 px · 0~255)
JPEG_Q, DOWN = (35, 70), (0.50, 0.75)
P_EACH = 0.6


def load_rows(data_root, roots):
    """(추출본 경로, 추출본 파일명) — train 주 라벨 과볼록만."""
    rows = []
    for root in roots:
        # <루트>c 에는 매니페스트만 있고 이미지는 원래 추출 루트(dataset_v7·dataset_v8add)에 있다.
        # 이미지 폴더가 그 규칙과 다르면 "<루트>=<이미지 폴더>" 로 준다(dataset_v11add 는 images/ 한 벌).
        root, _, img_dir = root.partition("=")
        img_dir = img_dir or os.path.join(data_root, os.path.basename(os.path.normpath(root))[:-1], "train", "images")
        with open(os.path.join(root, "train_manifest.csv"), encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["label"].strip() == TARGET:
                    rows.append((os.path.join(img_dir, r["file"]), r["file"]))
    return rows


def lighting(rng, a):
    g = math.exp(rng.uniform(math.log(GAMMA[0]), math.log(GAMMA[1])))
    t = rng.uniform(-TEMP, TEMP)
    base = (np.arange(256) / 255.0) ** g * 255.0
    for ch, gain in ((0, 1 + t), (1, 1.0), (2, 1 - t)):  # RGB 순서: R·B 이득을 반대로
        a[..., ch] = cv2.LUT(a[..., ch], np.clip(base * gain, 0, 255).astype(np.uint8))
    return a, "조명(감마 %.2f·색온도 %+.2f)" % (g, t)


def shading(rng, a):
    h, w = a.shape[:2]
    sw, sh = 256, max(1, round(256 * h / w))  # 저해상도에서 만들고 늘린다(부드러운 장이라 손실 없음)
    field = np.ones((sh, sw), np.float32)
    kind = rng.choice(["기울기", "그림자", "기울기+그림자"])
    note = []
    if "기울기" in kind:
        th, amp = rng.uniform(0, 2 * math.pi), rng.uniform(*GRAD_AMP)
        yy, xx = np.mgrid[-1:1:sh * 1j, -1:1:sw * 1j].astype(np.float32)
        ramp = (xx * math.cos(th) + yy * math.sin(th)) / (abs(math.cos(th)) + abs(math.sin(th)))
        field *= 1 + amp * ramp
        note.append("기울기 ±%.0f%%" % (amp * 100))
    if "그림자" in kind:
        mask = np.zeros((sh, sw), np.float32)
        center = (int(rng.uniform(0.15, 0.85) * sw), int(rng.uniform(0.15, 0.85) * sh))
        axes = (int(rng.uniform(*SHADOW_AXIS) * sw), int(rng.uniform(*SHADOW_AXIS) * sh))
        cv2.ellipse(mask, center, axes, rng.uniform(0, 180), 0, 360, 1.0, -1)
        mask = cv2.GaussianBlur(mask, (0, 0), rng.uniform(0.04, 0.08) * sw)
        dark = rng.uniform(*SHADOW_DARK)
        field *= 1 - dark * mask
        note.append("그림자 -%.0f%%" % (dark * 100))
    field = cv2.resize(field, (w, h), interpolation=cv2.INTER_LINEAR)
    a = np.clip(a.astype(np.float32) * field[..., None], 0, 255).astype(np.uint8)
    return a, "음영(%s)" % "·".join(note)


def quality(rng, a):
    h, w = a.shape[:2]
    k = w / REF_W
    note = []
    for op in rng.choice(["흐림", "손떨림", "노이즈", "JPEG", "해상도"], size=int(rng.integers(1, 3)), replace=False):
        if op == "흐림":
            s = rng.uniform(*BLUR_SIGMA)
            a = cv2.GaussianBlur(a, (0, 0), s * k)
            note.append("흐림 %.1f" % s)
        elif op == "손떨림":
            n = int(rng.uniform(*MOTION_LEN))
            size = max(3, int(n * k)) | 1
            ker = np.zeros((size, size), np.float32)
            th = rng.uniform(0, math.pi)
            c = size // 2
            d = (int(round(c * math.cos(th))), int(round(c * math.sin(th))))
            cv2.line(ker, (c - d[0], c - d[1]), (c + d[0], c + d[1]), 1.0, 1)
            a = cv2.filter2D(a, -1, ker / ker.sum())
            note.append("손떨림 %d" % n)
        elif op == "노이즈":
            s = rng.uniform(*NOISE_SIGMA)
            a = np.clip(a.astype(np.float32) + rng.normal(0, s, a.shape).astype(np.float32), 0, 255).astype(np.uint8)
            note.append("노이즈 %.0f" % s)
        elif op == "JPEG":
            q = int(rng.integers(JPEG_Q[0], JPEG_Q[1] + 1))
            buf = cv2.imencode(".jpg", cv2.cvtColor(a, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, q])[1]
            a = cv2.cvtColor(cv2.imdecode(buf, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
            note.append("JPEG %d" % q)
        else:
            f = rng.uniform(*DOWN)
            small = cv2.resize(a, (max(1, round(w * f)), max(1, round(h * f))), interpolation=cv2.INTER_AREA)
            a = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
            note.append("해상도 %.2f" % f)
    return a, "화질(%s)" % "·".join(note)


def make_variant(im, name, k):
    rng = np.random.default_rng(zlib.crc32(("%s|%d" % (name, k)).encode("utf-8")))
    pool = (lighting, shading) if NO_QUALITY else (lighting, shading, quality)
    picks = [f for f in pool if rng.random() < P_EACH]
    if not picks:
        picks = [pool[int(rng.integers(0, len(pool)))]]
    a, notes = im.copy(), []
    for f in picks:
        a, note = f(rng, a)
        notes.append(note)
    return a, " · ".join(notes)


def thumb_b64(a, width=300):
    h, w = a.shape[:2]
    t = cv2.resize(a, (width, round(width * h / w)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(t, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 82])
    return base64.b64encode(buf).decode("ascii")


def main():
    global TARGET, NO_QUALITY
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", default="C:/data")
    ap.add_argument("--roots", nargs="+", default=["C:/data/dataset_v8c_roots/dataset_v7c",
                                                   "C:/data/dataset_v8c_roots/dataset_v8addc"],
                    help="make_roots_v8c.py 산출 루트(v8c 라벨이 든 추출본 매니페스트)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--k", type=int, default=7, help="장당 변형본 수 (×8 까지 = 7)")
    ap.add_argument("--preview-only", type=int, default=0,
                    help="N>0 이면 태그가 서로 다른 N장만 처리하고 변형본 저장 없이 미리보기 HTML 만 만든다")
    ap.add_argument("--target", default=TARGET, help="늘릴 주 라벨 (기본 과볼록 · 11/20 크랙 격자는 '크레이터 크랙')")
    ap.add_argument("--no-quality", action="store_true", help="화질 변형을 빼고 조명·음영만 (11/20 크랙용)")
    args = ap.parse_args()

    TARGET, NO_QUALITY = args.target, args.no_quality
    rows = load_rows(args.data_root, args.roots)
    print("train %s %d장%s" % (TARGET, len(rows), " · 조명·음영만" if NO_QUALITY else ""))
    if args.preview_only:
        seen, pick = set(), []
        for r in rows:
            tag = r[1].split("_")[0]
            if tag not in seen:
                seen.add(tag)
                pick.append(r)
        rows = pick[:args.preview_only]
    os.makedirs(args.out if args.preview_only else os.path.join(args.out, "images"), exist_ok=True)
    log, html = [], []
    for i, (path, fname) in enumerate(rows):
        im = np.array(Image.open(path).convert("RGB"))
        stem, ext = os.path.splitext(fname)
        cells = [(im, "원본 추출본")]
        for k in range(2, args.k + 2):
            a, note = make_variant(im, fname, k)
            assert a.shape == im.shape
            name = "%s__a%d%s" % (stem, k, ext)
            if args.preview_only:
                cells.append((a, "%s — %s" % (name, note)))
            else:
                Image.fromarray(a).save(os.path.join(args.out, "images", name), quality=95)
            log.append({"file": name, "src": fname, "k": k, "ops": note})
        if args.preview_only:
            html.append("<h3>%s (%d×%d)</h3><div class=row>%s</div>" % (fname, im.shape[1], im.shape[0], "".join(
                "<figure><img src='data:image/jpeg;base64,%s'><figcaption>%s</figcaption></figure>" % (thumb_b64(a), n)
                for a, n in cells)))
        print("[%d/%d] %s" % (i + 1, len(rows), fname))
    if args.preview_only:
        out = os.path.join(args.out, "preview.html")
        with open(out, "w", encoding="utf-8") as f:
            f.write("<!doctype html><meta charset=utf-8><title>%s 증강 미리보기</title><style>"
                    "body{font-family:sans-serif;margin:16px;background:#fff;color:#111}"
                    ".row{display:flex;flex-wrap:wrap;gap:8px}figure{margin:0;width:300px}"
                    "img{width:300px;display:block}figcaption{font-size:12px;line-height:1.35;margin:2px 0 10px}"
                    "</style><h2>%s 증강 (나)안 미리보기 — %s, 장당 변형 %d개</h2>%s"
                    % (TARGET, TARGET, "조명 세기·음영만(화질 변형 없음)" if NO_QUALITY else "조명 세기·음영·화질", args.k, "".join(html)))
        print("미리보기:", out)
    else:
        with open(os.path.join(args.out, "variants.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["file", "src", "k", "ops"])
            w.writeheader()
            w.writerows(log)
        print("변형본 %d장 → %s" % (len(log), os.path.join(args.out, "images")))


if __name__ == "__main__":
    main()
