import torch

from labels import NUM_CLASSES
from dataset import PREPROCESS_VERSION
from model_io import create_model, load_checkpoint, save_checkpoint


def test_체크포인트_저장_로드_왕복(tmp_path, make_meta):
    model = create_model(pretrained=False)  # yaml 빌드 — 다운로드 없음
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    scaler = torch.amp.GradScaler(enabled=False)
    path = tmp_path / "best.pt"
    save_checkpoint(path, model, optimizer, scaler, make_meta())

    loaded, checkpoint = load_checkpoint(path, device="cpu")
    # 가중치가 그대로 복원됨
    for (k1, v1), (k2, v2) in zip(model.state_dict().items(), loaded.state_dict().items()):
        assert k1 == k2
        assert torch.equal(v1, v2)
    assert checkpoint["threshold"] == 0.55
    assert checkpoint["epoch"] == 3
    assert checkpoint["resize"] == PREPROCESS_VERSION  # 3단계에서 값이 바뀐다 - 상수를 따른다
    assert checkpoint["loss"] == "bce"
    assert checkpoint["seed"] == 0
    assert checkpoint["lr"] == 1e-3
    assert checkpoint["batch_size"] == 32
    assert checkpoint["imgsz"] == 224
    assert len(checkpoint["classes"]) == NUM_CLASSES
    assert "optimizer_state" in checkpoint
    assert "scaler_state" in checkpoint


def test_모든_파라미터가_학습_가능():
    # 사전학습 로드 시 requires_grad=False로 오는 문제(리뷰 1번)의 회귀 방지.
    # pretrained=False 경로지만 create_model이 전 파라미터를 켜는 걸 보장한다.
    model = create_model(pretrained=False)
    assert all(p.requires_grad for p in model.parameters())


def test_출력은_10클래스(tmp_path):
    model = create_model(pretrained=False)
    model.eval()
    out = model(torch.randn(1, 3, 224, 224))
    logits = out[1] if isinstance(out, tuple) else out
    assert logits.shape == (1, NUM_CLASSES)


def test_클래스_순서가_다른_체크포인트는_로드_거부(tmp_path, make_meta):
    import pytest

    model = create_model(pretrained=False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    scaler = torch.amp.GradScaler(enabled=False)
    path = tmp_path / "old.pt"
    save_checkpoint(path, model, optimizer, scaler, make_meta())
    ckpt = torch.load(path, map_location="cpu", weights_only=True)
    ckpt["classes"] = list(reversed(ckpt["classes"]))  # 순서 뒤틀린 옛 체크포인트 흉내
    torch.save(ckpt, path)
    with pytest.raises(ValueError):
        load_checkpoint(path)


def test_unwrap_logits_튜플이_아니면_실패():
    import pytest

    from model_io import unwrap_logits

    logits = torch.randn(2, NUM_CLASSES) * 3
    assert torch.equal(unwrap_logits((logits.softmax(1), logits)), logits)
    # 계약 검증(verify_eval_contract)을 통과한 모델이면 나올 수 없는 형태 — 값 범위로
    # 추측하지 않고 실패시킨다 (정당한 로짓이 전부 [0,1]이어도 오탐 크래시 없음)
    with pytest.raises(RuntimeError):
        unwrap_logits(logits.softmax(1))
    with pytest.raises(RuntimeError):
        unwrap_logits(logits)
    # 튜플이면 값 범위와 무관하게 두 번째 원소가 구조적으로 로짓 — [0,1] 로짓도 통과
    small = torch.rand(1, NUM_CLASSES) * 0.9  # 전부 [0,1]인 정당한 로짓
    assert torch.equal(unwrap_logits((small.softmax(1), small)), small)


def test_출력_계약_검증():
    import pytest

    from model_io import verify_eval_contract

    verify_eval_contract(create_model(pretrained=False))  # 현재 ultralytics 버전은 계약 준수

    class BareLogits(torch.nn.Module):
        """eval에서 튜플이 아니라 로짓만 반환하는 (가상의) 미래 버전 흉내."""

        def __init__(self):
            super().__init__()
            self.p = torch.nn.Parameter(torch.zeros(1))

        def forward(self, x):
            return torch.randn(x.shape[0], NUM_CLASSES)

    with pytest.raises(RuntimeError):
        verify_eval_contract(BareLogits())

    class SwappedTuple(torch.nn.Module):
        """(로짓, softmax) 순서가 뒤집힌 튜플 — out[0]≠softmax(out[1])로 잡혀야 한다."""

        def __init__(self):
            super().__init__()
            self.p = torch.nn.Parameter(torch.zeros(1))

        def forward(self, x):
            logits = torch.randn(x.shape[0], NUM_CLASSES) * 3
            return logits, logits.softmax(1)

    with pytest.raises(RuntimeError):
        verify_eval_contract(SwappedTuple())


def test_리사이즈_방식이_다른_체크포인트는_로드_거부(tmp_path, make_meta):
    import pytest

    model = create_model(pretrained=False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    scaler = torch.amp.GradScaler(enabled=False)
    path = tmp_path / "old_resize.pt"
    save_checkpoint(path, model, optimizer, scaler, make_meta())
    ckpt = torch.load(path, map_location="cpu", weights_only=True)
    ckpt["resize"] = "letterbox"  # 전처리가 바뀐 코드로 만든 체크포인트 흉내
    torch.save(ckpt, path)
    with pytest.raises(ValueError):
        load_checkpoint(path)


def test_이형_체크포인트는_KeyError_대신_안내로_거부(tmp_path):
    import pytest

    path = tmp_path / "foreign.pt"
    torch.save({"weights": torch.zeros(3)}, path)  # 필수 키 없는 수동 스트립 파일 흉내
    with pytest.raises(ValueError, match="필수 키"):
        load_checkpoint(path)


def test_resize_미기록_레거시_체크포인트는_경고_후_로드(tmp_path, capsys, make_meta):
    # resize를 기록하기 전 초기 버전 체크포인트 — 그 시절 코드도 stretch만 썼으므로
    # 거부하면 정상 산출물(runs/smoke 등)이 로드 불가가 된다
    model = create_model(pretrained=False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    scaler = torch.amp.GradScaler(enabled=False)
    path = tmp_path / "legacy.pt"
    save_checkpoint(path, model, optimizer, scaler, make_meta())
    ckpt = torch.load(path, map_location="cpu", weights_only=True)
    del ckpt["resize"]
    torch.save(ckpt, path)
    _, loaded = load_checkpoint(path)
    assert loaded["epoch"] == 3
    assert "resize 미기록" in capsys.readouterr().out


def test_모델_크기별로_다른_파일을_참조한다(monkeypatch):
    # pretrained=False: 크기별 yaml — n과 s의 파라미터 수가 다르면 다른 yaml을 쓴 것
    n_params = sum(p.numel() for p in create_model(pretrained=False, model_size="n").parameters())
    s_params = sum(p.numel() for p in create_model(pretrained=False, model_size="s").parameters())
    assert n_params != s_params

    # pretrained=True: 가중치 파일명 — 실제 다운로드 없이 YOLO 호출 인자만 캡처
    import ultralytics

    called = {}
    real_model = create_model(pretrained=False, model_size="n")

    class FakeYOLO:
        def __init__(self, weights):
            called["weights"] = weights
            self.model = real_model

    monkeypatch.setattr(ultralytics, "YOLO", FakeYOLO)
    create_model(pretrained=True, model_size="m")
    assert called["weights"] == "yolo11m-cls.pt"


def test_잘못된_모델_크기는_즉시_실패():
    import pytest

    with pytest.raises(ValueError, match="모델 크기"):
        create_model(pretrained=False, model_size="xl")
    with pytest.raises(ValueError, match="모델 크기"):  # 다운로드 시도 전에 검증돼야 한다
        create_model(pretrained=True, model_size="tiny")


def test_model_size_미기록_레거시_체크포인트는_n으로_간주(tmp_path, capsys, make_meta):
    # model_size를 기록하기 전 체크포인트는 전부 n으로 학습됐다 — 거부하면
    # 기존 정상 산출물이 로드 불가가 된다 (resize 미기록과 같은 패턴)
    model = create_model(pretrained=False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    scaler = torch.amp.GradScaler(enabled=False)
    path = tmp_path / "legacy_size.pt"
    save_checkpoint(path, model, optimizer, scaler, make_meta())
    ckpt = torch.load(path, map_location="cpu", weights_only=True)
    del ckpt["model_size"]
    torch.save(ckpt, path)
    loaded, checkpoint = load_checkpoint(path)
    assert "model_size" not in checkpoint  # 기록 vs 유추를 이후 소비자가 구분 가능해야 한다
    assert "model_size 미기록" in capsys.readouterr().out
    for v1, v2 in zip(model.state_dict().values(), loaded.state_dict().values()):
        assert torch.equal(v1, v2)


def test_model_size가_기록된_체크포인트는_그_크기로_복원(tmp_path, make_meta):
    # load_checkpoint가 키를 무시하고 n 구조를 만들면 s 가중치의 shape 불일치로 여기서 터진다
    model = create_model(pretrained=False, model_size="s")
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    scaler = torch.amp.GradScaler(enabled=False)
    path = tmp_path / "s.pt"
    save_checkpoint(path, model, optimizer, scaler, make_meta(model_size="s"))
    _, checkpoint = load_checkpoint(path)
    assert checkpoint["model_size"] == "s"


def test_normalize_device():
    from model_io import normalize_device

    assert normalize_device("0") == "cuda:0"
    assert normalize_device("cpu") == "cpu"
    assert normalize_device("cuda:1") == "cuda:1"
