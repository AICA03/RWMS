"""YOLO11-cls 백본 + sigmoid 다중 라벨 학습 (ADR-003).

모델(헤드 포함)은 ultralytics 그대로 쓴다 — 학습 모드에서 raw 로짓이 나오므로
손실함수(BCE 또는 Focal, --loss)만 걸면 되고, 헤드 수정·서브클래싱이 필요 없다.

본 학습 (Colab GPU):
    uv run python train.py --epochs 30 --batch-size 64 --workers 2

조원 모델과 비교할 학습 — 팀 공식 분할 사용(필수, 분할이 다르면 비교 불가):
    uv run python train.py --epochs 30 --batch-size 64 --workers 2 \
        --split-file splits/v2_661717_s42.json

손실함수 비교군 (Focal Loss):
    uv run python train.py --epochs 30 --batch-size 64 --workers 2 --loss focal --out runs/focal

중단된 학습 재개 (--epochs는 목표 총 epoch 수. seed·loss·lr 등 실행 설정과 분할은
체크포인트에서 복원되어 전부 출력되고, 저장 위치도 체크포인트가 있는 폴더가 기본값):
    uv run python train.py --epochs 60 --resume runs/multilabel/last.pt

스모크테스트(소량·로컬 CPU) 커맨드는 ml/README.md 참고.
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Subset

from dataset import (
    WeldingImageDataset,
    collect_labels,
    load_manifest,
    load_official_split,
    sample_groups,
    split_by_batch,
    split_fingerprint,
    verify_images,
)
from labels import _CATEGORY_TO_LABELS, CLASSES, DEFAULT_THRESHOLD, NUM_CLASSES
from losses import LOSS_NAMES, make_criterion
from metrics import METRIC_VERSION, combine_views, multilabel_f1, multilabel_map, sweep_threshold
from model_io import (
    MODEL_SIZES,
    atomic_replace,
    create_model,
    load_checkpoint,
    normalize_device,
    save_checkpoint,
    unwrap_logits,
)

DEFAULT_DATA_ROOT = (
    Path(__file__).parent.parent
    / "data/intel_robotic_welding_dataset/intel_robotic_welding_dataset"
)
DEFAULT_OUT = Path(__file__).parent / "runs/multilabel"
DEFAULT_IMGSZ = 224

# 체크포인트에 저장되어 재개 시 CLI보다 우선하는 실행 설정과 그 기본값.
# seed·categories·max_images가 어긋나면 데이터 분할이 달라져 배치 누수(BR-02 위반)가 되고,
# loss·lr·batch_size가 어긋나면 비교 실험이 오염되며, imgsz가 어긋나면 해상도가 갈라진다.
# argparse 쪽 기본값은 전부 None(=미명시 표시, --out과 같은 패턴)으로 두고
# 실제 기본값은 여기 한 곳에만 둔다 — 명시 여부를 sys.argv 수동 파싱 없이 구분하기 위함
# (수동 파싱은 argparse의 접두어 축약 입력 `--los focal`을 미명시로 오판한다).
RUN_CONFIG_DEFAULTS = {
    "seed": 0,
    "loss": "bce",
    "categories": "",
    "max_images": 0,
    "lr": 1e-3,
    "batch_size": 32,
    "imgsz": DEFAULT_IMGSZ,
    "model_size": "n",  # 모델 구조 자체가 달라지므로 seed·loss처럼 재개 시 변경 거부
    # 팀 공식 분할 파일 경로("" = 미사용, 자체 split_by_batch로 나눔). 모델 비교가
    # 목적이면 이 분할을 써야 한다 — 값이 바뀌면 다른 데이터로 학습하는 것이므로
    # seed·categories와 같은 재개 정체성 취급.
    "split_file": "",
    # 3단계 추가 — 데이터 정체성에 속하므로 재개 시 변경을 거부해야 한다.
    "augment": False,  # 비교 대상 C가 증강 없이 학습했다
    "draft": False,    # draft 축소 디코딩은 C와 다른 전처리다
}

# 재개 시 CLI 명시 입력으로 변경을 허용하는 키 — 분할·실험 정체성과 무관한 것만.
# lr은 낮춰서 이어 학습, batch_size는 GPU가 다른 환경에서의 재개를 막지 않기 위함.
# 나머지 키는 명시해도 거부.
RESUMABLE_OVERRIDES = {"lr", "batch_size"}

# 재개 정체성과 무관해 체크포인트에 저장하지 않는 인자.
# 새 인자를 추가할 때는 RUN_CONFIG_DEFAULTS(복원 대상)나 이 목록 중 한쪽에 반드시 올릴 것 —
# 둘 다 빠지면 재개 시 복원도 거부도 없이 조용히 기본값으로 이어진다 (테스트가 강제함).
NON_IDENTITY_ARGS = {"data_root", "epochs", "device", "workers", "out", "resume"}


def config_equal(key: str, a, b) -> bool:
    """실행 설정 값 비교. categories는 순서 무관 집합 비교 — split_by_batch가 집합으로
    쓰므로 'Good,Porosity'와 'Porosity,Good'은 같은 분할 정체성이다 (오탐 거부 방지)."""
    if key == "categories":
        return set(str(a).split(",")) == set(str(b).split(","))
    return a == b


def restore_run_config(args: argparse.Namespace, checkpoint: dict, explicit: set[str]) -> None:
    """재개 시 실행 설정을 체크포인트에서 복원한다 — 체크포인트가 진실.

    CLI로 다른 값을 명시하면(그 값이 argparse 기본값과 같더라도) 거부한다 — 다른 seed로
    재개하면 분할이 재계산되어 학습했던 배치가 val로 새는 BR-02 위반이 된다.
    예외는 RESUMABLE_OVERRIDES(lr·batch_size): 분할 정체성과 무관하므로 명시 시 변경 허용.
    복원된 값은 전부 출력한다 — 스모크 설정(categories·max_images)이 몰래 살아나는 것 방지.
    """
    # 체크포인트에 기록된 실행 설정의 지역 사본 — 호출자의 dict에 유추값을 주입하지 않는다
    saved = {k: checkpoint[k] for k in RUN_CONFIG_DEFAULTS if k in checkpoint}
    # 구버전 체크포인트는 meta에 lr이 없지만 optimizer_state에는 실효 lr이 남아 있다
    # (구 코드도 스케줄러 없이 로드 직후 group lr을 항상 args.lr로 맞췄으므로 신뢰 가능) —
    # 사용자 기억에 의존하는 명시 입력 대신 이 값을 복원에 쓴다.
    # (main은 optimizer_state 없는 체크포인트를 사전 거부하므로 두 번째 조건은 이 함수를
    #  직접 호출하는 테스트/도구를 위한 방어다)
    if "lr" not in saved and "optimizer_state" in checkpoint:
        saved["lr"] = checkpoint["optimizer_state"]["param_groups"][0]["lr"]
    # 결측 "정체성" 키를 기본값으로 조용히 채우면 focal로 학습하던 실행이 bce로 이어지는
    # 식으로 실험이 오염된다 — 명시 입력을 요구한다. 변경 허용 키(lr·batch_size)는
    # 아무 값이나 유효하므로 원값 복기를 강요하지 않고 기본값으로 진행한다.
    need_explicit = [
        k
        for k in RUN_CONFIG_DEFAULTS
        if k not in saved and k not in explicit and k not in RESUMABLE_OVERRIDES
    ]
    if need_explicit:
        flags = " ".join("--" + k.replace("_", "-") + " <원래 값>" for k in need_explicit)
        raise SystemExit(
            f"구버전 체크포인트라 실행 설정 {need_explicit}가 기록돼 있지 않음 — "
            f"원래 실행에 썼던 값을 직접 명시해야 재개 가능: {flags}"
        )
    restored = []
    for key in RUN_CONFIG_DEFAULTS:
        if key not in saved:
            if key in explicit:
                restored.append(f"{key}={getattr(args, key)!r} (체크포인트에 없음 → CLI 명시값)")
            else:  # RESUMABLE_OVERRIDES만 여기 도달 — 변경 허용 키라 기본값으로 안전
                setattr(args, key, RUN_CONFIG_DEFAULTS[key])
                restored.append(f"{key}={RUN_CONFIG_DEFAULTS[key]!r} (체크포인트에 없음 → 기본값)")
            continue
        current = getattr(args, key)
        if key in explicit and not config_equal(key, current, saved[key]):
            if key in RESUMABLE_OVERRIDES:
                # 명시 없이 몰래 바뀌는 일만 차단하고, 변경 사실은 복원 로그에 남긴다
                restored.append(f"{key}={current} (체크포인트 {saved[key]} → CLI 명시값으로 변경)")
                continue
            raise SystemExit(
                f"--{key.replace('_', '-')} {current}가 체크포인트의 {saved[key]}와 다름 — "
                "재개는 저장된 실행 설정 그대로만 가능 (다르게 돌리려면 새 학습을 시작할 것)"
            )
        setattr(args, key, saved[key])
        restored.append(f"{key}={saved[key]!r}")
    print("재개 설정 복원:", ", ".join(restored))


def build_parser() -> argparse.ArgumentParser:
    """인자 정의만 담당 — 검증·후처리는 parse_args. (테스트가 레지스트리 완전성 검사에 사용)"""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    p.add_argument("--augment", dest="augment", action="store_const", const=True, default=None,
                   help="학습셋 증강(조도·회전·좌우반전) 사용 (기본 미사용 — 3단계 비교 조건)")
    p.add_argument("--draft", dest="draft", action="store_const", const=True, default=None,
                   help="JPEG draft 축소 디코딩 사용 (기본 미사용 — 비교 대상과 전처리를 맞춘다)")
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="배치 크기 (기본 32, --resume 시 체크포인트 값 — 명시하면 변경 허용)",
    )
    p.add_argument(
        "--imgsz",
        type=int,
        default=None,
        help=f"입력 크기 (기본 {DEFAULT_IMGSZ}, --resume 시 체크포인트 값 사용)",
    )
    p.add_argument(
        "--lr", type=float, default=None, help="학습률 (기본 1e-3, --resume 시 체크포인트 값)"
    )
    p.add_argument(
        "--loss", choices=LOSS_NAMES, default=None, help="손실함수 (기본 bce, 비교 실험용)"
    )
    p.add_argument(
        "--model-size",
        choices=list(MODEL_SIZES),
        default=None,
        help="YOLO11-cls 모델 크기 (기본 n, --resume 시 체크포인트 값)",
    )
    p.add_argument(
        "--seed",
        type=int,
        default=None,
        help="시드 — 모델 초기화·셔플용. --split-file 없이 쓰면 분할도 이 값으로 결정됨(기본 0)",
    )
    p.add_argument(
        "--split-file",
        default=None,
        help=(
            "팀 공식 분할 파일 경로(예: splits/v2_661717_s42.json). 지정하면 데이터 분할이 "
            "이 파일로 고정되고 --seed는 모델 쪽에만 영향(모델 비교 시 필수 — 분할이 다르면 "
            "비교 불가). 기본은 미사용(자체 split_by_batch, seed로 분할도 함께 바뀜)"
        ),
    )
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument(
        "--workers", type=int, default=0, help="DataLoader 프로세스 수 (Windows는 0 권장)"
    )
    p.add_argument(
        "--out",
        type=Path,
        default=None,
        help=f"저장 위치 (기본 {DEFAULT_OUT}, --resume 시 체크포인트가 있는 폴더)",
    )
    p.add_argument("--resume", type=Path, default=None, help="last.pt 경로 — 중단 지점부터 재개")
    # 스모크테스트용
    p.add_argument(
        "--categories", default=None, help="쉼표 구분 카테고리 필터 (스모크용, 기본 전체)"
    )
    p.add_argument(
        "--max-images", type=int, default=None, help="split당 이미지 상한 (기본 0=무제한)"
    )
    return p


def parse_args() -> argparse.Namespace:
    p = build_parser()
    args = p.parse_args()

    # 잘못된 입력은 데이터 로딩·모델 다운로드 전에 즉시 실패시킨다
    if args.epochs < 1:
        p.error(f"--epochs는 1 이상이어야 함: {args.epochs}")
    if args.batch_size is not None and args.batch_size < 1:
        p.error(f"--batch-size는 1 이상이어야 함: {args.batch_size}")
    if args.imgsz is not None and args.imgsz < 32:
        p.error(f"--imgsz는 32 이상이어야 함: {args.imgsz}")
    if args.lr is not None and args.lr <= 0:
        p.error(f"--lr은 0보다 커야 함: {args.lr}")
    if args.max_images is not None and args.max_images < 0:
        p.error(f"--max-images는 0 이상이어야 함: {args.max_images}")
    if args.split_file and not Path(args.split_file).exists():
        p.error(f"--split-file 경로가 없음: {args.split_file}")
    args.device = normalize_device(args.device)
    if args.categories:
        known = set(_CATEGORY_TO_LABELS)
        unknown = set(args.categories.split(",")) - known
        if unknown:
            p.error(f"모르는 카테고리 {sorted(unknown)} — 가능한 값: {sorted(known)}")

    # 스모크 설정에는 --out 명시 필수 — 기본 폴더(runs/multilabel)에 80장짜리 스모크
    # 산출물이 정본 best.pt처럼 생성되고 이후 본 학습까지 막는 것 방지
    if not args.resume and args.out is None and (args.categories or args.max_images):
        p.error("--categories/--max-images 사용 시 --out을 지정할 것 (기본 폴더 오염 방지)")

    # 저장 위치 확정: --resume이면 체크포인트 폴더가 기본 (best/last 계보가 갈라지는 것 방지)
    if args.resume:
        args.resume = args.resume.resolve()
    if args.out is None:
        args.out = args.resume.parent if args.resume else DEFAULT_OUT
    args.out = args.out.resolve()

    # 기존 학습 결과 덮어쓰기 방지. last.pt만 검사하면 Colab에서 best.pt만 내려받은
    # 폴더가 뚫리므로 둘 다 본다. (경로 비교가 아니라 파일 존재로 검사)
    existing = [name for name in ("last.pt", "best.pt") if (args.out / name).exists()]
    if not args.resume and existing:
        p.error(
            f"{args.out}에 기존 학습 결과({', '.join(existing)})가 있음 — "
            "이어서 하려면 --resume, 새로 하려면 다른 --out을 지정할 것"
        )
    if args.resume and args.out != args.resume.parent and existing:
        # 재개 결과를 다른 폴더에 쓰는 건 새 계보 — 기존 계보 위에 덮어쓰기 금지.
        # (split.json 잔재는 main의 write_split_record가 내용 비교로 보호한다 —
        #  실패한 fork 재시도가 자기 잔재에 막히지 않도록 여기서는 검사하지 않음)
        p.error(
            f"--out {args.out}에 다른 학습 계보({', '.join(existing)})가 있음 — "
            "재개 결과를 저장할 빈(또는 새) 폴더를 지정할 것"
        )
    # 과거 체크포인트로 재개해 최신 last.pt를 덮어쓰는 실수는 파일명이 아니라 epoch로
    # 판단해야 한다 (best.pt를 last.pt로 이름 바꾼 사본 등) — main()의 check_not_rewinding.

    # 재개가 아니면 실행 설정의 미입력(None)을 기본값으로 채운다.
    # 재개면 None을 그대로 남겨 restore_run_config가 "명시 안 함"으로 판별한다.
    if not args.resume:
        for key, default in RUN_CONFIG_DEFAULTS.items():
            if getattr(args, key) is None:
                setattr(args, key, default)
    return args


def check_not_rewinding(resume: Path, out: Path, resume_ckpt: dict) -> None:
    """같은 폴더의 last.pt를 과거이거나 다른 계보인 체크포인트로 덮는 것을 거부한다.

    과거 epoch로 재개하면 첫 save_checkpoint가 더 최신인 last.pt를 과거 파생본으로
    덮어쓴다. 파일명("best.pt인가")이 아니라 epoch를 비교해야 best.pt를 last.pt로
    이름 바꿔 넣은 사본이나 보관용 사본(last_e30.pt 등)도 올바르게 판정된다.
    epoch가 더 높아도 실행 정체성(loss·seed 등)이 다른 체크포인트면 거부한다 —
    다른 계보(예: focal)의 재개 결과가 이 폴더(예: bce)를 탈취하는 것 방지.
    """
    sibling = out / "last.pt"
    if sibling == resume or not sibling.exists():
        return
    sibling_ckpt = load_ckpt_meta_or_exit(sibling, "되감기 검사")
    last_epoch = sibling_ckpt.get("epoch")
    if last_epoch is None:  # epoch 없는 이형 파일
        raise SystemExit(
            f"{sibling}에 epoch 메타가 없어 되감기 검사 불가 — 이 프로젝트 체크포인트가 아님. "
            "파일을 치우거나 다른 --out을 지정할 것"
        )
    if last_epoch > resume_ckpt["epoch"]:
        raise SystemExit(
            f"재개 체크포인트(epoch {resume_ckpt['epoch']})가 {sibling}(epoch {last_epoch})보다 "
            "과거 — 그대로 진행하면 최신 이력을 덮어씀. "
            "last.pt로 재개하거나 새 폴더를 --out으로 지정할 것"
        )
    for key in RUN_CONFIG_DEFAULTS:
        if key in RESUMABLE_OVERRIDES:  # lr·batch_size는 계보 정체성이 아님
            continue
        if (
            key in resume_ckpt
            and key in sibling_ckpt
            and not config_equal(key, resume_ckpt[key], sibling_ckpt[key])
        ):
            raise SystemExit(
                f"재개 체크포인트의 {key}={resume_ckpt[key]!r}가 이 폴더 last.pt의 "
                f"{sibling_ckpt[key]!r}와 다름 — 다른 계보의 재개 결과로 이 폴더를 덮어쓰게 됨. "
                "새 폴더를 --out으로 지정할 것"
            )


def load_ckpt_meta_or_exit(path: Path, purpose: str) -> dict:
    """가드용 체크포인트 메타 읽기 — 손상·이형 파일은 traceback 대신 안내로 실패한다.

    (모델 복원까지 필요하면 model_io.load_checkpoint를 쓸 것 — 이 헬퍼는 epoch·best_macro
    같은 메타만 보는 check_not_rewinding·seed_best_from_folder 공용이다)
    """
    try:
        ckpt = torch.load(path, map_location="cpu", weights_only=True)
    except Exception as e:
        raise SystemExit(
            f"{path}를 읽을 수 없어 {purpose} 불가({e.__class__.__name__}: {e}) — "
            "손상됐거나 이 프로젝트 체크포인트가 아님. 파일을 치우거나 다른 --out을 지정할 것"
        ) from e
    if not isinstance(ckpt, dict):  # 순수 텐서 저장본 등 — .get() 접근 전에 안내로 실패
        raise SystemExit(
            f"{path}가 체크포인트 dict가 아님({type(ckpt).__name__}) — {purpose} 불가. "
            "파일을 치우거나 다른 --out을 지정할 것"
        )
    return ckpt


def seed_best_from_folder(out: Path, resume: Path, best_macro: float, args) -> float:
    """best 갱신 기준을 재개 체크포인트 값과 폴더의 실제 best.pt 중 높은 쪽으로 시드한다.

    last.pt 없이 best.pt와 과거 사본만 있는 폴더에서 과거 사본으로 재개하면
    (check_not_rewinding은 last.pt만 보므로 통과) 재개 체크포인트의 best_macro가 낮아
    첫 "갱신"이 더 좋은 기존 best.pt를 더 나쁜 모델로 덮어쓴다 — 파일 기준으로 막는다.
    단 macro는 같은 카테고리 구성·같은 지표 공식끼리만 비교 가능하므로(metrics 참조),
    다른 계보/구성/공식의 best.pt는 조용히 비교하지 않고 중단한다.
    """
    best_path = out / "best.pt"
    if not best_path.exists() or best_path == resume:
        return best_macro
    existing = load_ckpt_meta_or_exit(best_path, "best 기준 확인")
    for key in RUN_CONFIG_DEFAULTS:
        if key in RESUMABLE_OVERRIDES:
            continue
        if key in existing and not config_equal(key, getattr(args, key), existing[key]):
            raise SystemExit(
                f"{best_path}의 {key}={existing[key]!r}가 이번 실행({getattr(args, key)!r})과 "
                "다름 — 다른 계보/구성의 best.pt가 섞인 폴더라 macro 비교 불가. "
                "파일을 치우거나 다른 --out을 지정할 것"
            )
    if existing.get("metric_version", 1) != METRIC_VERSION:
        raise SystemExit(
            f"{best_path}는 다른 지표 공식(metric_version "
            f"{existing.get('metric_version', 1)})으로 기록됨 — best 비교 불가. "
            "파일을 다른 곳으로 옮기고 재개하면 이번 실행 기준으로 best.pt를 새로 만든다"
        )
    return max(best_macro, existing.get("best_macro", existing.get("f1_macro", -1.0)))


def read_split_record(path: Path) -> dict:
    """split.json을 읽는다 — 손상 파일(저장 중 세션 끊김 등)은 traceback 대신 안내로 실패.

    ValueError가 JSONDecodeError(형식 손상)와 UnicodeDecodeError(바이트 손상)를 모두 덮는다.
    """
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        raise SystemExit(
            f"{path}를 읽을 수 없음({e.__class__.__name__}) — 저장 중 끊겨 손상된 것일 수 "
            "있음. 파일을 치우고 다시 시도할 것"
        ) from e
    if not isinstance(record, dict):  # null·[] 등 합법 JSON이지만 분할 기록이 아닌 내용
        raise SystemExit(
            f"{path}가 분할 기록 형식(dict)이 아님({type(record).__name__}) — "
            "파일을 치우고 다시 시도할 것"
        )
    return record


def write_split_record(split_path: Path, split_record: dict) -> None:
    """분할 기록(split.json)을 쓴다 — 내용이 다른 기존 파일은 덮어쓰지 않는다.

    split.json은 그 실험의 유일한 분할 기록일 수 있다(체크포인트를 다른 곳에 보관한
    폴더 등). 내용이 같으면 자기 잔재나 같은 계보이므로 그대로 다시 쓴다 — 실패한
    fork 재시도가 직전 시도의 잔재에 막히지 않는다.
    쓰기는 save_checkpoint처럼 임시 파일 + 원자적 교체 — 도중에 끊겨도 손상본이 안 남는다.
    """
    if split_path.exists():
        old = read_split_record(split_path)
        if old != split_record:
            raise SystemExit(
                f"{split_path}에 현재 분할과 다른 기록(seed {old.get('seed')})이 있음 — "
                "다른 실험의 유일한 분할 기록일 수 있어 덮어쓰지 않음. "
                "파일을 치우거나 다른 --out을 지정할 것"
            )
    tmp = split_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(split_record, ensure_ascii=False, indent=2), encoding="utf-8")
    atomic_replace(tmp, split_path)  # 백신·동기화가 파일을 잡고 있어도 재시도


def make_loader(samples, train: bool, args) -> DataLoader:
    ds = WeldingImageDataset(samples, train=train, imgsz=args.imgsz,
                             augment=args.augment, draft=args.draft)
    if args.max_images and len(ds) > args.max_images:
        rng = random.Random(args.seed)
        ds = Subset(ds, rng.sample(range(len(ds)), args.max_images))
    use_cuda = args.device.startswith("cuda")
    return DataLoader(
        ds,
        batch_size=args.batch_size,
        shuffle=train,
        num_workers=args.workers,
        pin_memory=use_cuda,
        persistent_workers=args.workers > 0,
    )


def compute_pos_weight(labels: torch.Tensor) -> torch.Tensor:
    """클래스 불균형 보정 — 클래스별 음성/양성 비율 (AIR-02).

    이미지 단위 실측 비율은 결함 클래스 10.5~31.7 — clamp는 이 범위를 살리되
    극단값으로 손실이 튀는 것만 막는다. (차터의 "약 5:1"은 샘플 단위 Good:최소클래스 비율)
    양성이 없거나(비등장) 음성이 없는(카테고리 필터로 100% 양성) 클래스는 1.0 —
    0을 주면 그 클래스의 양성 손실항이 통째로 사라진다.
    """
    pos = labels.sum(0)
    neg = labels.shape[0] - pos
    ratio = neg / pos.clamp(min=1)
    return torch.where((pos > 0) & (neg > 0), ratio, torch.ones(NUM_CLASSES)).clamp(max=30.0)


@torch.no_grad()
def collect_probs(model, loader, device) -> tuple[torch.Tensor, torch.Tensor]:
    """검증셋 전체의 sigmoid 확률과 정답을 모은다."""
    model.eval()
    all_probs, all_targets = [], []
    for images, labels in loader:
        logits = unwrap_logits(model(images.to(device)))
        all_probs.append(logits.sigmoid().cpu())
        all_targets.append(labels)
    return torch.cat(all_probs), torch.cat(all_targets)


def main() -> None:
    args = parse_args()

    # --resume이면 모델·optimizer·실행 설정을 체크포인트에서 복원 (로더 생성 전에 확정)
    start_epoch, best_macro = 1, -1.0
    model, optimizer, checkpoint = None, None, None
    if args.resume:
        model, checkpoint = load_checkpoint(args.resume, device=args.device)
        if "optimizer_state" not in checkpoint:
            raise SystemExit(
                f"{args.resume}에 optimizer 상태가 없음(모델 가중치만 저장된 초기 버전) — "
                "학습 재개 불가. (이 저장소 train.py가 만든 체크포인트라면 predict.py 추론은 가능)"
            )
        check_not_rewinding(args.resume, args.out, checkpoint)
        explicit = {k for k in RUN_CONFIG_DEFAULTS if getattr(args, k) is not None}
        restore_run_config(args, checkpoint, explicit)  # imgsz·batch_size 포함 전 키 복원
        optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)
        optimizer.load_state_dict(checkpoint["optimizer_state"])
        # 복원된 args.lr을 확정 적용 — lr이 기록되지 않은 구버전 체크포인트에서 CLI --lr이
        # optimizer_state의 저장값에 조용히 밀리는 것 방지
        for group in optimizer.param_groups:
            group["lr"] = args.lr
        start_epoch = checkpoint["epoch"] + 1
        if checkpoint.get("metric_version", 1) == METRIC_VERSION:
            best_macro = checkpoint.get("best_macro", -1.0)
        else:
            # 다른 공식으로 기록된 best_macro는 현재 macro와 비교 불가 — 무표식 비교 대신
            # best 판정을 이번 실행에서 새로 시작한다 (기존 best.pt가 있으면
            # seed_best_from_folder가 별도로 중단시켜 덮어쓰기를 막는다)
            best_macro = -1.0
            print("안내: 다른 지표 공식의 체크포인트 — best 기준을 이번 실행에서 새로 판정")
        best_macro = seed_best_from_folder(args.out, args.resume, best_macro, args)
        if start_epoch > args.epochs:
            raise SystemExit(
                f"재개 시작 epoch({start_epoch})가 --epochs({args.epochs})보다 큼 — "
                f"이어서 학습하려면 --epochs를 {start_epoch} 이상으로 올릴 것"
            )
        print(f"재개: epoch {start_epoch}부터 (best macro {best_macro:.4f})")

    # 재개 청크마다 다른 난수열을 쓰도록 시작 epoch을 시드에 반영 — 같은 시드로 재시작하면
    # 셔플·증강이 처음 청크와 동일하게 반복된다. fresh run(start_epoch=1)은 기존과 동일.
    torch.manual_seed(args.seed + start_epoch - 1)

    if args.split_file:
        # 팀 공식 분할 — 모델 비교가 목적이면 이 경로를 쓴다. 데이터 분할은 이 파일이
        # 정하고, args.seed는 아래 torch.manual_seed(모델 초기화·셔플)에만 영향을 준다.
        train_samples, val_samples, test_samples = load_official_split(
            args.data_root, args.split_file
        )
        if args.categories:
            keep = set(args.categories.split(","))
            train_samples = [s for s in train_samples if s.category in keep]
            val_samples = [s for s in val_samples if s.category in keep]
            test_samples = [s for s in test_samples if s.category in keep]
    else:
        samples = load_manifest(args.data_root)
        if args.categories:
            keep = set(args.categories.split(","))
            samples = [s for s in samples if s.category in keep]
        train_samples, val_samples, test_samples = split_by_batch(samples, seed=args.seed)

    # 분할 지문(이미지 경로 수준)을 체크포인트와 대조 — split.json(배치명 수준)과 달리
    # 샘플당 이미지가 일부만 사라진 부분 유실도 잡고, 체크포인트만 새 환경에 옮겨
    # split.json이 없는 재개에서도 검증이 꺼지지 않는다 (BR-02).
    fingerprint = split_fingerprint(args.data_root, train_samples, val_samples, test_samples)
    fingerprint_checked = False
    if checkpoint is not None and checkpoint.get("split_fingerprint") is not None:
        if checkpoint["split_fingerprint"] != fingerprint:
            raise SystemExit(
                "재계산한 분할 지문이 체크포인트와 다름 — 데이터가 원래 실행과 달라짐"
                "(이미지 부분 유실 포함). 원본에서 재다운로드 후 다시 시도할 것 "
                "(그대로 진행하면 배치 누수·지표 왜곡)"
            )
        fingerprint_checked = True

    # 분할을 사람이 읽을 수 있는 파일로도 고정 — 세션 간 비교 가능성과 test셋 존재 보장 (NFR-04)
    args.out.mkdir(parents=True, exist_ok=True)
    split_record = {
        "seed": args.seed,
        "train": sorted({s.directory for s in train_samples}),
        "val": sorted({s.directory for s in val_samples}),
        "test": sorted({s.directory for s in test_samples}),
    }
    split_path = args.out / "split.json"
    if args.resume and not fingerprint_checked:
        # 지문이 없는 구버전 체크포인트 전용 폴백 — 원본 계보 폴더의 split.json과만 대조한다.
        # --out 폴더의 split.json은 다른 계보의 잔재일 수 있어 기준으로 쓰지 않는다.
        # (같은 폴더 재개는 원본 폴더가 곧 --out이라 손실 없음.
        #  지문이 검증됐으면 분할 동일성은 이미 이미지 수준에서 확인된 것이라 생략)
        reference = args.resume.parent / "split.json"
        if not reference.exists():
            # 경고 후 진행하면 BR-02(배치 누수) 검증이 0개인 유일한 경로가 된다 — 거부.
            # 지문 없는 체크포인트는 전부 재생성 가능한 초기 스모크 산출물뿐이다.
            raise SystemExit(
                "분할 지문도 원본 폴더의 split.json도 없어 분할 검증 불가 — 배치 누수(BR-02) "
                "위험이 있어 재개를 거부함. 원본 실행 폴더의 split.json을 체크포인트 옆에 "
                "두거나 새로 학습할 것"
            )
        if read_split_record(reference) != split_record:
            raise SystemExit(
                f"재계산한 분할이 {reference}의 저장본과 다름 — "
                "데이터 폴더가 바뀌었는지 확인할 것 (그대로 진행하면 배치 누수)"
            )
    # 검증을 통과한 현재 분할을 기록 — 갈라서 재개한 새 폴더에도 남긴다.
    # (내용이 다른 기존 split.json은 다른 실험의 기록일 수 있어 덮어쓰지 않고 중단)
    write_split_record(split_path, split_record)

    train_loader = make_loader(train_samples, train=True, args=args)
    val_loader = make_loader(val_samples, train=False, args=args)

    # val 손상 이미지는 epoch 끝 검증에서 터지면 GPU 한 epoch을 통째로 날린다(재시도마다
    # 반복) — 학습 전에 구조 검사로 초 단위 실패시킨다 (전체 val 기준 수 초)
    verify_images(val_loader.dataset)

    # 라벨 통계는 이미지 디코딩 없이 계산한다 (전체 데이터에서 수 분 절약)
    train_labels = collect_labels(train_loader.dataset)
    val_labels = collect_labels(val_loader.dataset)
    print(f"train 이미지 {len(train_labels)} (복합 라벨 {int((train_labels.sum(1) > 1).sum())}장)")
    print(f"val   이미지 {len(val_labels)} (복합 라벨 {int((val_labels.sum(1) > 1).sum())}장)")
    # val에 양성이 없는 클래스는 macro에서 무결(1.0)로 집계된다(metrics.multilabel_f1) —
    # 전체 실행에서 이런 클래스가 생기면(배치 3개 미만 카테고리 등) macro가 부풀므로 표면화
    absent = [name for i, name in enumerate(CLASSES) if val_labels[:, i].sum() == 0]
    if absent:
        print(f"주의: val에 양성이 없는 클래스 {absent} — macro F1에 무결(1.0)로 집계됨")

    if model is None:
        model = create_model(pretrained=True, model_size=args.model_size)
        model.to(args.device)
        optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)

    pos_weight = compute_pos_weight(train_labels).to(args.device)
    if args.loss == "bce":
        print(f"손실함수: bce, pos_weight: {[round(w, 1) for w in pos_weight.tolist()]}")
    else:
        # focal은 pos_weight를 안 쓴다(gamma가 불균형 보정 대체, losses.py) — 찍으면
        # 비교 실험 로그를 읽는 사람이 가중치가 적용된 걸로 오독한다
        print(f"손실함수: {args.loss} (pos_weight 미사용 — gamma가 불균형 보정을 대신함)")
    criterion = make_criterion(args.loss, pos_weight)

    use_amp = args.device.startswith("cuda")
    scaler = torch.amp.GradScaler(enabled=use_amp)
    # CPU에서 저장한 체크포인트는 scaler_state가 빈 dict(비활성 scaler) — 활성 scaler에
    # 빈 dict를 로드하면 RuntimeError가 나므로 truthy일 때만 복원한다 (CPU→GPU 재개 지원)
    if checkpoint is not None and checkpoint.get("scaler_state"):
        scaler.load_state_dict(checkpoint["scaler_state"])

    best_scores, best_map_scores = None, None
    best_view_scores, best_view_map_scores = None, None
    for epoch in range(start_epoch, args.epochs + 1):
        model.train()
        # GPU 텐서로 누적하고 epoch 끝에 한 번만 .item() — 배치마다 GPU-CPU 동기화 방지
        total_loss = torch.zeros((), device=args.device)
        for images, labels in train_loader:
            optimizer.zero_grad()
            with torch.amp.autocast("cuda", enabled=use_amp):
                logits = model(images.to(args.device, non_blocking=True))
                loss = criterion(logits, labels.to(args.device, non_blocking=True))
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)  # 클리핑 전 스케일 복원 (AMP 표준 절차)
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=10.0)
            scaler.step(optimizer)
            scaler.update()
            total_loss += loss.detach() * images.shape[0]
        train_loss = total_loss.item() / len(train_loader.dataset)

        probs, targets = collect_probs(model, val_loader, args.device)
        at_default = multilabel_f1(probs, targets, threshold=DEFAULT_THRESHOLD)
        best_thr, at_best = sweep_threshold(probs, targets)
        macro = at_best["f1/macro"]
        # mAP는 임계값 무관(순위 기반) — 다른 조원의 실험(mAP 기준)과 비교하기 위해
        # 같은 epoch의 확률로 F1과 나란히 기록한다. 이미 모은 probs/targets로만 계산하므로
        # 순전파를 다시 돌리지 않는다.
        map_scores = multilabel_map(probs, targets)
        # 뷰 결합(샘플 5장 평균) — B-6 보조 지표. 여전히 이미지 1장이 기본 평가 단위다.
        groups = sample_groups(val_loader.dataset)
        view_probs, view_targets = combine_views(probs, targets, groups)
        view_at_best = multilabel_f1(view_probs, view_targets, threshold=best_thr)
        view_map_scores = multilabel_map(view_probs, view_targets)
        print(
            f"epoch {epoch}/{args.epochs}  loss {train_loss:.4f}"
            f"  val F1 macro {macro:.4f} (임계값 {best_thr:.2f})"
            f" / {at_default['f1/macro']:.4f} (@{DEFAULT_THRESHOLD})"
            f"  mAP {map_scores['map']:.4f}"
            f"  뷰결합 macro {view_at_best['f1/macro']:.4f} / mAP {view_map_scores['map']:.4f}"
        )

        is_best = macro > best_macro
        best_macro = max(best_macro, macro)
        meta = {
            "epoch": epoch,
            "threshold": best_thr,
            "f1_macro": macro,
            "best_macro": best_macro,
            "map": map_scores["map"],
            "view_macro": view_at_best["f1/macro"],
            "view_map": view_map_scores["map"],
            "metric_version": METRIC_VERSION,  # macro 비교 가능성 표식 (재개·best 시딩 시 대조)
            "split_fingerprint": fingerprint,
            # 실행 설정(imgsz·batch_size 포함)은 RUN_CONFIG_DEFAULTS에서 자동 생성 — 손으로
            # 나열하면 키를 추가할 때 여기서 빠져 이후 모든 재개가 "구버전" 취급으로 막힌다
            **{key: getattr(args, key) for key in RUN_CONFIG_DEFAULTS},
        }
        save_checkpoint(args.out / "last.pt", model, optimizer, scaler, meta)
        if is_best:
            save_checkpoint(args.out / "best.pt", model, optimizer, scaler, meta)
            best_scores = at_best
            best_map_scores = map_scores
            best_view_scores = view_at_best
            best_view_map_scores = view_map_scores

    print(f"\n완료. best val F1 macro = {best_macro:.4f}, 저장 위치: {args.out}")
    if best_scores is None:
        print("이번 실행에서 best.pt 갱신 없음 — 재개 전 기록이 더 좋음 (원본 폴더 best.pt 사용)")
    else:
        print("클래스별 F1 (best.pt 기준, 해당 epoch의 최적 임계값 적용):")
        for name in CLASSES:
            print(f"  {name}: {best_scores[f'f1/{name}']:.4f}")
        print(f"클래스별 AP (임계값 무관), macro mAP = {best_map_scores['map']:.4f}:")
        for name in CLASSES:
            print(f"  {name}: {best_map_scores[f'ap/{name}']:.4f}")
        print(
            f"뷰 결합(샘플 단위 평균, 보조 지표 B-6) — macro F1 {best_view_scores['f1/macro']:.4f}"
            f" · mAP {best_view_map_scores['map']:.4f}"
        )


if __name__ == "__main__":
    main()
