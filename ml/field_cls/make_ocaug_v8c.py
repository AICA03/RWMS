# -*- coding: utf-8 -*-
"""과볼록 저장형 증강본 생성 — (나)안: 구도·조명 세기·음영·화질 (11/12 팀장 지시).

train 주 라벨 과볼록(manifests_v8c)의 **원본 사진**에서 자르기 박스를 흔들어 다시 잘라낸 뒤(구도 — 추출본 밖의
실제 픽셀을 쓴다), 조명 세기·음영·화질 변형을 무작위로 얹어 장당 K개의 변형본을 저장한다. (가)안(make_ocrep_v8c.py)의
반복 링크 자리에 넣어 같은 장수로 비교하려는 것이다. 회전·상하 반전은 넣지 않는다(4:3 유지·팀장 결정).

- 구도(항상): 박스 중심 ±4% 이동 · 크기 0.90~1.08배 · 모서리별 ±2% 원근. 원본 경계 밖으로는 나가지 않는다.
- 조명 세기·음영·화질: 각각 확률 0.6(하나도 안 뽑히면 하나를 강제). 값 범위는 아래 상수.
- 변형은 (추출본 파일명, k) 로 시드를 고정해 재현된다. 출력 크기 = 추출본과 같은 픽셀 크기, JPEG q95.
- 검증: 원본에서 변형 없이 다시 자른 것이 기존 추출본과 같은지 장마다 대조한다(원본 대응 오류 방지).

  python ml/field_cls/make_ocaug_v8c.py --out C:/data/증강_20261112_과볼록 [--k 7] [--preview-only 6]
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import math
import os
import sys
import zlib

import cv2
import numpy as np
from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = "과볼록"
REF_W = 1493.0  # 모델 입력 가로 — 흐림·노이즈 크기를 이 해상도 기준 px 로 정한다

SHIFT, SCALE, PERSP = 0.04, (0.90, 1.08), 0.02           # 구도
GAMMA, TEMP = (0.70, 1.40), 0.08                         # 조명 세기: 감마 · 색온도(R/B 이득 ±)
GRAD_AMP, SHADOW_DARK, SHADOW_AXIS = (0.15, 0.35), (0.20, 0.45), (0.20, 0.45)  # 음영: 기울기 진폭 · 그림자 농도·반지름
BLUR_SIGMA, MOTION_LEN, NOISE_SIGMA = (0.8, 2.0), (5, 11), (4.0, 10.0)       # 화질(기준 해상도 px · 0~255)
JPEG_Q, DOWN = (35, 70), (0.50, 0.75)
P_EACH = 0.6


def load_rows(data_root, v8c_dir, roots):
    """(추출본 경로, 추출본 파일명, 원본 폴더, 원본 파일명, crop, 원본 크기) — train 주 라벨 과볼록만."""
    with open(os.path.join(v8c_dir, "train_manifest.csv"), encoding="utf-8-sig", newline="") as f:
        src_of = {(r["package"], str(int(r["id"]))): r["source"] for r in csv.DictReader(f)}
    rows = []
    for root in roots:
        # <루트>c 에는 매니페스트만 있고 이미지는 원래 추출 루트(dataset_v7·dataset_v8add)에 있다
        img_dir = os.path.join(data_root, os.path.basename(os.path.normpath(root))[:-1], "train", "images")
        with open(os.path.join(root, "train_manifest.csv"), encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["label"].strip() != TARGET:
                    continue
                rows.append({"img": os.path.join(img_dir, r["file"]), "file": r["file"],
                             "folder": src_of[(r["package"], str(int(r["id"])))], "orig_file": r["orig_file"],
                             "crop": json.loads(r["crop"]), "orig_size": (int(r["orig_w"]), int(r["orig_h"]))})
    return rows


def find_original(data_root, row, name_index):
    """원본 후보 중 크기가 매니페스트와 같고, 다시 자른 결과가 추출본과 같은 것 하나를 고른다."""
    folder = os.path.join(data_root, row["folder"])
    if folder not in name_index:
        idx = {}
        for dp, _, files in os.walk(folder):
            for f in files:
                idx.setdefault(f, []).append(os.path.join(dp, f))
        name_index[folder] = idx
    ref = np.asarray(Image.open(row["img"]).convert("L").resize((64, 48)), dtype=np.float32)
    good = []
    for p in name_index[folder].get(row["orig_file"], []):
        im = ImageOps.exif_transpose(Image.open(p))
        if im.size != row["orig_size"]:
            continue
        im = im.convert("RGB")
        x, y, w, h = crop_px(row["crop"], im.size)
        got = np.asarray(im.crop((x, y, x + w, y + h)).convert("L").resize((64, 48)), dtype=np.float32)
        if np.abs(got - ref).mean() < 2.0:
            good.append((p, im))
    assert good, "원본을 못 찾음: %s (%s)" % (row["file"], row["orig_file"])
    return good[0]


def crop_px(c, size):
    w0, h0 = size
    x0, y0 = round(c[0] * w0), round(c[1] * h0)
    return x0, y0, round((c[0] + c[2]) * w0) - x0, round((c[1] + c[3]) * h0) - y0


def compose(rng, im, box):
    """구도: 박스를 흔든 사각형을 원본에서 잘라 추출본과 같은 크기로 편다."""
    x, y, w, h = box
    w0, h0 = im.shape[1], im.shape[0]
    s = rng.uniform(*SCALE)
    cx = x + w / 2 + rng.uniform(-SHIFT, SHIFT) * w
    cy = y + h / 2 + rng.uniform(-SHIFT, SHIFT) * h
    hw, hh = w * s / 2, h * s / 2
    quad = np.array([[cx - hw, cy - hh], [cx + hw, cy - hh], [cx + hw, cy + hh], [cx - hw, cy + hh]], np.float32)
    quad += rng.uniform(-PERSP, PERSP, (4, 2)).astype(np.float32) * np.float32([w, h])
    quad[:, 0] = quad[:, 0].clip(0, w0 - 1)
    quad[:, 1] = quad[:, 1].clip(0, h0 - 1)
    dst = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    out = cv2.warpPerspective(im, cv2.getPerspectiveTransform(quad, dst), (w, h), flags=cv2.INTER_LINEAR)
    return out, "구도(크기 %.2f)" % s


def lighting(rng, a):
    g = math.exp(rng.uniform(math.log(GAMMA[0]), math.log(GAMMA[1])))
    t = rng.uniform(-TEMP, TEMP)
    base = (np.arange(256) / 255.0) ** g * 255.0
    for ch, gain in ((0, 1 + t), (2, 1 - t)):  # RGB 순서: R·B 이득을 반대로
        a[..., ch] = cv2.LUT(a[..., ch], np.clip(base * gain, 0, 255).astype(np.uint8))
    a[..., 1] = cv2.LUT(a[..., 1], np.clip(base, 0, 255).astype(np.uint8))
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


def make_variant(im, box, name, k):
    rng = np.random.default_rng(zlib.crc32(("%s|%d" % (name, k)).encode("utf-8")))
    a, note = compose(rng, im, box)
    notes = [note]
    picks = [f for f in (lighting, shading, quality) if rng.random() < P_EACH]
    if not picks:
        picks = [(lighting, shading, quality)[int(rng.integers(0, 3))]]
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", default="C:/data")
    ap.add_argument("--v8c", default=os.path.join(HERE, "..", "field_dataset", "manifests_v8c"))
    ap.add_argument("--roots", nargs="+", default=["C:/data/dataset_v8c_roots/dataset_v7c",
                                                   "C:/data/dataset_v8c_roots/dataset_v8addc"],
                    help="make_roots_v8c.py 산출 루트(추출본 파일명·crop·원본 파일명이 든 매니페스트)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--k", type=int, default=7, help="장당 변형본 수 (×8 까지 = 7)")
    ap.add_argument("--preview-only", type=int, default=0,
                    help="N>0 이면 태그가 서로 다른 N장만 처리하고 변형본 저장 없이 미리보기 HTML 만 만든다")
    args = ap.parse_args()

    rows = load_rows(args.data_root, args.v8c, args.roots)
    print("train 과볼록 %d장" % len(rows))
    if args.preview_only:
        seen, pick = set(), []
        for r in rows:
            tag = r["file"].split("_")[0]
            if tag not in seen:
                seen.add(tag)
                pick.append(r)
        rows = pick[:args.preview_only]
    os.makedirs(args.out if args.preview_only else os.path.join(args.out, "images"), exist_ok=True)
    name_index, log, html = {}, [], []
    for i, r in enumerate(rows):
        path, pil = find_original(args.data_root, r, name_index)
        im = np.asarray(pil)
        box = crop_px(r["crop"], pil.size)
        stem, ext = os.path.splitext(r["file"])
        cells = []
        if args.preview_only:
            x, y, w, h = box
            cells.append((im[y:y + h, x:x + w], "원본 추출본"))
        for k in range(2, args.k + 2):
            a, note = make_variant(im, box, r["file"], k)
            assert a.shape[:2] == (box[3], box[2])
            name = "%s__a%d%s" % (stem, k, ext)
            if args.preview_only:
                cells.append((a, "%s — %s" % (name, note)))
            else:
                Image.fromarray(a).save(os.path.join(args.out, "images", name), quality=95)
            log.append({"file": name, "src": r["file"], "k": k, "ops": note})
        if args.preview_only:
            html.append("<h3>%s (%d×%d)</h3><div class=row>%s</div>" % (r["file"], box[2], box[3], "".join(
                "<figure><img src='data:image/jpeg;base64,%s'><figcaption>%s</figcaption></figure>" % (thumb_b64(a), n)
                for a, n in cells)))
        print("[%d/%d] %s ← %s" % (i + 1, len(rows), r["file"], os.path.relpath(path, args.data_root)))
    if args.preview_only:
        out = os.path.join(args.out, "preview.html")
        with open(out, "w", encoding="utf-8") as f:
            f.write("<!doctype html><meta charset=utf-8><title>과볼록 증강 미리보기</title><style>"
                    "body{font-family:sans-serif;margin:16px;background:#fff;color:#111}"
                    ".row{display:flex;flex-wrap:wrap;gap:8px}figure{margin:0;width:300px}"
                    "img{width:300px;display:block}figcaption{font-size:12px;line-height:1.35;margin:2px 0 10px}"
                    "</style><h2>과볼록 증강 (나)안 미리보기 — 장당 변형 %d개</h2>%s" % (args.k, "".join(html)))
        print("미리보기:", out)
    else:
        with open(os.path.join(args.out, "variants.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["file", "src", "k", "ops"])
            w.writeheader()
            w.writerows(log)
        print("변형본 %d장 → %s" % (len(log), os.path.join(args.out, "images")))


if __name__ == "__main__":
    main()
