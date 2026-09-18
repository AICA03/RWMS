import argparse
import sys

import pytest
import torch

from labels import NUM_CLASSES
from train import (
    RUN_CONFIG_DEFAULTS,
    compute_pos_weight,
    parse_args,
    restore_run_config,
)


def test_pos_weight_기본_계산():
    # 10샘플 중 클래스0 양성 2개 → neg/pos = 8/2 = 4
    labels = torch.zeros(10, NUM_CLASSES)
    labels[:2, 0] = 1
    w = compute_pos_weight(labels)
    assert w[0].item() == 4.0


def test_양성_100퍼센트_클래스는_0이_아니라_1():
    # 카테고리 필터로 한 클래스만 남기면 neg=0 — 0을 주면 그 클래스 손실항이 사라진다 (리뷰 4번)
    labels = torch.zeros(10, NUM_CLASSES)
    labels[:, 2] = 1  # 전부 양성
    w = compute_pos_weight(labels)
    assert w[2].item() == 1.0


def test_비등장_클래스는_1():
    labels = torch.zeros(10, NUM_CLASSES)
    w = compute_pos_weight(labels)
    assert all(x == 1.0 for x in w.tolist())


def test_클램프_상한_30():
    labels = torch.zeros(1000, NUM_CLASSES)
    labels[:10, 0] = 1  # neg/pos = 99
    w = compute_pos_weight(labels)
    assert w[0].item() == 30.0


# ---- 재개 설정 복원 (restore_run_config) ----


def _cli_args(**overrides):
    """argparse 결과 흉내 — 기본은 전부 명시 안 함(None), overrides가 명시 입력."""
    base = {key: None for key in RUN_CONFIG_DEFAULTS}
    base.update(overrides)
    return argparse.Namespace(**base)


def _ckpt(**overrides):
    """체크포인트의 실행 설정 부분 흉내 — RUN_CONFIG_DEFAULTS에서 파생(드리프트 방지)."""
    ckpt = dict(RUN_CONFIG_DEFAULTS)
    ckpt.update(overrides)
    return ckpt


def test_재개시_체크포인트_설정이_전부_복원되고_출력된다(capsys):
    args = _cli_args()
    ckpt = _ckpt(seed=7, loss="focal", categories="Good,Porosity", max_images=80, lr=5e-4)
    restore_run_config(args, ckpt, explicit=set())
    assert (args.seed, args.loss, args.categories, args.max_images, args.lr) == (
        7,
        "focal",
        "Good,Porosity",
        80,
        5e-4,
    )
    out = capsys.readouterr().out
    # 스모크 설정(categories·max_images)이 몰래 복원되면 안 된다 — 전부 출력 확인
    for token in ("seed=7", "loss='focal'", "Good,Porosity", "max_images=80", "lr=0.0005"):
        assert token in out


def test_명시한_값이_체크포인트와_다르면_기본값이라도_거부():
    # `--resume runs/focal/last.pt --loss bce`: bce는 argparse 기본값이지만 명시했으므로
    # focal 체크포인트와 충돌 → 몰래 focal 유지가 아니라 즉시 거부해야 한다
    args = _cli_args(loss="bce")
    with pytest.raises(SystemExit):
        restore_run_config(args, _ckpt(loss="focal"), explicit={"loss"})


def test_imgsz도_명시_변경은_거부():
    # 해상도가 갈라지면 임계값 캘리브레이션이 무의미해진다 — RUN_CONFIG 편입 후에도 유지
    args = _cli_args(imgsz=320)
    with pytest.raises(SystemExit):
        restore_run_config(args, _ckpt(imgsz=224), explicit={"imgsz"})


def test_model_size도_명시_변경은_거부():
    # 크기가 다른 모델로 재개하면 load_state_dict가 shape 불일치로 어차피 터지지만,
    # 그 전에 정체성 가드가 명확한 메시지로 막아야 한다 (seed·loss와 같은 취급)
    args = _cli_args(model_size="m")
    with pytest.raises(SystemExit):
        restore_run_config(args, _ckpt(model_size="n"), explicit={"model_size"})
    args = _cli_args()  # 명시 안 하면 체크포인트 값으로 복원
    restore_run_config(args, _ckpt(model_size="m"), explicit=set())
    assert args.model_size == "m"


def test_lr과_batch_size는_명시하면_변경_허용(capsys):
    # 둘 다 분할 정체성과 무관 — lr은 낮춰서 이어 학습, batch_size는 다른 GPU 재개용.
    # 단 명시 없이 몰래 바뀌는 건 여전히 차단(복원)되고, 변경은 로그에 남는다.
    args = _cli_args(lr=1e-4, batch_size=16)
    restore_run_config(args, _ckpt(lr=1e-3, batch_size=64), explicit={"lr", "batch_size"})
    assert args.lr == 1e-4
    assert args.batch_size == 16
    out = capsys.readouterr().out
    assert out.count("변경") == 2


def test_명시한_값이_체크포인트와_같으면_통과():
    args = _cli_args(loss="focal")
    restore_run_config(args, _ckpt(loss="focal"), explicit={"loss"})
    assert args.loss == "focal"


def test_categories는_순서만_달라도_같은_구성이면_통과():
    # split_by_batch는 집합으로 처리하므로 순서가 달라도 분할 정체성은 동일 —
    # 구버전 재개에서 원래 입력 순서를 기억 못 해도 오탐 거부되면 안 된다
    args = _cli_args(categories="Porosity,Good")
    restore_run_config(args, _ckpt(categories="Good,Porosity"), explicit={"categories"})
    assert args.categories == "Good,Porosity"  # 체크포인트 표기로 정규화
    args = _cli_args(categories="Porosity,Warping")  # 실제로 다른 구성은 여전히 거부
    with pytest.raises(SystemExit):
        restore_run_config(args, _ckpt(categories="Good,Porosity"), explicit={"categories"})


def test_구버전_체크포인트의_결측_키는_명시하면_CLI값_사용():
    args = _cli_args(lr=5e-4)
    ckpt = _ckpt()
    del ckpt["lr"]  # lr 미기록 구버전 (optimizer_state도 없음)
    restore_run_config(args, ckpt, explicit={"lr"})
    assert args.lr == 5e-4


def test_구버전_체크포인트의_결측_키를_명시하지_않으면_거부():
    # cmp_focal처럼 loss가 기록 안 된 체크포인트를 기본값으로 조용히 채우면
    # focal 학습이 bce로 이어져 비교 실험이 오염된다 — 명시 입력을 요구해야 한다
    args = _cli_args()
    ckpt = _ckpt()
    del ckpt["loss"]
    with pytest.raises(SystemExit, match="loss"):
        restore_run_config(args, ckpt, explicit=set())


def test_구버전_체크포인트의_lr은_optimizer_state에서_복원():
    # meta에 lr이 없어도 optimizer_state에는 실효 lr이 남아 있다 — 사용자 기억에
    # 의존하는 명시 입력 대신 이 값을 쓴다 (잘못 기억한 lr로 오염되는 것 방지).
    # 유추값은 지역 사본에만 넣는다 — 호출자의 checkpoint dict를 오염시키지 않는다
    args = _cli_args()
    ckpt = _ckpt(optimizer_state={"param_groups": [{"lr": 5e-4}]})
    del ckpt["lr"]
    restore_run_config(args, ckpt, explicit=set())
    assert args.lr == 5e-4
    assert "lr" not in ckpt  # 기록 vs 유추를 이후 소비자가 구분할 수 있어야 한다


def test_변경_허용_키의_결측은_기본값으로_진행(capsys):
    # batch_size는 아무 값이나 유효한 변경 허용 키 — 구버전 체크포인트에 없다고
    # "원래 값" 복기를 강요하면 재개 포기를 유발한다. 기본값 + 로그로 진행해야 한다
    args = _cli_args()
    ckpt = _ckpt()
    del ckpt["batch_size"]
    restore_run_config(args, ckpt, explicit=set())
    assert args.batch_size == 32
    assert "기본값" in capsys.readouterr().out


def test_인자_레지스트리_완전성():
    # 학습에 영향 주는 인자를 새로 추가하면 RUN_CONFIG_DEFAULTS(복원 대상)나
    # NON_IDENTITY_ARGS(의도적 제외) 중 한쪽에 반드시 올려야 한다 — 둘 다 빠지면
    # 재개 시 복원도 거부도 없이 조용히 기본값으로 이어진다 (--batch-size가 그랬음)
    from train import NON_IDENTITY_ARGS, build_parser

    dests = {a.dest for a in build_parser()._actions if a.dest != "help"}
    assert dests == set(RUN_CONFIG_DEFAULTS) | NON_IDENTITY_ARGS


# ---- parse_args 덮어쓰기·재개 가드 ----


def _parse(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["train.py", *argv])
    return parse_args()


def test_best_pt만_있는_폴더도_덮어쓰기_거부(tmp_path, monkeypatch):
    # Colab에서 best.pt만 내려받은 폴더(last.pt 없음)에 새 학습을 시작하면 안 된다
    (tmp_path / "best.pt").touch()
    with pytest.raises(SystemExit):
        _parse(monkeypatch, "--out", str(tmp_path))


def test_과거_epoch_체크포인트로_같은_폴더_재개_거부(tmp_path, make_meta):
    # 과거 epoch로 재개하면 첫 저장이 더 최신인 last.pt를 덮어쓴다 — 파일명이 아니라
    # epoch를 비교해야 best.pt를 last.pt로 이름 바꾼 사본·보관용 사본도 올바르게 판정된다
    from model_io import create_model, save_checkpoint
    from train import check_not_rewinding, seed_best_from_folder

    model = create_model(pretrained=False)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    scaler = torch.amp.GradScaler(enabled=False)

    def save(name, epoch, best_macro=0.5):
        meta = make_meta(epoch=epoch, best_macro=best_macro)
        save_checkpoint(tmp_path / name, model, optimizer, scaler, meta)

    save("last.pt", 30)
    save("old_best.pt", 12)
    with pytest.raises(SystemExit):  # 과거(12) < last(30) → 거부
        check_not_rewinding(tmp_path / "old_best.pt", tmp_path, {"epoch": 12})
    check_not_rewinding(tmp_path / "last.pt", tmp_path, {"epoch": 30})  # last 자신은 허용
    check_not_rewinding(tmp_path / "old_best.pt", tmp_path / "fresh", {"epoch": 12})  # 분기 허용

    # epoch가 더 높아도 실행 정체성(loss 등)이 다른 체크포인트는 계보 탈취 — 거부
    with pytest.raises(SystemExit, match="다른 계보"):
        check_not_rewinding(tmp_path / "focal.pt", tmp_path, {"epoch": 40, "loss": "focal"})
    # 변경 허용 키(lr·batch_size) 차이는 계보 차이가 아님 — 통과
    check_not_rewinding(tmp_path / "copy.pt", tmp_path, {"epoch": 30, "lr": 5e-4})

    # 손상/이형 last.pt는 traceback이 아니라 안내 메시지로 실패해야 한다
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "last.pt").write_bytes(b"junk")
    with pytest.raises(SystemExit, match="되감기 검사 불가"):
        check_not_rewinding(tmp_path / "broken" / "old.pt", tmp_path / "broken", {"epoch": 12})

    # best 갱신 기준은 재개 체크포인트가 아니라 폴더의 실제 best.pt로 시드 —
    # last.pt 없이 best.pt(0.7)만 있는 폴더에서 과거 사본(0.5)으로 재개해도 0.7 유지
    best_dir = tmp_path / "best_only"
    best_dir.mkdir()
    meta = make_meta(epoch=17, best_macro=0.7)
    save_checkpoint(best_dir / "best.pt", model, optimizer, scaler, meta)
    cfg = argparse.Namespace(**RUN_CONFIG_DEFAULTS)
    assert seed_best_from_folder(best_dir, best_dir / "copy.pt", 0.5, cfg) == 0.7
    assert seed_best_from_folder(best_dir, best_dir / "best.pt", 0.5, cfg) == 0.5  # 자신 제외
    assert seed_best_from_folder(tmp_path / "fresh", best_dir / "copy.pt", 0.5, cfg) == 0.5

    # macro는 같은 카테고리 구성·같은 지표 공식끼리만 비교 가능 — 스모크 best.pt(부재
    # 클래스 점수로 부풀어 있음)가 본 학습 폴더에 섞여 있으면 비교하지 말고 중단해야 한다
    smoke_dir = tmp_path / "mixed"
    smoke_dir.mkdir()
    smoke_meta = make_meta(epoch=1, best_macro=0.9, categories="Good,Porosity")
    save_checkpoint(smoke_dir / "best.pt", model, optimizer, scaler, smoke_meta)
    with pytest.raises(SystemExit, match="다른 계보/구성"):
        seed_best_from_folder(smoke_dir, smoke_dir / "copy.pt", 0.5, cfg)

    # 다른 지표 공식(구버전)으로 기록된 best_macro도 비교 불가 — 중단
    oldfmt_dir = tmp_path / "oldfmt"
    oldfmt_dir.mkdir()
    old_meta = make_meta(epoch=9, best_macro=0.85, metric_version=1)
    save_checkpoint(oldfmt_dir / "best.pt", model, optimizer, scaler, old_meta)
    with pytest.raises(SystemExit, match="지표 공식"):
        seed_best_from_folder(oldfmt_dir, oldfmt_dir / "copy.pt", 0.5, cfg)


def test_split_record는_다른_내용을_덮어쓰지_않는다(tmp_path):
    from train import write_split_record

    record = {"seed": 0, "train": ["a"], "val": ["b"], "test": ["c"]}
    path = tmp_path / "split.json"
    write_split_record(path, record)  # 없으면 생성
    write_split_record(path, record)  # 같은 내용(자기 잔재)은 재기록 허용 — fork 재시도 경로
    other = {"seed": 5, "train": ["x"], "val": ["y"], "test": ["z"]}
    with pytest.raises(SystemExit):  # 다른 실험의 기록은 보호
        write_split_record(path, other)


def test_손상된_split_json은_안내로_실패(tmp_path):
    from train import read_split_record

    path = tmp_path / "split.json"
    path.write_text("{잘린 json", encoding="utf-8")  # 저장 중 끊긴 파일 흉내
    with pytest.raises(SystemExit):
        read_split_record(path)
    path.write_bytes(b"\xff\xfe\x00garbage")  # 바이트 손상(UnicodeDecodeError 경로)
    with pytest.raises(SystemExit):
        read_split_record(path)
    path.write_text("null", encoding="utf-8")  # 합법 JSON이지만 dict가 아닌 내용
    with pytest.raises(SystemExit):
        read_split_record(path)


def test_dict가_아닌_체크포인트_파일은_안내로_실패(tmp_path):
    from train import load_ckpt_meta_or_exit

    path = tmp_path / "tensor.pt"
    torch.save(torch.zeros(3), path)  # 순수 텐서 저장본 — .get() 접근 전에 잡아야 한다
    with pytest.raises(SystemExit, match="dict가 아님"):
        load_ckpt_meta_or_exit(path, "테스트")


def test_스모크_설정은_out_명시_필수(tmp_path, monkeypatch):
    # --out 없이 스모크를 돌리면 기본 폴더(runs/multilabel)에 80장짜리 산출물이
    # 정본 best.pt처럼 생성된다 — 시작 전에 거부해야 한다
    with pytest.raises(SystemExit):
        _parse(monkeypatch, "--categories", "Good")
    with pytest.raises(SystemExit):
        _parse(monkeypatch, "--max-images", "80")
    args = _parse(monkeypatch, "--categories", "Good", "--out", str(tmp_path / "smoke"))
    assert args.categories == "Good"


def test_model_size_CLI_파싱(tmp_path, monkeypatch):
    args = _parse(monkeypatch, "--model-size", "m", "--out", str(tmp_path / "m"))
    assert args.model_size == "m"
    args = _parse(monkeypatch, "--out", str(tmp_path / "n"))
    assert args.model_size == "n"  # 미명시 신규 실행은 기본값
    with pytest.raises(SystemExit):  # choices 밖 값은 argparse가 거부
        _parse(monkeypatch, "--model-size", "xl", "--out", str(tmp_path / "x"))


def test_last가_없으면_best로_재개_허용(tmp_path, monkeypatch):
    (tmp_path / "best.pt").touch()
    args = _parse(monkeypatch, "--resume", str(tmp_path / "best.pt"))
    assert args.out == tmp_path.resolve()


def test_재개_결과를_다른_계보_폴더에_쓰면_거부(tmp_path, monkeypatch):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir()
    (a / "last.pt").touch()
    (b / "last.pt").touch()
    with pytest.raises(SystemExit):
        _parse(monkeypatch, "--resume", str(a / "last.pt"), "--out", str(b))


def test_정상_재개와_새폴더_재개는_통과(tmp_path, monkeypatch):
    a = tmp_path / "a"
    a.mkdir()
    (a / "last.pt").touch()
    args = _parse(monkeypatch, "--resume", str(a / "last.pt"))
    assert args.out == a.resolve()
    fresh = tmp_path / "fresh"  # 존재하지 않는 새 폴더로 계보 분기
    args = _parse(monkeypatch, "--resume", str(a / "last.pt"), "--out", str(fresh))
    assert args.out == fresh.resolve()
