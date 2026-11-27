"""build_transform 회귀 검사 — 코드를 고쳐도 기존 조건의 텐서가 한 비트도 바뀌지 않았는지 본다.

4단계는 imgsz를 정수 하나에서 [h, w]로 넓힌다. 그 변경이 0~3단계가 쓰던
224 정사각 경로를 건드리면 지금까지의 실험 결과가 전부 오염된다.

학습을 다시 돌려 수치를 대조하는 방법도 있지만, GPU 비결정성 때문에 우연히
맞거나 엇갈릴 수 있다. 변환은 순수 CPU 연산이라 텐서를 직접 비교할 수 있고,
그쪽이 더 강한 증거다.

    python tests/test_transforms.py --record   # 코드 고치기 전에 기준값을 뜬다
    python tests/test_transforms.py            # 고친 뒤 대조한다

원본 이미지는 해시만 쓴다. 내용은 기록하지 않는다.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from transforms import PAD_FILL, build_transform  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASELINE = Path(__file__).with_name("transform_baseline.json")
N_SAMPLES = 24

# 변경 전후가 같아야 하는 조건 — 0~3단계가 실제로 쓴 것.
FROZEN_CASES = [("stretch", 224), ("pad", 224)]


def sample_images(root: Path) -> list[Path]:
    """데이터 전체에서 고르게 24장을 뽑는다. 정렬 기준이 고정이라 매번 같은 목록이 나온다."""
    paths = sorted(p for p in root.rglob("*.jpg"))
    if len(paths) < N_SAMPLES:
        raise SystemExit(f"이미지가 {len(paths)}장뿐이다 — WELD_DATA_ROOT를 확인한다: {root}")
    step = len(paths) / N_SAMPLES
    return [paths[int(i * step)] for i in range(N_SAMPLES)]


def tensor_digest(transform, path: Path) -> str:
    from PIL import Image

    with Image.open(path) as im:
        t = transform(im.convert("RGB"))
    return hashlib.sha256(t.numpy().tobytes()).hexdigest()


def digests(paths: list[Path], root: Path) -> dict:
    out = {}
    for mode, imgsz in FROZEN_CASES:
        transform = build_transform(mode, imgsz)
        out[f"{mode}:{imgsz}"] = [tensor_digest(transform, p) for p in paths]
    return {
        "n_samples": len(paths),
        "relative_paths": [p.relative_to(root).as_posix() for p in paths],
        "cases": out,
    }


def check_shapes(path: Path) -> list[str]:
    """[h, w] 경로가 의도한 모양을 내는지 본다 (4단계에서 새로 쓰는 경로).

    원본은 2000x900(2.222:1)이다. pad는 캔버스 안에 그 비율 그대로 들어가야 하고,
    stretch·native는 캔버스를 꽉 채워야 한다.
    """
    from PIL import Image

    failed = []

    def shape(mode, imgsz):
        with Image.open(path) as im:
            return tuple(build_transform(mode, imgsz)(im.convert("RGB")).shape)

    for mode, imgsz, want in [
        ("stretch", 224, (3, 224, 224)),            # 정수 경로가 그대로 산다
        ("stretch", [320, 320], (3, 320, 320)),     # [h, w]로 같은 정사각
        ("native", [160, 352], (3, 160, 352)),      # R1 native
        ("native", [224, 480], (3, 224, 480)),      # R2 native
        ("native", [288, 640], (3, 288, 640)),      # R3 native — 정확히 2.2222:1
        ("pad", [224, 224], (3, 224, 224)),
        ("pad", [448, 448], (3, 448, 448)),
    ]:
        got = shape(mode, imgsz)
        tag = f"{mode}:{imgsz}"
        if got == want:
            print(f"OK   {tag} -> {got}")
        else:
            failed.append(f"{tag}: {got} (기대 {want})")

    # native를 정사각으로 주면 조건을 잘못 적은 것이다 — 막혀야 한다
    try:
        build_transform("native", 224)
        failed.append("native:224 정사각이 통과했다 — 조건 오기재를 못 막는다")
    except ValueError:
        print("OK   native:224 정사각 거부")

    # pad는 종횡비를 지켜야 한다. 2000x900을 224 캔버스에 넣으면 내용이 224x101이다
    with Image.open(path) as im:
        src_w, src_h = im.size
        t = build_transform("pad", [224, 224])(im.convert("RGB"))
    fill = PAD_FILL[0] / 255.0
    content_rows = [int(r) for r in range(224) if not bool((t[0, r, :] == fill).all())]
    got_h = content_rows[-1] - content_rows[0] + 1 if content_rows else 0
    want_h = max(1, round(src_h * min(224 / src_w, 224 / src_h)))
    if got_h == want_h:
        print(f"OK   pad 종횡비 유지 — 원본 {src_w}x{src_h} -> 내용 224x{got_h} (여백 {round((1-got_h/224)*100)}%)")
    else:
        failed.append(f"pad 내용 높이 {got_h} (기대 {want_h}) — 종횡비가 깨졌다")
    return failed


def data_root() -> Path:
    raw = os.environ.get("WELD_DATA_ROOT")
    if not raw:
        env = Path(__file__).resolve().parents[2] / ".env"
        if env.exists():
            for line in env.read_text(encoding="utf-8").splitlines():
                if line.startswith("WELD_DATA_ROOT="):
                    raw = line.split("=", 1)[1].strip()
                    break
    if not raw:
        raise SystemExit("WELD_DATA_ROOT가 없다")
    return Path(raw)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="기준값을 새로 뜬다 (코드 변경 전에만)")
    args = parser.parse_args()

    root = data_root()
    paths = sample_images(root)
    current = digests(paths, root)

    if args.record:
        if BASELINE.exists():
            raise SystemExit(f"기준값이 이미 있다. 덮어쓰려면 먼저 지운다: {BASELINE}")
        BASELINE.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"기준값 저장 — 표본 {current['n_samples']}장 · 조건 {len(current['cases'])}개")
        print(f"  {BASELINE}")
        return

    if not BASELINE.exists():
        raise SystemExit(f"기준값이 없다. 코드를 고치기 전에 --record 로 먼저 뜬다: {BASELINE}")
    base = json.loads(BASELINE.read_text(encoding="utf-8"))

    if base["relative_paths"] != current["relative_paths"]:
        raise SystemExit("표본 목록이 달라졌다 — 데이터가 바뀌었는지 확인한다. 비교 불가")

    print("[1] 기존 조건 동치 검사")
    failed = []
    for key, expected in base["cases"].items():
        got = current["cases"].get(key)
        if got is None:
            failed.append(f"{key}: 조건이 사라졌다")
        else:
            bad = [i for i, (a, b) in enumerate(zip(expected, got)) if a != b]
            if bad:
                failed.append(f"{key}: {len(bad)}/{len(expected)}장 불일치 (첫 번째 {bad[0]}번)")
            else:
                print(f"OK   {key} — {len(expected)}장 전부 동일")

    print("\n[2] [h, w] 경로 검사")
    failed += check_shapes(paths[0])

    if failed:
        print("\n실패 — 변경이 기존 조건을 건드렸거나 새 경로가 틀렸다. 본 실험을 시작하면 안 된다.")
        for f in failed:
            print(f"  FAIL {f}")
        raise SystemExit(1)
    print("\n전부 통과 — 기존 조건은 그대로이고 [h, w] 경로가 의도대로 동작한다")


if __name__ == "__main__":
    main()
