"""현장 사진이 모델 입력에서 Intel 만큼 디테일을 싣는지 비교한다.

비드만 따로 떼어 재려면 분할(segmentation)이 필요한데 두 데이터셋에서 안정적으로 되지
않는다(2026-10-13 시도 · 어두운 영역 기준 검출은 비드가 아니라 부품·배경을 잡았다).
그래서 분할 없이, **두 데이터셋을 똑같은 파이프라인에 넣고** 고주파 에너지 비율만 비교한다.

현장 사진은 중앙 크롭을 조여 가며 함께 잰다. 크롭을 조여도 Intel 수준에 닿지 않으면
부족분의 원인이 구도가 아니라 촬영 자체(해상도 설정 · ISO · 조도)라는 뜻이다.

읽는 법
-------
* 값이 높다고 좋은 것이 아니다. 배경이 복잡하면 올라간다 — 고프로 전체 프레임이 그 사례다.
  크롭을 조일수록 값이 **떨어지면** 그 높은 값은 배경이었다는 증거다.
* 따라서 이 수치는 "비드가 충분히 해상되는가" 를 혼자서 답하지 못한다. 비드 점유 비율은
  라벨링할 때 표본 몇십 장에 비드 박스를 같이 그려서 재는 것이 정확하다.

사용법
------
    python compare_intel.py [현장_루트] [intel_루트]
"""

import os
import random
import sys

import numpy as np
from survey import centre_fraction, crop_to_aspect, hf_ratio, read_gray, to_model_input  # noqa: F401

DEFAULT_FIELD = r"C:\data\field_20261008"
DEFAULT_INTEL = r"C:\data\intel_robotic_welding_dataset"
CROPS = [1.0, 0.7, 0.5, 0.35]
INTEL_PER_BATCH = 2
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".bmp")


def intel_sample(root, per_batch=INTEL_PER_BATCH, seed=42):
    """배치마다 고르게 뽑는다. 배치가 곧 용접 설정이라 한쪽에 쏠리면 비교가 흔들린다."""
    rng = random.Random(seed)
    out = []
    for batch in sorted(os.listdir(root)):
        bdir = os.path.join(root, batch)
        if not os.path.isdir(bdir):
            continue
        imgs = [
            os.path.join(dp, n)
            for dp, _, ns in os.walk(bdir)
            for n in ns
            if n.lower().endswith(IMAGE_EXT)
        ]
        if imgs:
            out.extend(rng.sample(imgs, min(per_batch, len(imgs))))
    return out


def quantiles(values):
    a = np.array(values, dtype=float)
    return np.percentile(a, [10, 50, 90])


def main():
    field_root = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_FIELD
    intel_root = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_INTEL

    intel_vals = []
    for p in intel_sample(intel_root):
        g = read_gray(p)
        if g is not None:
            intel_vals.append(hf_ratio(to_model_input(g)))
    if not intel_vals:
        print("Intel 사진을 찾지 못했다:", intel_root)
        return

    lo, med, hi = quantiles(intel_vals)
    print("모델 입력에서의 고주파 디테일 (높을수록 미세 디테일이 많다)\n")
    print(f"  intel  n={len(intel_vals):4d}  p10={lo:.4f} 중앙={med:.4f} p90={hi:.4f}")
    print(f"  -> intel p10~p90 띠 = {lo:.4f} ~ {hi:.4f}\n")

    folders = sorted(
        d for d in os.listdir(field_root) if os.path.isdir(os.path.join(field_root, d))
    )
    for folder in folders:
        paths = [
            os.path.join(field_root, folder, n)
            for n in sorted(os.listdir(os.path.join(field_root, folder)))
            if n.lower().endswith((".jpg", ".jpeg"))
        ]
        if not paths:
            continue
        print(f"  {folder}  n={len(paths)}")
        per_crop = {c: [] for c in CROPS}
        for p in paths:
            g = read_gray(p)
            if g is None:
                continue
            for c in CROPS:
                per_crop[c].append(hf_ratio(to_model_input(g, c)))
        for c in CROPS:
            v = np.array(per_crop[c], dtype=float)
            q = quantiles(v)
            inside = float(np.mean((v >= lo) & (v <= hi))) * 100
            print(
                f"    크롭 {c:.2f}  p10={q[0]:.4f} 중앙={q[1]:.4f} p90={q[2]:.4f}   intel 띠 안: {inside:.0f}%"
            )
        print()


if __name__ == "__main__":
    main()
