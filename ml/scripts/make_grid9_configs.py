"""9클래스 버전 × 스케일 전수조사 config 75개를 만든다.

조건 사이에 달라지는 것은 version · scale · fold 셋뿐이어야 한다. 손으로 75개를 쓰면
한 줄이 어긋나도 알아채기 어려워서, 한 틀에서 찍어낸다.

사용: python scripts/make_grid9_configs.py
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "experiments" / "configs"

VERSIONS = ["11", "26", "8"]  # v11 먼저 — 시간이 모자라면 한 계열이라도 온전히 남는다
SCALES = ["n", "s", "m", "l", "x"]
FOLDS = [0, 1, 2, 3, 4]

# 9클래스 — exp-0000의 10종에서 Warping을 뺐다 (2026-09-23 팀 결정)
LABELS = [
    "Porosity",
    "Spatter",
    "Undercut",
    "Overlap",
    "Excessive_Convexity",
    "Excessive_Penetration",
    "Lack_of_Fusion",
    "Burnthrough",
    "Crater_Cracks",
]

TEMPLATE = """# 1차 실험 — 9클래스 버전 × 스케일 전수조사 · yolo{version}{scale}-cls · fold {fold}
#
# 2026-09-23 팀 결정(노션 아카이빙 9/23)
#   변형(Warping) 클래스를 뺀다 — 이미지 F1 0.813 · 오디오 AUC 0.816 · 센서 0.762 로
#   세 채널 모두 못 잡는다. 분류로 움직이지 않는 것은 21차에서 AP 불변으로 확인했다.
#
# 고정 값 — 이 실험에서 바꾸지 않는다
#   변형 제외 · 480x224 native · 5-fold · 시드 42 · 임계값 0.80
#   해상도는 22차 채택값이다. 26차 640x288 과 짝 비교하면 9클래스 macro F1 이
#   0.9483 대 0.9419 로 480x224 가 앞서고(부호 4/5) 학습이 1.59배 싸다.
#
# 비교 축 — version(8·11·26) × scale(n·s·m·l·x) 15조건
#   조각은 kfold5nat2 와 같으므로 조각 난이도가 차이에서 상쇄된다.
#   판정은 `평균 차이 > 0.015` 그리고 `모든 조각에서 같은 방향`(16차).

exp:
  id: {exp_id}
  base: exp-0000
  note: "9클래스 전수조사 · yolo{version}{scale}-cls · fold {fold} · 480x224 native"

seed: [42]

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
  epochs: 30
  batch: {batch}
  patience: 10
"""

BATCH = 128


def main() -> None:
    labels = ", ".join(LABELS)
    written = []
    for version in VERSIONS:
        for scale in SCALES:
            for fold in FOLDS:
                exp_id = "g9-v%s%s-f%d" % (version, scale, fold)
                path = OUT / ("%s.yaml" % exp_id)
                path.write_text(
                    TEMPLATE.format(
                        exp_id=exp_id, version=version, scale=scale, fold=fold, labels=labels, batch=BATCH
                    ),
                    encoding="utf-8",
                )
                written.append(exp_id)
    print("config %d개 작성: %s ... %s" % (len(written), written[0], written[-1]))


if __name__ == "__main__":
    main()
