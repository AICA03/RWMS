"""Intel 용접 데이터셋 로딩 — manifest 파싱, 배치 단위 분할, PyTorch Dataset.

핵심 규칙 (BR-02, NFR-03): train/val/test 분할은 반드시 배치(DIRECTORY) 단위.
같은 배치는 용접 파라미터가 고정이라 샘플 단위로 나누면 누수가 생긴다.

폴더 구조:
    <root>/manifest.csv            샘플당 1행 (4,040행)
    <root>/<DIRECTORY>/<샘플ID>/images/*.jpg   샘플당 최대 5장
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path

import torch
from PIL import Image, UnidentifiedImageError
from torch.utils.data import Dataset, Subset
from torchvision import transforms

from labels import category_to_multihot

# 원본 데이터에 이미지 없는 샘플이 정확히 3개 있다 (데이터 분석서 실측).
# 그보다 많이 빠지면 다운로드/해제가 깨진 것이므로 조용히 넘어가지 않고 에러를 낸다.
EXPECTED_MISSING = 3

# 손상된 이미지를 만나면 다른 인덱스로 재시도한다 — 이 횟수를 넘기면 데이터셋 자체가
# 손상된 것으로 보고 에러를 낸다 (부분 다운로드가 몇 장 정도 깨뜨리는 것과 구분하기 위함).
MAX_CORRUPT_RETRIES = 5


@dataclass
class Sample:
    """manifest 1행 = 용접 샘플 1개."""

    category: str
    directory: str  # 배치 폴더명 (분할 단위)
    image_paths: list[Path] = field(default_factory=list)


def load_manifest(root: Path, max_missing: int = EXPECTED_MISSING) -> list[Sample]:
    """manifest.csv를 읽어 이미지 경로까지 붙인 샘플 목록을 만든다.

    이미지가 한 장도 없는 샘플은 제외하되, max_missing개를 넘게 빠지면
    데이터가 손상된 것으로 보고 에러를 낸다 (부분 다운로드로 조용히 학습되는 것 방지).
    """
    root = Path(root)
    samples = []
    missing = 0
    with open(root / "manifest.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            images_dir = root / row["SUBDIRS"] / "images"
            # glob("*.jpg")는 Windows에선 .JPG도 매칭하고 Linux(Colab)에선 안 한다 —
            # OS에 따라 분할 지문이 달라지지 않도록 확장자를 소문자 비교로 직접 거른다.
            # 정렬 키도 문자열로 고정한다: Path 비교는 Windows에서만 대소문자를 무시해
            # 혼합 대소문자 파일명이 있으면 OS마다 항목 순서(--max-images 표본)가 갈라진다.
            image_paths = (
                sorted(
                    (p for p in images_dir.glob("*") if p.suffix.lower() == ".jpg"),
                    key=lambda p: p.as_posix(),
                )
                if images_dir.is_dir()
                else []
            )
            if not image_paths:
                missing += 1
                continue
            samples.append(
                Sample(
                    category=row["CATEGORY"],
                    directory=row["DIRECTORY"],
                    image_paths=image_paths,
                )
            )
    if missing > max_missing:
        raise FileNotFoundError(
            f"이미지 없는 샘플이 {missing}개 (허용 {max_missing}개) — "
            f"다운로드/압축해제가 불완전한 것으로 보임: {root}"
        )
    if not samples:
        raise FileNotFoundError(f"이미지가 있는 샘플이 없음: {root}")
    return samples


def split_by_batch(
    samples: list[Sample],
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 0,
) -> tuple[list[Sample], list[Sample], list[Sample]]:
    """배치(DIRECTORY) 단위로 train/val/test를 나눈다.

    클래스 분포 유지를 위해 카테고리별로 배치를 모아 각각 비율대로 나눈다(stratified).
    난수를 카테고리별로 따로 시드하므로, 일부 카테고리만 골라 돌려도(스모크)
    나머지 카테고리의 분할 결과가 바뀌지 않는다 (NFR-04 재현성).
    """
    batches_by_category: dict[str, list[str]] = {}
    for s in samples:
        batches_by_category.setdefault(s.category, [])
        if s.directory not in batches_by_category[s.category]:
            batches_by_category[s.category].append(s.directory)

    train_dirs, val_dirs, test_dirs = set(), set(), set()
    for category in sorted(batches_by_category):
        dirs = sorted(batches_by_category[category])
        # 문자열 시드는 sha512 기반이라 실행 간·머신 간 결정적이다
        random.Random(f"{seed}:{category}").shuffle(dirs)
        n = len(dirs)
        n_val = max(1, round(n * val_ratio)) if n >= 3 else 0
        n_test = max(1, round(n * test_ratio)) if n >= 3 else 0
        val_dirs.update(dirs[:n_val])
        test_dirs.update(dirs[n_val : n_val + n_test])
        train_dirs.update(dirs[n_val + n_test :])

    # 누수 검증: 세 집합의 배치 교집합은 반드시 공집합 (BR-02).
    # 이 불변식이 이 함수가 존재하는 이유이므로 -O 최적화로 사라지는 bare assert가 아니라
    # 명시적으로 raise한다.
    if (train_dirs & val_dirs) or (train_dirs & test_dirs) or (val_dirs & test_dirs):
        raise AssertionError(
            "배치 분할 누수: train/val/test 사이에 겹치는 배치가 있음 (BR-02 위반) — "
            "split_by_batch 로직 버그로 의심됨"
        )

    def pick(dirs: set[str]) -> list[Sample]:
        picked = [s for s in samples if s.directory in dirs]
        if not picked:
            raise ValueError(
                f"분할 결과가 비어 있음(배치 {len(dirs)}개 중 0개 매칭) — "
                "카테고리 필터 조합이 배치 3개 미만인 클래스만 남긴 것으로 의심됨"
            )
        return picked

    return pick(train_dirs), pick(val_dirs), pick(test_dirs)


def manifest_sha256(root: Path) -> str:
    """manifest.csv 원본 바이트의 sha256 — 팀 공식 분할 파일의 데이터 동일성 검증에 쓴다."""
    h = hashlib.sha256()
    with open(Path(root) / "manifest.csv", "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_official_split(
    root: Path, split_path: Path
) -> tuple[list[Sample], list[Sample], list[Sample]]:
    """팀 공식 분할 파일(예: splits/v2_661717_s42.json)로 train/val/test를 나눈다.

    모델은 각자 달라도(백본·전처리 등) 비교하려면 데이터 분할은 반드시 같아야 한다 —
    이 함수는 그 분할을 그대로 따른다(자체 `split_by_batch`로 다시 나누지 않는다).
    manifest_sha256이 다르면 분할이 생성된 데이터와 로컬 데이터가 다르다는 뜻이므로
    조용히 진행하는 대신 즉시 실패한다.
    """
    root = Path(root)
    record = json.loads(Path(split_path).read_text(encoding="utf-8"))
    local_hash = manifest_sha256(root)
    if local_hash != record["manifest_sha256"]:
        raise ValueError(
            f"{split_path}의 manifest_sha256({record['manifest_sha256'][:16]}...)이 "
            f"로컬 데이터({local_hash[:16]}...)와 다름 — 이 분할을 신뢰할 수 없음. "
            "같은 Intel 데이터셋 사본인지 확인할 것"
        )
    samples = load_manifest(root)
    by_dir: dict[str, list[Sample]] = {}
    for s in samples:
        by_dir.setdefault(s.directory, []).append(s)

    def pick(names: list[str]) -> list[Sample]:
        return [s for name in names for s in by_dir.get(name, [])]

    splits = record["splits"]
    return pick(splits["train"]), pick(splits["val"]), pick(splits["test"])


def split_fingerprint(
    root: Path, train: list[Sample], val: list[Sample], test: list[Sample]
) -> str:
    """분할의 이미지 경로 수준 지문(sha256) — 체크포인트에 저장해 재개 시 비교한다.

    split.json은 배치 폴더명만 기록하므로 샘플당 이미지가 일부만 사라지는
    부분 유실(재다운로드 실패 등)은 잡지 못한다 — 지문은 이미지 파일 목록까지 본다.
    경로는 root 기준 상대경로라 로컬·Colab 등 머신이 달라도 같은 데이터면 같은 값이다.
    """
    root = Path(root)
    h = hashlib.sha256()
    for tag, group in (("train", train), ("val", val), ("test", test)):
        rels = sorted(p.relative_to(root).as_posix() for s in group for p in s.image_paths)
        for rel in rels:
            h.update(f"{tag}|{rel}\n".encode())
    return h.hexdigest()


# 전처리 정체성 버전 — 체크포인트에 기록되고 로드 시 검증된다 (model_io.load_checkpoint).
# 계약 범위는 "JPEG 바이트 → 모델 입력 텐서" 전 구간이다: load_image의 draft 축소 디코딩,
# build_transforms의 eval 변환(Resize 정사각 눌러넣기·ToTensor 스케일, 정규화는 현재 없음).
# 이 구간의 무엇이든 바꾸면(예: Normalize 추가, draft 제거) 이 값도 바꿔야 하고
# (예: 'stretch-v2'), 그러면 옛 체크포인트 로드가 거부된다 — 전처리가 어긋난 채
# 조용히 돌아가는 것보다 낫다(의도된 동작). 값과 체크포인트 키 이름('resize')은
# 기존 체크포인트 호환을 위해 유지한다.
# 3단계(태스크 비교)용 사본 — 증강과 draft 축소 디코딩을 껐다.
# 비교 대상 C(exp-0013, ultralytics 기본형)가 증강 없이 전체 디코딩으로 학습했기 때문이다.
# 전처리가 달라졌으므로 값을 바꾼다. 구버전 체크포인트 로드는 의도대로 거부된다.
PREPROCESS_VERSION = "stretch-stage3"


def build_transforms(train: bool, imgsz: int = 224, augment: bool = True) -> transforms.Compose:
    """전처리 파이프라인. 증강(조도·각도)은 학습셋에만 건다 (BR-03).

    Resize((imgsz, imgsz))는 2000×900을 정사각형으로 눌러 넣는 방식이다(의도적 선택):
    비드가 프레임을 대각선으로 가로질러 center-crop은 비드 끝을 잘라먹는다.
    추론도 반드시 같은 방식을 써야 하므로 체크포인트에 resize 방식을 기록한다.
    """
    if train and augment:
        return transforms.Compose(
            [
                transforms.Resize((imgsz, imgsz)),
                transforms.ColorJitter(brightness=0.4, contrast=0.3),  # 조도 변화
                transforms.RandomRotation(10),  # 촬영 각도 변화
                transforms.RandomHorizontalFlip(),
                transforms.ToTensor(),  # 0~1 스케일 (ultralytics classify와 동일, 별도 정규화 없음)
            ]
        )
    return transforms.Compose([transforms.Resize((imgsz, imgsz)), transforms.ToTensor()])


def load_image(path: Path, imgsz: int, draft: bool = False) -> Image.Image:
    """JPEG를 학습·추론 공통 방식으로 디코딩한다 — draft 축소 디코딩 포함.

    draft는 원본(2000×900) 대신 요청 크기 "이상"의 근사 크기로 줄여 디코딩해
    CPU 병목을 4~5배 줄인다. 최종 크기는 transform의 Resize가 맞춘다.
    학습과 추론이 반드시 같은 디코딩을 써야 임계값 캘리브레이션이 어긋나지 않는다 —
    이 함수(draft 포함)를 바꾸면 PREPROCESS_VERSION 값을 함께 바꿀 것 (로드 시 검증됨).
    """
    with Image.open(path) as image:
        if draft:
            image.draft("RGB", (imgsz, imgsz))
        return image.convert("RGB")  # convert가 새 인메모리 이미지를 만들어 핸들과 분리됨


class WeldingImageDataset(Dataset):
    """이미지 1장 = 학습샘플 1개. 라벨은 소속 샘플의 multi-hot을 상속.

    transform은 (train, imgsz)로부터 내부 생성한다 — 호출자가 transform과 imgsz를
    따로 넘기면 draft 디코딩 크기와 Resize 목표가 어긋나도 눈치챌 수 없기 때문.
    """

    def __init__(self, samples: list[Sample], train: bool, imgsz: int = 224,
                 augment: bool = True, draft: bool = False):
        # augment 기본값은 원본(항상 증강)을 유지한다 — 인자를 안 넘기는 호출자의 동작을 바꾸지 않기 위함.
        # draft 기본값만 False다. PREPROCESS_VERSION 이 'stretch-stage3'(draft 없음)이므로
        # predict.py 처럼 인자를 안 넘기는 추론 경로가 학습과 같은 디코딩을 쓰게 하려면 여기가 False여야 한다.
        self.transform = build_transforms(train=train, imgsz=imgsz, augment=augment)
        self.train = train
        self.imgsz = imgsz
        self.augment = augment
        self.draft = draft
        self.items: list[tuple[Path, torch.Tensor]] = []
        # 항목 i가 나온 샘플의 위치(samples 안 인덱스) — 뷰 결합(같은 샘플 이미지 평균, B-6
        # 보조 지표)이 이미지를 다시 묶을 때 쓴다. sample_groups()로 꺼낸다.
        self.sample_index: list[int] = []
        for i, s in enumerate(samples):
            label = category_to_multihot(s.category)
            for path in s.image_paths:
                self.items.append((path, label))
                self.sample_index.append(i)

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        # 손상된 JPEG 처리는 train/val이 다르다:
        # - train: 한 장 때문에 수 시간 학습을 죽이지 않도록 이웃 항목으로 대체 (근사 —
        #   대체 항목이 이중 집계되고, Subset 안에서는 표본 밖 이미지가 섞일 수 있음)
        # - val/test: 대체하면 F1·임계값이 왜곡된 채 체크포인트에 박히므로 즉시 실패시킨다
        for attempt in range(MAX_CORRUPT_RETRIES):
            path, label = self.items[(idx + attempt) % len(self.items)]
            try:
                image = load_image(path, self.imgsz, self.draft)
            except (OSError, UnidentifiedImageError) as e:
                if not self.train:
                    raise RuntimeError(
                        f"검증/테스트 이미지 손상: {path} ({e}) — 지표가 왜곡되므로 "
                        "대체하지 않음. 데이터 재다운로드 필요"
                    ) from e
                # warnings.warn은 같은 메시지를 프로세스당 1회만 출력해(중복 필터)
                # epoch마다 반복되는 대체가 안 보인다 — 매 발생을 stderr로 찍는다.
                print(f"[train] 손상 이미지 대체: {path} ({e})", file=sys.stderr)
                continue
            return self.transform(image), label
        raise RuntimeError(
            f"연속 {MAX_CORRUPT_RETRIES}장의 이미지가 손상됨 (마지막: {path}) — "
            "데이터 재다운로드 필요"
        )


def dataset_items(dataset: Dataset) -> list[tuple[Path, torch.Tensor]]:
    """Dataset 또는 Subset(1단계)의 (경로, 라벨) 목록 — verify_images·collect_labels 공용.

    Subset 해체 가정(WeldingImageDataset 위 1단계)을 한 곳에 둔다 — 래퍼 구조가 바뀌면
    여기 하나만 고치면 된다.
    """
    if isinstance(dataset, Subset):
        return [dataset.dataset.items[i] for i in dataset.indices]
    return dataset.items


def sample_groups(dataset: Dataset) -> list[int]:
    """Dataset(또는 Subset)의 각 항목이 속한 샘플 번호 — metrics.combine_views(뷰 결합)에 쓴다.

    --max-images로 일부만 뽑으면 같은 샘플의 이미지 5장 중 일부만 남을 수 있다 —
    combine_views는 남은 것만으로 평균 내므로 틀리지 않지만, 뷰 개수가 줄어든다.
    """
    if isinstance(dataset, Subset):
        return [dataset.dataset.sample_index[i] for i in dataset.indices]
    return dataset.sample_index


def verify_images(dataset: Dataset) -> None:
    """val/test 이미지 무결성을 학습 전에 미리 검사한다 — 손상 발견 시 즉시 에러.

    val 손상 이미지는 epoch 끝 검증에서야 터지는데, 그 시점엔 GPU 학습 한 epoch이
    이미 끝났고 last.pt 저장 전이라 재시도마다 같은 epoch을 통째로 날린다.
    Image.verify()는 전체 디코딩 없이 파일 구조만 검사해 이미지당 밀리초 수준이므로
    학습 전에 초 단위로 실패시킬 수 있다. (전수 보장은 아니어서 __getitem__의
    즉시 실패가 최종 방어선으로 남는다)
    """
    bad = []
    for path, _ in dataset_items(dataset):
        try:
            with Image.open(path) as image:
                image.verify()
        except (OSError, UnidentifiedImageError) as e:
            bad.append(f"{path} ({e})")
    if bad:
        shown = "\n".join(bad[:10])
        raise RuntimeError(
            f"검증셋 손상 이미지 {len(bad)}장 — 학습 시작 전에 중단함. "
            f"데이터 재다운로드 필요:\n{shown}"
        )


def collect_labels(dataset: Dataset) -> torch.Tensor:
    """Dataset(또는 Subset)의 라벨만 (N, 11) 텐서로 모은다 — 이미지 디코딩 없이.

    라벨 통계(pos_weight, 복합 라벨 수)는 이걸로 계산해야 한다.
    DataLoader를 돌리면 통계 내자고 전체 이미지를 디코딩하게 된다.
    """
    return torch.stack([label for _, label in dataset_items(dataset)])
