"""이미지 채널 연결점 — 가중치 없이 배선을 확인한다.

실제 모델 대신 softmax 행을 돌려주는 가짜를 끼운다. 가중치 경로가 없으면 더미(HOLD)다.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services import ml_bridge
from app.services.judgement import GOOD

NAMES = {0: GOOD, 1: "Spatter", 2: "Porosity_w_Excessive_Penetration"}


class FakeModel:
    """`ml_bridge.Classifier` 와 같은 모양. 장마다 정해진 softmax 를 준다."""

    names = NAMES

    def __init__(self, rows):
        self.rows = rows
        self.seen: list[Path] = []

    def predict(self, paths):
        self.seen.extend(paths)
        return self.rows[: len(paths)]


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    monkeypatch.setattr(ml_bridge, "_classifier", None)
    monkeypatch.setattr(ml_bridge, "MODEL_WEIGHTS", None)
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.80)


def test_without_weights_returns_stub_hold():
    r = ml_bridge.classify_image(Path("a.jpg"))
    assert r.status == "HOLD" and r.is_stub and r.defects == []
    assert "모델" in (r.note or "")


def test_no_images_is_hold_even_with_model(monkeypatch):
    monkeypatch.setattr(ml_bridge, "_classifier", FakeModel([]))
    r = ml_bridge.classify_image(None)
    assert r.status == "HOLD" and not r.is_stub
    assert "이미지 없음" in (r.note or "")


def test_one_image_is_thresholded_without_averaging(monkeypatch):
    # 판정 단위는 사진 1장 (2026-09-29). 모델에 그 한 장만 넘기고 확률을 그대로 쓴다
    fake = FakeModel([[0.1, 0.85, 0.05]])
    monkeypatch.setattr(ml_bridge, "_classifier", fake)
    r = ml_bridge.classify_image(Path("only.jpg"))
    assert fake.seen == [Path("only.jpg")]
    assert r.status == "DEFECT" and not r.is_stub
    assert r.threshold == 0.80
    spatter = next(d for d in r.defects if d.defect_code == "C02")
    assert spatter.probability == pytest.approx(0.85)
    assert spatter.is_over_threshold
    assert r.image_score == pytest.approx(0.9)  # 1 − P(Good), 평균 없음
    assert len(r.defects) == 11


def test_threshold_setting_changes_verdict(monkeypatch):
    monkeypatch.setattr(ml_bridge, "_classifier", FakeModel([[0.5, 0.5, 0.0]]))
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.60)
    assert ml_bridge.classify_image(Path("a.jpg")).status == "NORMAL"
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.50)
    assert ml_bridge.classify_image(Path("a.jpg")).status == "DEFECT"


def test_composite_flags_two_codes(monkeypatch):
    monkeypatch.setattr(ml_bridge, "_classifier", FakeModel([[0.05, 0.0, 0.95]]))
    r = ml_bridge.classify_image(Path("a.jpg"))
    assert sorted(d.defect_code for d in r.defects if d.is_over_threshold) == ["C01", "C06"]


def test_field_crop_rule_matches_release_script():
    """derive_crop_n — 박스 폭 + 편측 50px · 4:3 · 세로 오프셋 −0.02bh (ml/field_dataset/prefill_boxes.py 와 같은 값, 11/4 결정)."""
    crop = ml_bridge.derive_crop_n([0.3, 0.3, 0.5, 0.5], 4032, 3024)
    # bw=bh=0.2 → cw=0.2+100/4032=0.2248, ch=0.2248×4032×0.75/3024=0.2248, 중심 (0.4, 0.396)
    assert crop == [0.2876, 0.2836, 0.2248, 0.2248]
    # 가장자리는 0~1 안으로 민다
    assert ml_bridge.derive_crop_n([0.0, 0.0, 0.2, 0.2], 4032, 3024)[:2] == [0.0, 0.0]
    assert ml_bridge.derive_crop_n([0.0, 0.0, 1.0, 1.0], 4032, 3024) == [0.0, 0.0, 1.0, 1.0]


def test_field_crop_and_stretch_geometry():
    from PIL import Image

    im = Image.new("RGB", (4032, 3024))
    crop = ml_bridge.crop_image(im, [0.2953, 0.2913, 0.2094, 0.2094])
    assert crop.size == (
        round(0.5047 * 4032) - round(0.2953 * 4032),
        round(0.5007 * 3024) - round(0.2913 * 3024),
    )
    sq = ml_bridge.stretch_square(crop)
    assert sq.size == (800, 800), "정사각 800 — ultralytics CenterCrop 이 무효가 되는 조건"


class _Tensor(list):
    def tolist(self):
        return list(self)


class _Probs:
    def __init__(self, row):
        self.data = _Tensor(row)


class _ClsResult:
    def __init__(self, row):
        self.probs = _Probs(row)


class FakeYoloCls:
    """ultralytics 분류 모델 흉내 — predict 에 들어온 이미지 크기를 기록한다."""

    def __init__(self, row):
        self.row, self.calls = row, []

    def predict(self, im, **kw):
        self.calls.append((im.size, kw))
        return [_ClsResult(self.row)]


class _Boxes:
    def __init__(self, xyxyn):
        self.xyxyn = _Tensor(xyxyn)


class _BBResult:
    def __init__(self, xyxyn):
        self.boxes = _Boxes(xyxyn)


class FakeYoloBB:
    def __init__(self, xyxyn):
        self.xyxyn, self.calls = xyxyn, []

    def predict(self, im, **kw):
        self.calls.append((im.size, kw))
        return [_BBResult(self.xyxyn)]


FIELD_NAMES = {
    0: "burnthrough",
    1: "crack",
    2: "good",
    3: "missing",
    4: "offweld",
    5: "overconvex",
    6: "overlap",
    7: "porosity",
}


def _field(cls, bb=None):
    """가중치 없이 FieldClassifier 를 만든다 — __init__ 이 ultralytics 를 올리므로 건너뛴다."""
    f = object.__new__(ml_bridge.FieldClassifier)
    f._device, f._cls, f._bb, f.names, f._rect = "cpu", cls, bb, FIELD_NAMES, None
    return f


def test_field_classifier_without_bbox_stretches_whole_photo(tmp_path):
    from PIL import Image

    p = tmp_path / "crop.jpg"
    Image.new("RGB", (1600, 1200), "gray").save(p)
    cls = FakeYoloCls([0.0, 0.0, 0.2, 0.0, 0.0, 0.0, 0.0, 0.8])
    row = _field(cls).predict([p])[0]
    assert row == pytest.approx([0.0, 0.0, 0.2, 0.0, 0.0, 0.0, 0.0, 0.8])
    ((size, kw),) = cls.calls
    assert size == (800, 800) and kw["imgsz"] == 800 and kw["verbose"] is False


def test_field_classifier_with_bbox_crops_center_box_then_stretches(tmp_path):
    from PIL import Image

    p = tmp_path / "orig.jpg"
    Image.new("RGB", (4032, 3024), "gray").save(p)
    # 중앙에 가까운 두 번째 박스가 뽑혀야 한다 (conf 와 무관, 중앙 우선)
    bb = FakeYoloBB([[0.0, 0.0, 0.1, 0.1], [0.3, 0.3, 0.5, 0.5]])
    cls = FakeYoloCls([0, 0, 1, 0, 0, 0, 0, 0])
    assert _field(cls, bb).predict([p])[0][2] == 1.0
    assert bb.calls[0][1]["imgsz"] == 480 and bb.calls[0][1]["conf"] == 0.01
    assert cls.calls[0][0] == (800, 800)


def test_field_classifier_no_box_is_hold(monkeypatch, tmp_path):
    from PIL import Image

    p = tmp_path / "orig.jpg"
    Image.new("RGB", (400, 300)).save(p)
    f = _field(FakeYoloCls([0] * 8), FakeYoloBB([]))
    assert f.predict([p]) == [None]
    monkeypatch.setattr(ml_bridge, "_classifier", f)
    r = ml_bridge.classify_image(p)
    assert r.status == "HOLD" and not r.is_stub and r.defects == []
    assert "바운딩 박스" in (r.note or "")


def test_field_probabilities_flow_into_c10_c11(monkeypatch, tmp_path):
    from PIL import Image

    p = tmp_path / "crop.jpg"
    Image.new("RGB", (800, 600)).save(p)
    monkeypatch.setattr(
        ml_bridge, "_classifier", _field(FakeYoloCls([0, 0, 0.05, 0.9, 0.05, 0, 0, 0]))
    )
    r = ml_bridge.classify_image(p)
    assert r.status == "DEFECT"
    assert [d.defect_code for d in r.defects if d.is_over_threshold] == ["C10"]
    assert next(d for d in r.defects if d.defect_code == "C11").probability == pytest.approx(0.05)
    assert r.image_score == pytest.approx(0.95)


def test_unknown_model_chain_is_rejected(monkeypatch):
    monkeypatch.setattr(ml_bridge, "MODEL_WEIGHTS", "x.pt")
    monkeypatch.setattr(ml_bridge, "MODEL_CHAIN", "nope")
    with pytest.raises(ValueError):
        ml_bridge._get_classifier()


def test_category_stub_fakes_probabilities_from_label(monkeypatch):
    """MODEL_STUB=category — 가중치 없이 정답 라벨에서 확률을 지어낸다 (시연용, 모델 결과 아님)."""
    monkeypatch.setattr(ml_bridge, "MODEL_STUB", "category")
    r = ml_bridge.classify_image(Path("a.jpg"), category_hint="Spatter")
    assert r.is_stub and r.status == "DEFECT"
    over = [d.defect_code for d in r.defects if d.is_over_threshold]
    assert over == ["C02"]
    assert "모델 결과 아님" in (r.note or "")
    again = ml_bridge.classify_image(Path("a.jpg"), category_hint="Spatter")
    assert [d.probability for d in again.defects] == [d.probability for d in r.defects], (
        "같은 샘플이면 같은 값"
    )
    good = ml_bridge.classify_image(Path("b.jpg"), category_hint="Good")
    assert good.status == "NORMAL"
    comp = ml_bridge.classify_image(Path("c.jpg"), category_hint="Porosity_w_Excessive_Penetration")
    assert sorted(d.defect_code for d in comp.defects if d.is_over_threshold) == ["C01", "C06"]


def test_weights_path_relative_to_repo_root():
    """상대 경로 가중치는 저장소 루트 기준 — 깃에 든 시연 가중치를 .env.example 값 그대로 쓴다 (11-02)."""
    from pathlib import Path

    from app.services import ml_bridge

    rel = "model/field_cls_demo_1030/field_cls_v2345_11n_800str_s2026_1030.pt"
    got = Path(ml_bridge._weights_path(rel))
    assert got.is_absolute() and got == ml_bridge._REPO_ROOT / rel
    assert (ml_bridge._REPO_ROOT / "backend" / "app").is_dir(), "루트 계산이 어긋남"
    assert ml_bridge._weights_path(None) is None
    absolute = str(Path.cwd() / "x.pt")
    assert ml_bridge._weights_path(absolute) == absolute


# ── rectS 1120 묶음 (11-03) — 4:3 비왜곡 직사각 입력, predict 금지 ──────────────


RECT_NAMES = {
    0: "burnthrough",
    1: "crack",
    2: "good",
    3: "missing",
    4: "offweld",
    5: "overconvex",
    6: "porosity",
}


class FakeRectNet:
    """infer_field_rect.classify 가 보는 모델: forward 가 (확률, 로짓) 튜플을 낸다. `logits` 를 주면 그 값(멀티라벨 시험용)."""

    def __init__(self, probs, logits=None):
        import torch

        self.probs, self.shapes = torch.tensor([probs]), []
        self.logits = torch.tensor([logits]) if logits is not None else self.probs.log()

    def eval(self):
        return self

    def to(self, device):
        return self

    def __call__(self, x):
        self.shapes.append(tuple(x.shape))
        return self.probs, self.logits


class FakeRectYolo:
    def __init__(self, probs, logits=None, names=RECT_NAMES):
        self.model, self.names, self.predict_calls = FakeRectNet(probs, logits), names, 0

    def predict(self, *a, **k):
        self.predict_calls += 1
        raise AssertionError("직사각 모델은 predict 를 쓰면 안 된다")


def test_field_input_square_default_and_rect():
    assert ml_bridge._field_input("800") is None
    assert ml_bridge._field_input("1493x1120") == (1493, 1120)
    with pytest.raises(ValueError):
        ml_bridge._field_input("960")  # 정사각은 800 고정


def test_rect_classifier_forwards_1493x1120_without_predict(tmp_path):
    from PIL import Image

    p = tmp_path / "crop.jpg"
    Image.new("RGB", (1600, 1200), "gray").save(p)
    yolo = FakeRectYolo([0.05, 0.05, 0.1, 0.0, 0.0, 0.0, 0.8])
    f = object.__new__(ml_bridge.FieldClassifier)
    f._device, f._cls, f._bb, f.names, f._rect = "cpu", yolo, None, RECT_NAMES, (1493, 1120)

    row = f.predict([p])[0]

    assert row == pytest.approx([0.05, 0.05, 0.1, 0.0, 0.0, 0.0, 0.8])
    assert yolo.model.shapes == [(1, 3, 1120, 1493)], "Resize((H, W)) → NCHW"
    assert yolo.predict_calls == 0


def test_seven_class_model_has_no_overlap_score(monkeypatch, tmp_path):
    from PIL import Image

    p = tmp_path / "crop.jpg"
    Image.new("RGB", (800, 600)).save(p)
    yolo = FakeRectYolo([0.0, 0.0, 0.1, 0.0, 0.0, 0.0, 0.9])
    f = object.__new__(ml_bridge.FieldClassifier)
    f._device, f._cls, f._bb, f.names, f._rect = "cpu", yolo, None, RECT_NAMES, (1493, 1120)
    monkeypatch.setattr(ml_bridge, "_classifier", f)

    r = ml_bridge.classify_image(p)

    assert r.status == "DEFECT"
    by_code = {d.defect_code: d.probability for d in r.defects}
    assert by_code["C01"] == pytest.approx(0.9)
    assert by_code["C04"] == 0.0, "오버랩 클래스가 없으면 0"


# ── 11-27 기준 모델 — 트랙 B 멀티라벨(5클래스 · 시그모이드), FIELD_OUTPUT=sigmoid ──────────

MULTI_NAMES = {0: "burnthrough", 1: "crack", 2: "good", 3: "overconvex", 4: "porosity"}


def test_multilabel_classifier_uses_sigmoid_of_logits_not_softmax(monkeypatch, tmp_path):
    """infer_field_multilabel.classify 와 같은 경로: (확률, 로짓) 중 로짓에 시그모이드 — softmax 열은 버린다.
    결함 점수 = 결함 라벨 최댓값(1−P(good) 아님) · 판정은 결함 점수 ≥ k."""
    import math

    from PIL import Image

    sig = lambda v: 1 / (1 + math.exp(-v))  # noqa: E731
    p = tmp_path / "crop.jpg"
    Image.new("RGB", (1600, 1200), "gray").save(p)
    logits = [-3.0, 0.5, 2.0, -4.0, -1.0]  # 크랙 0.62 · good 0.88 — softmax 였다면 good 이 압도
    yolo = FakeRectYolo([0.01, 0.1, 0.8, 0.01, 0.08], logits=logits, names=MULTI_NAMES)
    f = object.__new__(ml_bridge.FieldClassifier)
    f._device, f._cls, f._bb, f.names, f._rect, f._output = "cpu", yolo, None, MULTI_NAMES, (1493, 1120), "sigmoid"

    row = f.predict([p])[0]
    assert row == pytest.approx([sig(v) for v in logits], abs=1e-6)
    assert yolo.model.shapes == [(1, 3, 1120, 1493)] and yolo.predict_calls == 0

    monkeypatch.setattr(ml_bridge, "_classifier", f)
    monkeypatch.setattr(ml_bridge, "FIELD_OUTPUT", "sigmoid")
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.5)
    r = ml_bridge.classify_image(p)
    assert r.status == "DEFECT"
    assert r.image_score == pytest.approx(round(sig(0.5), 4)), "결함 점수 = 결함 라벨 최댓값(크랙), 1−P(good)=0.12 가 아니다"
    by_code = {d.defect_code: d.probability for d in r.defects}
    assert by_code["C09"] == pytest.approx(round(sig(0.5), 4))
    assert by_code["C10"] == 0.0 and by_code["C11"] == 0.0, "5클래스 — 작업 누락·편용접 자리는 0"
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLD", 0.8)
    assert ml_bridge.classify_image(p).status == "NORMAL"
    # 11-27 코드별 임계값: 크랙 0.62 는 C09 기준 0.19 를 넘어 결함 — 공통값 0.8 과 무관
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLDS", {"C08": 0.14, "C09": 0.19, "C05": 0.3, "C01": 0.3})
    r = ml_bridge.classify_image(p)
    assert r.status == "DEFECT" and r.threshold == 0.8
    assert [d.defect_code for d in r.defects if d.is_over_threshold] == ["C09"]
    monkeypatch.setattr(ml_bridge, "DISPLAY_THRESHOLDS", {"C09": 0.7})
    assert ml_bridge.classify_image(p).status == "NORMAL"


def test_display_thresholds_env_parsing():
    assert ml_bridge._parse_thresholds("") == {}
    assert ml_bridge._parse_thresholds("C08=0.14, c09=0.19,C05=0.3,C01=0.3") == {
        "C08": 0.14,
        "C09": 0.19,
        "C05": 0.3,
        "C01": 0.3,
    }
    with pytest.raises(ValueError):
        ml_bridge._parse_thresholds("C99=0.5")  # 모르는 코드
    with pytest.raises(ValueError):
        ml_bridge._parse_thresholds("C08=1.5")  # 0~1 밖


def test_multilabel_output_needs_rect_input_and_known_mode():
    with pytest.raises(ValueError):
        ml_bridge.FieldClassifier("nowhere.pt", "cpu", rect=None, output="sigmoid")  # 정사각 predict 경로는 불가
    with pytest.raises(ValueError):
        ml_bridge.FieldClassifier("nowhere.pt", "cpu", rect=(1493, 1120), output="argmax")
