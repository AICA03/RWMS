"""현장 촬영 사진을 모델 입력 기준으로 조사한다.

왜 필요한가
-----------
현장 사진은 Intel 데이터와 촬영 조건이 다르다. 그 차이가 모델에 실제로 영향을 주는지는
원본 해상도가 아니라 **모델이 보는 480x224** 에서 판단해야 한다. 이 스크립트는 사진마다

  * EXIF (기기 · ISO · 조리개 · 초점거리 · 촬영시각 · 회전 플래그)
  * 초점 상태 (전체 / 중앙 / 3x3 중 가장 선명한 칸)
  * 모델 입력에서 남는 고주파 디테일

을 재서 한 CSV 로 낸다. `compare_intel.py` 가 이 CSV 를 Intel 과 나란히 놓는다.

주의
----
* 라플라시안 분산은 **초점뿐 아니라 그 영역에 디테일이 얼마나 있는지**도 같이 잰다.
  매끈한 금속이 중앙에 크게 찍히면 초점이 맞아도 중앙 점수가 낮다. 숫자만으로
  "흐리다" 고 단정하지 말고 사진을 함께 볼 것 (2026-10-13 실제로 이 함정에 빠졌다).
* 고주파 비율도 같은 한계가 있다. 배경이 복잡하면 값이 올라간다 — 고프로가 그 사례다.

사용법
------
    python survey.py                      # 기본 루트
    python survey.py <데이터_루트> <출력.csv>
"""

import csv
import os
import sys

import cv2
import numpy as np
from PIL import Image

DEFAULT_ROOT = r"C:\data\field_20261008"
MODEL_W, MODEL_H = 480, 224
MODEL_ASPECT = MODEL_W / MODEL_H
WORK_SHORT = 512
HF_CUTOFF = 0.25
ORIENT_TAG = 0x0112
EXIF_SUB_IFD = 0x8769

_yy = (np.arange(MODEL_H) - MODEL_H / 2) / (MODEL_H / 2)
_xx = (np.arange(MODEL_W) - MODEL_W / 2) / (MODEL_W / 2)
_HF_MASK = np.sqrt(_yy[:, None] ** 2 + _xx[None, :] ** 2) > HF_CUTOFF

EXIF_TEXT_TAGS = {"make": 0x010F, "model": 0x0110, "taken": 0x9003}
EXIF_NUM_TAGS = {"fnum": 0x829D, "focal": 0x920A, "iso": 0x8827, "exposure": 0x829A}
EXIF_TAGS = dict(EXIF_TEXT_TAGS, **EXIF_NUM_TAGS)


def read_gray(path):
    """cv2.imread 는 한글 경로에서 조용히 실패한다. 바이트로 읽어 디코드한다."""
    with open(path, "rb") as fh:
        buf = np.frombuffer(fh.read(), np.uint8)
    return cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE)


def read_exif(path):
    out = {k: "" for k in EXIF_TAGS}
    out["orientation"] = ""
    out["stored_w"] = out["stored_h"] = ""
    try:
        with Image.open(path) as im:
            out["stored_w"], out["stored_h"] = im.size
            ex = im.getexif()
            out["orientation"] = ex.get(ORIENT_TAG, 1)
            # ISO·조리개·초점거리는 최상위 IFD 가 아니라 Exif 하위 IFD(0x8769)에 있다.
            sub = ex.get_ifd(EXIF_SUB_IFD) or {}
            for key, tag in EXIF_TEXT_TAGS.items():
                if ex.get(tag) is not None:
                    out[key] = str(ex.get(tag)).strip()
                elif sub.get(tag) is not None:
                    out[key] = str(sub.get(tag)).strip()
            for key, tag in EXIF_NUM_TAGS.items():
                v = sub.get(tag, ex.get(tag))
                if v is None:
                    continue
                try:
                    out[key] = round(float(v), 3)
                except (TypeError, ValueError):
                    out[key] = str(v).strip()
    except Exception as exc:  # noqa: BLE001 - EXIF 구조는 기기마다 달라 예외를 고정할 수 없다
        # 조용히 넘기지 않는다. EXIF 가 비면 ISO·회전 진단이 통째로 빠지기 때문이다.
        print("EXIF 읽기 실패:", os.path.basename(path), exc)
    return out


def resize_short(gray, short):
    h, w = gray.shape[:2]
    s = short / min(h, w)
    if s >= 1.0:
        return gray
    return cv2.resize(
        gray, (max(1, int(round(w * s))), max(1, int(round(h * s)))), interpolation=cv2.INTER_AREA
    )


def centre_fraction(gray, frac):
    if frac >= 1.0:
        return gray
    h, w = gray.shape[:2]
    ch, cw = int(h * frac), int(w * frac)
    return gray[(h - ch) // 2 : (h - ch) // 2 + ch, (w - cw) // 2 : (w - cw) // 2 + cw]


def crop_to_aspect(gray, aspect):
    h, w = gray.shape[:2]
    if w / h > aspect:
        nw = int(round(h * aspect))
        return gray[:, (w - nw) // 2 : (w - nw) // 2 + nw]
    nh = int(round(w / aspect))
    return gray[(h - nh) // 2 : (h - nh) // 2 + nh, :]


def to_model_input(gray, frac=1.0):
    return cv2.resize(
        crop_to_aspect(centre_fraction(gray, frac), MODEL_ASPECT),
        (MODEL_W, MODEL_H),
        interpolation=cv2.INTER_AREA,
    )


def lap_var(gray):
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def hf_ratio(small):
    """모델 입력에서 고주파 대역이 가진 에너지 비율. 전체 에너지로 나눠 밝기·대비에 둔하다."""
    f = small.astype(np.float64)
    f = f - f.mean()
    spec = np.abs(np.fft.fftshift(np.fft.fft2(f))) ** 2
    total = spec.sum()
    return float(spec[_HF_MASK].sum() / total) if total > 0 else 0.0


def best_tile(work, n=3):
    h, w = work.shape[:2]
    scores = [
        lap_var(work[r * h // n : (r + 1) * h // n, c * w // n : (c + 1) * w // n])
        for r in range(n)
        for c in range(n)
    ]
    return int(np.argmax(scores))


def scan(path):
    gray = read_gray(path)
    if gray is None:
        return None
    work = resize_short(gray, WORK_SHORT)
    g_global = lap_var(work)
    g_centre = lap_var(resize_short(centre_fraction(gray, 0.5), WORK_SHORT))
    row = {
        "w": gray.shape[1],
        "h": gray.shape[0],
        "aspect": round(gray.shape[1] / gray.shape[0], 3),
        "sharp_global": round(g_global, 1),
        "sharp_centre": round(g_centre, 1),
        "centre_ratio": round(g_centre / g_global, 3) if g_global > 0 else "",
        "best_tile": best_tile(work),  # 4 = 3x3 의 중앙
        "hf_ratio": round(hf_ratio(to_model_input(gray)), 5),
        "mean_lum": round(float(np.mean(work)), 1),
    }
    row.update(read_exif(path))
    return row


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ROOT
    out_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(root, "survey.csv")

    rows = []
    for dirpath, _, names in os.walk(root):
        folder = os.path.relpath(dirpath, root)
        for name in sorted(names):
            if not name.lower().endswith((".jpg", ".jpeg")):
                continue
            r = scan(os.path.join(dirpath, name))
            if r is None:
                print("디코드 실패:", name)
                continue
            r["folder"] = folder
            r["name"] = name
            rows.append(r)
            if len(rows) % 200 == 0:
                print("조사", len(rows), flush=True)

    if not rows:
        print("사진을 찾지 못했다:", root)
        return

    cols = (
        ["folder", "name", "w", "h", "aspect", "orientation", "stored_w", "stored_h"]
        + list(EXIF_TAGS)
        + ["sharp_global", "sharp_centre", "centre_ratio", "best_tile", "hf_ratio", "mean_lum"]
    )
    with open(out_path, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)
    print(f"\n{len(rows)}장 -> {out_path}")

    for folder in sorted({r["folder"] for r in rows}):
        sub = [r for r in rows if r["folder"] == folder]
        hf = np.array([r["hf_ratio"] for r in sub], dtype=float)
        iso = [r["iso"] for r in sub if r["iso"] != ""]
        rot = sum(1 for r in sub if r["orientation"] not in ("", 1))
        print(f"\n{folder}  n={len(sub)}")
        print("  해상도      : {}".format(sorted({(r["w"], r["h"]) for r in sub})))
        print(f"  모델입력 디테일(중앙값) : {float(np.median(hf)):.4f}")
        if iso:
            print(f"  ISO         : {min(iso):.0f} ~ {max(iso):.0f}")
        print(f"  EXIF 회전 걸린 장수    : {rot}")
        centre = sum(1 for r in sub if r["best_tile"] == 4)
        print(f"  가장 선명한 칸이 중앙   : {centre}/{len(sub)}")


if __name__ == "__main__":
    main()
