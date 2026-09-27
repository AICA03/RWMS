"""2차(하이퍼파라미터) config 를 만든다. 기준 모델은 1차 승자에서 받는다.

고정 값 — 노션 아카이빙 9/23 「2차 실험 고정 값」
    변형 제외 · C(yolo cls) · 480x224 native · 1차에서 정한 버전·스케일 · 5-fold · 시드 42

1단계는 5조각, 2·3단계는 조각 0 하나로 선별한다. 선별은 판정이 아니다 —
후보를 줄이는 데만 쓰고, 채택은 5조각에서 `평균차이 > 0.015` + `부호 5/5` 로만 한다.

사용: python scripts/make_hp_configs.py --version 26 --scale l [--stage 1]
"""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "experiments" / "configs"

LABELS = (
    "Porosity, Spatter, Undercut, Overlap, Excessive_Convexity, "
    "Excessive_Penetration, Lack_of_Fusion, Burnthrough, Crater_Cracks"
)

# 1단계 기준선 — optimizer 를 auto 에서 명시로 바꾼다. 값은 auto 가 고른 것과 같다
# (실측: AdamW lr=0.000667 momentum=0.9). auto 는 반복횟수 10,000 을 넘으면 MuSGD 로
# 바뀌므로, batch 를 비교 축에 넣기 전에 고정해 둬야 한다.
BASE_HP = {"optimizer": "AdamW", "lr0": 0.000667, "momentum": 0.9}

# 2·3단계 후보. 1단계 기준선 위에 이 항목만 덮는다
CANDIDATES = [
    # (이름, 단계, 덮어쓸 hparams, 덮어쓸 train, 무엇을 묻나)
    ("l05", 2, {"lr0": 0.000334}, {}, "자동식 학습률이 과한가 (0.5배)"),
    ("l20", 2, {"lr0": 0.001334}, {}, "자동식 학습률이 모자란가 (2배)"),
    ("cos", 2, {"cos_lr": True}, {}, "코사인 감쇠만 넣는다"),
    ("cos20", 2, {"lr0": 0.001334, "cos_lr": True}, {}, "크게 시작해 코사인으로 줄인다"),
    ("sgd", 2, {"optimizer": "SGD", "lr0": 0.01, "cos_lr": True}, {}, "옵티마이저 계열을 바꾼다"),
    ("musgd", 2, {"optimizer": "MuSGD", "lr0": 0.01, "cos_lr": True}, {}, "ultralytics 가 긴 학습에 고르는 것"),
    ("nowarm", 2, {"warmup_epochs": 0.0}, {}, "30에폭에 워밍업 3은 10%다"),
    ("e45", 3, {}, {"epochs": 45}, "17런이 30에폭 천장에 걸렸다"),
    ("wd0", 3, {"weight_decay": 0.0}, {}, "과적합 억제를 뺀다"),
    ("wd2", 3, {"weight_decay": 0.002}, {}, "과적합 억제를 4배로"),
    # batch 는 train.batch 로만 넣는다. hparams 에 같이 쓰면 train_cls.py 가 충돌로 막는다
    ("b64", 3, {}, {"batch": 64}, "걸음 수를 늘린다 (옵티마이저 고정 뒤라 안전)"),
]

HEADER = """# 2차 하이퍼파라미터 — {title}
#
# 고정 값 (노션 아카이빙 9/23 「2차 실험 고정 값」)
#   변형(Warping) 제외 · C(yolo cls) · 480x224 native · 5-fold · 시드 42
#   버전·스케일은 1차 승자 — yolo{version}{scale}-cls
#
# 왜 patience 0 인가
#   ultralytics 의 체크포인트·조기종료 판정 지표가 fitness=(top1+top5)/2 다.
#   폴더가 11개뿐이라 top5 가 0.97~1.00 으로 포화라서 잡음만 준다. 1차 65런 중
#   21런이 top1 최고와 다른 에폭을 골랐고 4런은 에폭 1~3을 골랐다(최대 손해 0.0156 —
#   채택 기준선 0.015 와 같은 크기다). patience 0 은 ultralytics 가 무한으로 바꾸므로
#   {epochs}에폭을 완주하고, 평가는 last.pt 로 해서 선택 자체를 없앤다.
#
# 묻는 것: {question}

exp:
  id: {exp_id}
  base: exp-0000
  note: "2차 HP · {title} · yolo{version}{scale}-cls{fold_note}"

seed: {seeds}

model:
  version: "{version}"
  scale: {scale}

data:
  split:
    ratios: {{train: 0.66, val: 0.17, test: 0.17}}
    seed: 42
    file: splits/kfold5_s42test_f{fold}.json
  imgsz: [224, 480]
  resize_mode: native
  exclude:
    classes: [Warping]
  labels:
    classes: [{labels}]

train:
  epochs: {epochs}
  batch: {batch}
  patience: 0
  hparams:
{hparams}
"""


def render(exp_id: str, title: str, question: str, version: str, scale: str, fold: int,
           epochs: int, batch: int, hparams: dict, fold_note: str, seeds=(42,)) -> str:
    lines = []
    for key in sorted(hparams):
        value = hparams[key]
        if isinstance(value, bool):
            value = "true" if value else "false"
        lines.append("    %s: %s" % (key, value))
    return HEADER.format(
        exp_id=exp_id, title=title, question=question, version=version, scale=scale,
        fold=fold, epochs=epochs, batch=batch, labels=LABELS, fold_note=fold_note,
        seeds="[%s]" % ", ".join(str(s) for s in seeds),
        hparams="\n".join(lines),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--scale", required=True)
    parser.add_argument("--stage", type=int, default=None, help="비우면 1·2·3단계와 점검용을 모두 만든다")
    parser.add_argument("--promote", default=None,
                        help="선별에서 이긴 후보 이름. 그 조건을 5조각(hp4-<이름>-f0..4)으로 만든다")
    parser.add_argument("--clean", action="store_true",
                        help="깨끗한 조건(patience 0 · 30에폭 · HP 변경 없음)으로 hpc-v<버전><스케일>-f0..4 "
                             "를 만든다. 1차 순위가 체크포인트 선택 잡음에 오염돼 있어, 상위 대안 "
                             "조건을 같은 깨끗한 조건에서 다시 재려는 용도다")
    parser.add_argument("--seeds", default="42",
                        help="--promote 와 함께. 쉼표로 구분한 학습 시드. 42 가 아니면 "
                             "exp.id 는 그대로 두고 파일명만 -seeds 를 붙여, 같은 실행 폴더에 "
                             "seed42 옆으로 쌓는다 (v2.3 B-6 의 시드 3개 요구)")
    args = parser.parse_args()
    v, s = args.version, args.scale
    written = []

    if args.clean:
        seeds = [int(x) for x in args.seeds.split(",")]
        extra = seeds != [42]
        for f in range(5):
            exp_id = "hpc-v%s%s-f%d" % (v, s, f)
            filename = "%s%s.yaml" % (exp_id, "-seeds" if extra else "")
            OUT.joinpath(filename).write_text(
                render(exp_id, "깨끗한 조건 재측정%s" % (" · 시드 추가" if extra else ""),
                       "체크포인트 선택 잡음을 없애면 이 조건이 0.95 를 넘나",
                       v, s, f, 30, 128, dict(BASE_HP), " · fold %d" % f, seeds),
                encoding="utf-8")
            written.append(filename[:-5])
        print("config %d개 작성 (yolo%s%s-cls · 깨끗한 조건 · 시드 %s): %s"
              % (len(written), v, s, seeds, " ".join(written)))
        return

    if args.promote:
        picked = [c for c in CANDIDATES if c[0] == args.promote]
        if not picked:
            raise SystemExit("모르는 후보 이름: %s" % args.promote)
        name, _stage, hp_over, train_over, question = picked[0]
        hp = dict(BASE_HP)
        hp.update(hp_over)
        seeds = [int(x) for x in args.seeds.split(",")]
        extra = seeds != [42]
        for f in range(5):
            exp_id = "hp4-%s-f%d" % (name, f)
            filename = "%s%s.yaml" % (exp_id, "-seeds" if extra else "")
            OUT.joinpath(filename).write_text(
                render(exp_id, "4단계 확정 · %s%s" % (name, " · 시드 추가" if extra else ""),
                       question, v, s, f,
                       train_over.get("epochs", 30), train_over.get("batch", 128), hp,
                       " · fold %d 확정" % f, seeds),
                encoding="utf-8")
            written.append(filename[:-5])
        print("config %d개 작성 (yolo%s%s-cls · %s · 시드 %s): %s"
              % (len(written), v, s, name, seeds, " ".join(written)))
        return

    # 점검용 — 1에폭. hparams 가 정말 ultralytics 에 닿는지만 본다
    if args.stage in (None, 1):
        hp = dict(BASE_HP)
        hp["cos_lr"] = True  # 불리언도 닿는지 같이 확인한다
        OUT.joinpath("probe-hp.yaml").write_text(
            render("probe-hp", "통과로 점검(1에폭)", "hparams 가 ultralytics 에 닿는가",
                   v, s, 0, 1, 128, hp, " · 점검"),
            encoding="utf-8")
        written.append("probe-hp")

        for f in range(5):
            exp_id = "hp1-f%d" % f
            OUT.joinpath("%s.yaml" % exp_id).write_text(
                render(exp_id, "1단계 종료 규칙 고정", "조기 종료와 체크포인트 선택을 없애면 얼마가 달라지나",
                       v, s, f, 30, 128, dict(BASE_HP), " · fold %d" % f),
                encoding="utf-8")
            written.append(exp_id)

    for name, stage, hp_over, train_over, question in CANDIDATES:
        if args.stage not in (None, stage):
            continue
        exp_id = "hp%d-%s-f0" % (stage, name)
        hp = dict(BASE_HP)
        hp.update(hp_over)
        OUT.joinpath("%s.yaml" % exp_id).write_text(
            render(exp_id, "%d단계 선별 · %s" % (stage, name), question, v, s, 0,
                   train_over.get("epochs", 30), train_over.get("batch", 128), hp, " · fold 0 선별"),
            encoding="utf-8")
        written.append(exp_id)

    print("config %d개 작성 (yolo%s%s-cls 기준): %s" % (len(written), v, s, " ".join(written)))


if __name__ == "__main__":
    main()
