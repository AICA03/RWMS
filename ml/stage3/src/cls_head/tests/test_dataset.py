import csv
import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from dataset import WeldingImageDataset, load_manifest, split_by_batch
from labels import CLASSES, NUM_CLASSES


@pytest.fixture
def fake_root(tmp_path: Path) -> Path:
    """실데이터 구조를 흉내낸 미니 데이터셋.

    배치 6개(Good 3, Porosity 2, 복합 1), 배치당 샘플 2개, 샘플당 이미지 2장.
    이미지 없는 샘플 1개 포함(제외 동작 확인용).
    """
    rows = []
    batches = [
        ("Good", "good_1"),
        ("Good", "good_2"),
        ("Good", "good_3"),
        ("Porosity", "poro_1"),
        ("Porosity", "poro_2"),
        ("Porosity_w_Excessive_Penetration", "combo_1"),
    ]
    for category, directory in batches:
        for i in range(2):
            sample_id = f"{directory}-s{i}"
            subdirs = f"{directory}/{sample_id}"
            rows.append({"CATEGORY": category, "DIRECTORY": directory, "SUBDIRS": subdirs})
            images_dir = tmp_path / subdirs / "images"
            images_dir.mkdir(parents=True)
            for j in range(2):
                Image.new("RGB", (40, 20), color=(j * 100, 50, 50)).save(
                    images_dir / f"img_{j}.jpg"
                )
    # 이미지 없는 샘플 1개 추가
    rows.append({"CATEGORY": "Good", "DIRECTORY": "good_1", "SUBDIRS": "good_1/empty-s"})
    (tmp_path / "good_1" / "empty-s").mkdir(parents=True)

    with open(tmp_path / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["CATEGORY", "DIRECTORY", "SUBDIRS"])
        writer.writeheader()
        writer.writerows(rows)
    return tmp_path


def test_manifest_로드_이미지_없는_샘플은_제외(fake_root):
    samples = load_manifest(fake_root)
    assert len(samples) == 12  # 13행 중 이미지 없는 1개 제외
    assert all(len(s.image_paths) == 2 for s in samples)


def test_배치_단위_분할_교집합_없음(fake_root):
    samples = load_manifest(fake_root)
    train, val, test = split_by_batch(samples, seed=0)
    train_dirs = {s.directory for s in train}
    val_dirs = {s.directory for s in val}
    test_dirs = {s.directory for s in test}
    assert not (train_dirs & val_dirs)
    assert not (train_dirs & test_dirs)
    assert not (val_dirs & test_dirs)
    # 샘플이 사라지지 않음
    assert len(train) + len(val) + len(test) == len(samples)


def test_같은_배치의_샘플은_같은_집합에(fake_root):
    samples = load_manifest(fake_root)
    train, val, test = split_by_batch(samples, seed=0)
    for group in (train, val, test):
        for s in group:
            # 이 배치의 다른 샘플이 다른 집합에 없어야 함 (교집합 검증과 동치지만 명시적으로)
            others = [g for g in (train, val, test) if g is not group]
            for other in others:
                assert s.directory not in {o.directory for o in other}


def test_같은_seed는_같은_분할(fake_root):
    samples = load_manifest(fake_root)
    a = split_by_batch(samples, seed=42)
    b = split_by_batch(samples, seed=42)
    for ga, gb in zip(a, b):
        assert [s.directory for s in ga] == [s.directory for s in gb]


def test_카테고리를_빼도_남은_카테고리_분할은_불변(fake_root):
    # 스모크(일부 카테고리)와 본 학습(전체)의 val/test가 어긋나면 세션 간 비교 불가 (리뷰 8번)
    samples = load_manifest(fake_root)
    full = split_by_batch(samples, seed=0)
    only_good = split_by_batch([s for s in samples if s.category == "Good"], seed=0)

    def good_dirs(groups):
        return [sorted({s.directory for s in g if s.category == "Good"}) for g in groups]

    assert good_dirs(full) == good_dirs(only_good)


def test_배치_3개_미만_카테고리만_고르면_빈_val로_즉시_에러(fake_root):
    # 스모크에서 소수 배치 카테고리만 고르면 val이 비어 epoch 1 검증에서야 죽는 문제 (리뷰 9번)
    import pytest as _pytest

    samples = load_manifest(fake_root)
    only_poro = [s for s in samples if s.category == "Porosity"]  # 배치 2개 → val 배정 0
    with _pytest.raises(ValueError):
        split_by_batch(only_poro, seed=0)


def test_이미지_누락이_허용치_초과면_에러(fake_root):
    import shutil

    import pytest as _pytest

    # 배치 하나의 이미지 폴더 2개를 통째로 비워 누락 3개(빈샘플1+삭제2)로 만든다
    for sub in ["poro_1/poro_1-s0", "poro_1/poro_1-s1"]:
        shutil.rmtree(fake_root / sub / "images")
    with _pytest.raises(FileNotFoundError):
        load_manifest(fake_root, max_missing=2)
    # 허용치를 올리면 통과
    assert len(load_manifest(fake_root, max_missing=3)) == 10


def test_Dataset은_이미지_1장이_1샘플이고_라벨_상속(fake_root):
    samples = load_manifest(fake_root)
    ds = WeldingImageDataset(samples, train=False, imgsz=64)
    assert len(ds) == 24  # 샘플 12 × 이미지 2
    image, label = ds[0]
    assert image.shape == (3, 64, 64)
    assert label.shape == (NUM_CLASSES,)


def test_복합_배치의_이미지는_두_자리_1(fake_root):
    samples = load_manifest(fake_root)
    combo = [s for s in samples if s.directory == "combo_1"]
    ds = WeldingImageDataset(combo, train=False, imgsz=64)
    _, label = ds[0]
    assert label.sum().item() == 2.0
    assert label[CLASSES.index("Porosity")].item() == 1.0
    assert label[CLASSES.index("Excessive_Penetration")].item() == 1.0


def test_학습_transform도_같은_shape(fake_root):
    samples = load_manifest(fake_root)
    ds = WeldingImageDataset(samples, train=True, imgsz=64)
    image, _ = ds[0]
    assert image.shape == (3, 64, 64)
    assert 0.0 <= image.min().item() and image.max().item() <= 1.0


def test_train은_손상_이미지를_대체하고_매번_로그(fake_root, capsys):
    samples = load_manifest(fake_root)
    ds = WeldingImageDataset(samples, train=True, imgsz=64)
    path, _ = ds.items[0]
    path.write_bytes(b"not a jpeg")
    image, _ = ds[0]  # 이웃 항목으로 대체되어 학습은 계속
    assert image.shape == (3, 64, 64)
    # warnings.warn은 프로세스당 1회만 출력(중복 필터)돼 30 epoch 반복 대체가 안 보인다 —
    # stderr print는 매 발생 찍힌다
    ds[0]
    err = capsys.readouterr().err
    assert err.count("손상 이미지 대체") == 2


def test_val은_손상_이미지에서_대체_없이_즉시_실패(fake_root):
    # val에서 대체하면 이웃이 이중 집계된 F1·임계값이 체크포인트에 박힌다 — 즉시 실패가 맞다
    samples = load_manifest(fake_root)
    ds = WeldingImageDataset(samples, train=False, imgsz=64)
    path, _ = ds.items[0]
    path.write_bytes(b"not a jpeg")
    with pytest.raises(RuntimeError):
        ds[0]


def test_대소문자_혼합_파일명도_OS_무관하게_같은_순서(fake_root):
    # Path 비교는 Windows에서만 대소문자를 무시한다 — 문자열 키 정렬이 아니면
    # 혼합 대소문자 파일명에서 --max-images 표본이 OS마다 달라진다 (NFR-04)
    from PIL import Image as PILImage

    images_dir = fake_root / "good_1" / "good_1-s0" / "images"
    PILImage.new("RGB", (40, 20)).save(images_dir / "B.jpg")
    PILImage.new("RGB", (40, 20)).save(images_dir / "a.JPG")  # .JPG도 수집돼야 함
    samples = load_manifest(fake_root)
    target = next(s for s in samples if "good_1-s0" in str(s.image_paths[0]))
    names = [p.name for p in target.image_paths]
    assert "a.JPG" in names  # 확장자 대소문자 무관 수집
    # 서수(ordinal) 정렬: 'B'(66) < 'a'(97) — Windows·Linux 동일 순서
    assert names.index("B.jpg") < names.index("a.JPG")


def test_verify_images_손상_이미지를_학습_전에_잡는다(fake_root):
    from dataset import verify_images

    samples = load_manifest(fake_root)
    ds = WeldingImageDataset(samples, train=False, imgsz=64)
    verify_images(ds)  # 정상 데이터는 통과
    path, _ = ds.items[3]
    path.write_bytes(b"not a jpeg")
    with pytest.raises(RuntimeError):  # 학습(epoch 소모) 전에 초 단위로 실패해야 한다
        verify_images(ds)


def _manifest_sha256(root: Path) -> str:
    h = hashlib.sha256()
    with open(root / "manifest.csv", "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_split_file(root: Path, name: str, train, val, test) -> Path:
    record = {
        "manifest_sha256": _manifest_sha256(root),
        "splits": {"train": train, "val": val, "test": test},
    }
    path = root / name
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


def test_load_official_split_배치명대로_나눈다(fake_root):
    from dataset import load_official_split

    path = _write_split_file(
        fake_root,
        "split.json",
        train=["good_1", "good_2", "poro_1"],
        val=["good_3"],
        test=["poro_2", "combo_1"],
    )
    train, val, test = load_official_split(fake_root, path)
    assert {s.directory for s in train} == {"good_1", "good_2", "poro_1"}
    assert {s.directory for s in val} == {"good_3"}
    assert {s.directory for s in test} == {"poro_2", "combo_1"}
    # 원본 샘플 수 보존 확인 — 배치당 샘플 2개
    assert len(train) == 6
    assert len(val) == 2
    assert len(test) == 4


def test_load_official_split_manifest_해시_다르면_에러(fake_root):
    from dataset import load_official_split

    record = {
        "manifest_sha256": "0" * 64,  # 일부러 틀린 해시
        "splits": {"train": ["good_1"], "val": ["good_2"], "test": ["good_3"]},
    }
    path = fake_root / "bad_split.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest_sha256"):
        load_official_split(fake_root, path)


def test_sample_groups_같은_샘플의_이미지끼리_묶인다(fake_root):
    from dataset import sample_groups

    samples = load_manifest(fake_root)
    ds = WeldingImageDataset(samples, train=False, imgsz=64)
    groups = sample_groups(ds)
    assert len(groups) == len(ds)
    # 샘플당 이미지 2장 — 앞 두 항목은 같은 그룹, 그 다음은 다른 그룹이어야 함
    assert groups[0] == groups[1]
    assert groups[1] != groups[2]


def test_sample_groups_Subset에서도_원래_그룹을_따라간다(fake_root):
    from torch.utils.data import Subset

    from dataset import sample_groups

    samples = load_manifest(fake_root)
    ds = WeldingImageDataset(samples, train=False, imgsz=64)
    full_groups = sample_groups(ds)
    sub = Subset(ds, [3, 0, 1])
    assert sample_groups(sub) == [full_groups[3], full_groups[0], full_groups[1]]


def test_분할_지문은_이미지_부분_유실을_잡는다(fake_root):
    from dataset import split_fingerprint

    samples = load_manifest(fake_root)
    groups = split_by_batch(samples, seed=0)
    fp1 = split_fingerprint(fake_root, *groups)
    assert fp1 == split_fingerprint(fake_root, *split_by_batch(samples, seed=0))  # 결정적

    # 샘플의 이미지 2장 중 1장만 삭제 — 빈 샘플이 없어 load_manifest 누락 가드는 그대로
    # 통과하지만, 이미지 수준 지문은 달라져야 한다 (배치명만 보는 split.json은 못 잡음)
    samples[0].image_paths[0].unlink()
    samples2 = load_manifest(fake_root)
    fp2 = split_fingerprint(fake_root, *split_by_batch(samples2, seed=0))
    assert fp1 != fp2
