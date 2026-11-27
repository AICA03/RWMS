"""모델 생성·체크포인트 저장/로드 — 학습(train.py)과 추론(predict.py)이 공유.

체크포인트는 state_dict만 담으므로, 로드할 때는 ultralytics 패키지에 내장된
yolo11{크기}-cls.yaml로 구조를 다시 만들고 가중치를 부어넣는다 (가중치 파일 재다운로드 불필요).
어느 크기로 학습했는지는 체크포인트의 model_size 키에 기록된다.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import torch
from ultralytics.nn.tasks import ClassificationModel

from dataset import PREPROCESS_VERSION
from labels import CLASSES, NUM_CLASSES

MODEL_SIZES = ("n", "s", "m", "l", "x")  # YOLO11-cls 모델 크기 (train.py --model-size)


def create_model(pretrained: bool = True, model_size: str = "n") -> ClassificationModel:
    """10클래스 분류 모델을 만든다.

    model_size에 따라 yolo11{n,s,m,l,x}-cls를 쓴다 — yaml은 ultralytics 패키지 내장이라
    다운로드 없음, 사전학습 .pt는 최초 1회 다운로드(n 기준 ~5.5MB).

    사전학습 가중치는 requires_grad=False로 로드되므로(ultralytics strip_optimizer)
    반드시 전체 파라미터를 다시 켜야 한다 — 안 켜면 헤드(전체의 0.9%)만 학습되는
    "조용한 실패"가 난다. ultralytics 자체 트레이너도 같은 처리를 한다.
    """
    if model_size not in MODEL_SIZES:
        raise ValueError(f"모르는 모델 크기 {model_size!r} — 가능한 값: {MODEL_SIZES}")
    if pretrained:
        from ultralytics import YOLO

        model = YOLO(f"yolo11{model_size}-cls.pt").model
        ClassificationModel.reshape_outputs(model, NUM_CLASSES)
    else:
        model = ClassificationModel(
            cfg=f"yolo11{model_size}-cls.yaml", nc=NUM_CLASSES, ch=3, verbose=False
        )
    for p in model.parameters():
        p.requires_grad_(True)
    model.names = dict(enumerate(CLASSES))
    verify_eval_contract(model)  # 출력 형식을 생성 시점에 확정 — unwrap_logits의 전제
    return model


def verify_eval_contract(model: torch.nn.Module) -> None:
    """eval 출력이 (softmax확률, 로짓) 튜플이라는 ultralytics 계약을 더미 forward로 검증한다.

    이 검증 덕에 unwrap_logits는 값 범위 추측 없이 out[1]을 로짓으로 믿을 수 있고,
    ultralytics 버전이 바뀌어 출력 형식이 달라지면 수 시간짜리 학습/추론 도중이 아니라
    모델 생성 시점에 명확한 메시지로 실패한다.
    """
    was_training = model.training
    model.eval()
    with torch.inference_mode():
        first_param = next(iter(model.parameters()), None)  # 파라미터 없는 모듈이면 cpu
        device = first_param.device if first_param is not None else "cpu"
        out = model(torch.zeros(1, 3, 64, 64, device=device))
    if was_training:
        model.train()
    ok = (
        isinstance(out, tuple)
        and len(out) == 2
        and isinstance(out[0], torch.Tensor)
        and isinstance(out[1], torch.Tensor)
        and out[0].shape == out[1].shape == (1, NUM_CLASSES)
        and torch.allclose(out[0], out[1].softmax(1), atol=1e-4)  # out[0]이 out[1]의 softmax인지
    )
    if not ok:
        raise RuntimeError(
            "eval 출력이 (softmax확률, 로짓) 튜플 계약과 다름 — ultralytics Classify.forward "
            "출력 형식이 바뀐 것으로 보임. ultralytics 버전 pin과 unwrap_logits를 확인할 것"
        )


def save_checkpoint(
    path: Path,
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer,
    scaler: torch.amp.GradScaler,
    meta: dict,
) -> None:
    """임시 파일에 쓴 뒤 os.replace로 원자적 교체 — 저장 중 세션이 끊겨도 기존 파일이 살아남는다.

    meta에는 학습 재개·추론에 필요한 실행 설정 전부가 들어간다: epoch·threshold·
    f1_macro·best_macro·split_fingerprint + 실행 설정 전 키(train.py RUN_CONFIG_DEFAULTS —
    seed·loss·categories·max_images·lr·batch_size·imgsz·model_size).
    재개 시 이 값들을 CLI 인자보다 우선해 실행 정체성(분할·손실·학습률)이 갈라지는 것을 막는다.
    """
    checkpoint = {
        "model_state": model.state_dict(),
        "optimizer_state": optimizer.state_dict(),
        "scaler_state": scaler.state_dict(),  # AMP 재개 시 scale 재탐색으로 스텝 날리는 것 방지
        "classes": CLASSES,
        "resize": PREPROCESS_VERSION,  # 전처리 정체성 — load_checkpoint가 로드 시 검증한다
        **meta,
    }
    tmp = path.with_suffix(".tmp")
    torch.save(checkpoint, tmp)
    atomic_replace(tmp, path)


def atomic_replace(tmp: Path, path: Path) -> None:
    """임시 파일을 대상 경로로 원자적으로 교체한다 — 체크포인트·split.json 공용.

    Windows에서 대상 파일이 다른 프로세스(백신·동기화·predict.py)에 열려 있으면
    os.replace가 PermissionError를 던진다 — 짧게 재시도하고, 그래도 안 되면 명확히 실패.
    """
    for attempt in range(3):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 2:
                raise PermissionError(
                    f"{path} 교체 실패 — 다른 프로세스가 파일을 열고 있음 "
                    "(백신·파일 동기화·다른 터미널의 predict.py 확인)"
                )
            time.sleep(0.5)


def load_checkpoint(path: Path, device: str = "cpu") -> tuple[ClassificationModel, dict]:
    """체크포인트에서 모델을 복원한다. GPU에서 저장했어도 CPU에서 로드 가능(map_location).

    weights_only=True — 팀원 간 .pt 공유 워크플로우에서 변조된 파일의 임의 코드 실행을
    차단한다. 이 체크포인트의 모든 키는 텐서·기본형이라 True로 충분함이 확인됨.

    Returns:
        (모델, 체크포인트 dict) — dict에는 threshold·imgsz·epoch 등 메타데이터가 있다.
    """
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    # 이형 파일(수동 스트립·타 프레임워크 산출물)은 KeyError나 "조용한 기본값 판정" 대신
    # 안내로 실패시킨다 — threshold가 빠진 채 기본 0.8로 폴백하면 캘리브레이션 안 된
    # 임계값으로 무신호 오판정이 난다 (모든 세대의 정상 체크포인트는 아래 키를 전부 가짐)
    required = {"model_state", "classes", "imgsz", "threshold", "epoch"}
    if not isinstance(checkpoint, dict) or not required <= checkpoint.keys():
        missing = sorted(required - checkpoint.keys()) if isinstance(checkpoint, dict) else "전부"
        raise ValueError(
            f"{path}는 이 저장소 train.py가 만든 체크포인트가 아님 — 필수 키 없음: {missing}"
        )
    if checkpoint["classes"] != CLASSES:
        raise ValueError(
            f"체크포인트 클래스 순서가 현재 labels.CLASSES와 다름: "
            f"{checkpoint['classes']} != {CLASSES}. "
            "labels.py가 바뀐 뒤 만든 오래된 체크포인트로 보임 — 확률-클래스명이 어긋날 수 있음"
        )
    if "resize" not in checkpoint:
        # resize를 기록하기 전 초기 버전 체크포인트 — 그 시절 코드도 stretch만 썼으므로
        # 거부하지 않고 알린다 (다른 값이 "기록된" 경우와 구분)
        print(f"안내: 구버전 체크포인트({path}) — resize 미기록, {PREPROCESS_VERSION!r}로 간주")
    elif checkpoint["resize"] != PREPROCESS_VERSION:
        raise ValueError(
            f"체크포인트의 전처리 버전({checkpoint['resize']!r})이 "
            f"현재 코드({PREPROCESS_VERSION!r})와 다름 — 학습·추론 전처리가 어긋나면 임계값 "
            "캘리브레이션이 조용히 무너지므로 로드 거부. 그 체크포인트를 만든 시점의 "
            "코드를 쓰거나 재학습할 것"
        )
    if "model_size" not in checkpoint:
        # model_size를 기록하기 전 초기 버전 체크포인트 — 그 시절 코드는 n으로 고정이었으므로
        # 거부하지 않고 알린다 (resize 미기록과 같은 패턴)
        print(f"안내: 구버전 체크포인트({path}) — model_size 미기록, 'n'으로 간주")
    model = create_model(pretrained=False, model_size=checkpoint.get("model_size", "n"))
    model.load_state_dict(checkpoint["model_state"])
    model.to(device)
    return model, checkpoint


def unwrap_logits(out: torch.Tensor | tuple) -> torch.Tensor:
    """eval 모드 출력 (softmax확률, 로짓) 튜플에서 로짓을 꺼낸다.

    이 계약은 verify_eval_contract가 모델 생성 시점에 더미 forward로 이미 검증했다 —
    여기서 값 범위로 다시 추측하지 않는다 (정당한 로짓이 전부 [0,1]에 들어갈 수도 있고,
    확률에 sigmoid를 또 걸면 전부 [0.5, 0.73]에 갇혀 조용히 틀린다).
    """
    if isinstance(out, tuple) and len(out) == 2:
        return out[1]
    raise RuntimeError(
        "eval 출력이 (softmax확률, 로짓) 튜플이 아님 — verify_eval_contract를 통과한 "
        "모델이면 나올 수 없는 형태. 모델을 create_model/load_checkpoint로 만들었는지 확인할 것"
    )


def normalize_device(device: str) -> str:
    """ultralytics 관례("--device 0")를 torch가 받는 형태("cuda:0")로 바꾼다."""
    return f"cuda:{device}" if device.isdigit() else device
