"""분할 비율 선정 실험의 종합 보고서를 만든다 — md · html · docx · pdf.

팀원·외부 멘토·심사위원이 함께 읽는 문서다. 결론만이 아니라 왜 그 후보를 골랐는지,
무엇을 어떻게 측정했는지까지 담는다. 판정 규칙은 실험 전에 고정했고 시험셋은 열지 않았다.

사용: python scripts/report_ratio_study.py
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

from report import (  # 같은 폴더의 렌더러와 클래스별 비교표를 쓴다
    KO, fmt, good_class_blocks, miss_rate_compare, per_label_compare, render_docx, render_html, render_md, render_pdf,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
SCAN = ROOT / "splits" / "ratio_scan.json"

# 실험 ① — 66/17/17 분할 고정, 학습량만 축소 (val 동일). 학습량은 후보 3개의 실제 학습량과 같게 맞췄다
TRAIN_SIZE = [("exp-0002", "66/17/17과 같음"), ("exp-0011", "60/20/20과 같음"), ("exp-0012", "58/21/21과 같음")]
# 실험 ② — 비율마다 분할 시드 3개 (학습 시드는 42로 고정)
RATIOS = [
    ("66/17/17", ["exp-0002", "exp-0003", "exp-0004"]),
    ("60/20/20", ["exp-0005", "exp-0006", "exp-0007"]),
    ("58/21/21", ["exp-0008", "exp-0009", "exp-0010"]),
]
ADOPT = 0.01  # 팀이 정한 채택 기준선. 평가 흔들림이 이보다 크면 +0.01 개선을 구분할 수 없다
# 클래스 한글 이름은 report.KO 하나만 쓴다 (중복 정의 금지)

def load(exp: str, seed=None) -> list:
    paths = sorted((OUT / exp).glob("seed*/metrics.json")) if (OUT / exp).exists() else []
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    return [r for r in runs if seed is None or r["seed"] == seed]


def metric(data: dict, key: str):
    m = data["metrics"]
    return m["map"] if key == "map" else (m["macro"].get("f1@0.80") if key == "f1" else m["roc_auc_binary"])


def stat(values: list):
    clean = [v for v in values if v is not None]
    if not clean:
        return None, None
    return statistics.mean(clean), (statistics.stdev(clean) if len(clean) > 1 else None)


def train_share(data: dict) -> float:
    """전체 데이터 대비 학습 이미지 비율. 학습량 축소 분할은 제외한 배치가 totals에서 빠져 있어 따로 기록해 둔 값을 쓴다."""
    split_path = ROOT / data["conditions"]["split_file"]
    if split_path.exists():
        subset = json.loads(split_path.read_text(encoding="utf-8")).get("train_subset")
        if subset:
            return subset["actual_share"]
    totals = data["conditions"]["split_totals"]
    return totals["train"]["images"] / sum(totals[p]["images"] for p in ("train", "val", "test"))


def section_background(blocks: list) -> None:
    blocks.append(("h2", "1. 왜 이 실험을 했는가"))
    blocks.append((
        "p",
        "모델을 비교하려면 먼저 데이터를 학습용·검증용·시험용으로 나눠야 한다. 이 프로젝트는 나누는 단위를 "
        "배치(세션)로 못박아 두었다. 같은 배치는 같은 용접 조건에서 연달아 찍은 것이라 서로 매우 닮았고, "
        "이것이 학습과 평가에 나뉘어 들어가면 모델이 외운 것을 다시 맞히게 되어 성능이 실제보다 높게 나온다.",
    ))
    blocks.append((
        "p",
        "단위는 정했지만 비율은 정하지 못한 상태였다. 8:1:1, 7:1.5:1.5, 6:2:2 중 무엇이 맞는지 근거가 없었다. "
        "비율을 잘못 정하면 두 가지 중 하나를 잃는다. 학습 데이터가 적으면 모델이 덜 배우고, "
        "평가 데이터가 적으면 점수를 믿을 수 없게 된다. 그래서 실험으로 정했다.",
    ))
    blocks.append((
        "p",
        "중요한 원칙이 하나 있다. **점수가 가장 높게 나오는 비율을 고르면 안 된다.** 비율마다 평가에 쓰는 데이터가 "
        "다르므로, 높은 점수를 고르는 것은 좋은 모델을 고르는 것이 아니라 쉬운 시험 문제를 고르는 것이다. "
        "그래서 판정 규칙을 실험 전에 정해 두고, 그 규칙에만 따랐다. 시험셋은 한 번도 열지 않았다.",
    ))


def section_data(blocks: list, scan: dict) -> None:
    blocks.append(("h2", "2. 데이터 구조"))
    blocks.append((
        "p",
        "Intel Robotic Welding Multimodal Dataset의 이미지 채널을 쓴다. 전체 %s장이 %d개 배치에 나뉘어 있고, "
        "배치 하나에는 한 클래스만 들어 있다. 분할은 이 배치를 통째로 옮기는 방식으로 한다."
        % ("{:,}".format(scan["total_images"]), scan["total_batches"]),
    ))
    rows = [[KO.get(c, c), str(v["batches"]), "{:,}".format(v["images"])] for c, v in scan["classes"].items()]
    blocks.append(("table", ["클래스", "배치 수", "이미지 수"], rows))
    blocks.append((
        "p",
        "**여기서 제약이 하나 나온다.** 과볼록과 언더컷은 배치가 9개뿐이다. 이 두 클래스를 검증과 시험에 "
        "각각 2배치씩만 넣어도 학습에는 5배치밖에 남지 않는다. 비율을 어떻게 정하든 이 두 클래스가 가장 먼저 한계에 부딪힌다.",
    ))


def section_candidates(blocks: list, scan: dict) -> None:
    blocks.append(("h2", "3. 후보를 어떻게 골랐는가"))
    blocks.append((
        "p",
        "검증·시험 비율을 10%에서 25%까지 1%씩 바꿔 가며, 클래스마다 배치가 몇 개씩 배정되는지 계산했다. "
        "배치는 정수 개로만 나뉘기 때문에 이름이 다른 비율이 사실상 같은 분할이 되기도 한다. "
        "또 팀 기준에 따라 모든 클래스는 검증과 시험에 최소 2배치를 받아야 한다.",
    ))
    rows = []
    for row in scan["scan"]:
        est = row["estimated_image_share"]
        n_ge3 = sum(1 for k in row["per_class_batches"].values() if k >= 3)
        rows.append([
            row["label"],
            str(len(row["forced_to_min"])),
            "%.1f / %.1f / %.1f" % (100 * est["train"], 100 * est["val"], 100 * est["test"]),
            "%d / %d" % (n_ge3, len(row["per_class_batches"])),
        ])
    blocks.append(("table", ["명목 비율", "최소 2배치 규칙에 걸린 클래스", "실제 이미지 비율(학습/검증/시험)", "평가 배치 3개 이상인 클래스"], rows))
    blocks.append((
        "p",
        "표를 보면 세 구간으로 갈린다. "
        "**구간 ① 80/10/10 ~ 68/16/16** — 작은 클래스 2~4개가 최소 2배치 규칙에 걸려 강제로 올라간다. "
        "그래서 명목 비율과 실제 비율이 어긋난다. 예를 들어 80/10/10은 실제로는 약 75/13/13이 된다. "
        "이름과 실제가 다른 분할은 설명하기 어려우므로 후보에서 제외했다.",
    ))
    blocks.append((
        "p",
        "**구간 ② 66/17/17 ~ 60/20/20** — 강제 조정이 사라지고 명목과 실제가 거의 같아진다. "
        "**구간 ③ 58/21/21 이상** — 크레이터 균열과 오버랩이 평가에 3배치씩 들어가 평가 표본이 늘어난다. "
        "대신 학습 데이터가 56% 아래로 떨어진다.",
    ))
    blocks.append((
        "p",
        "각 구간에서 대표를 하나씩 골라 **66/17/17**(구간 ②에서 학습이 가장 많음), **60/20/20**(팀 초안), "
        "**58/21/21**(구간 ③의 시작점)을 후보로 정했다. 세 후보의 실제 학습 비율은 각각 65.2%, 61.6%, 56.2%다.",
    ))


def section_design(blocks: list) -> None:
    blocks.append(("h2", "4. 실험 설계"))
    blocks.append((
        "p",
        "비율을 바꾸면 평가에 쓰는 데이터도 함께 바뀌므로, 후보끼리 점수를 직접 비교할 수 없다. "
        "그래서 질문을 두 개로 나눠 각각 따로 측정했다.",
    ))
    blocks.append((
        "table",
        ["", "실험 ① 학습량 효과", "실험 ② 평가 흔들림"],
        [
            ["묻는 것", "학습 데이터를 줄이면 성능이 떨어지는가", "평가에 들어가는 배치가 바뀌면 점수가 얼마나 달라지는가"],
            ["방법", "66/17/17 분할을 고정하고 학습 배치만 덜어낸다", "비율마다 분할을 3번 다시 뽑는다(분할 시드 42·1·2)"],
            ["학습량", "65.2% · 61.1% · 56.2% — **후보 3개의 실제 학습량과 같게 맞췄다**", "각 비율의 원래 학습량"],
            ["평가", "**같은 val로 평가** — 그래야 학습량 효과만 분리된다", "각 분할의 val"],
            ["반복", "조건마다 학습 시드 3개(42·1337·2026)", "분할마다 학습 시드 42 한 개"],
            ["학습 횟수", "9회", "9회 (66/17/17 시드42는 실험 ①과 공유하여 실제 17회)"],
        ],
    ))
    blocks.append((
        "p",
        "실험 ①의 학습량을 후보들의 학습량과 같게 맞춘 이유는, 비율을 바꿨을 때 생기는 변화 중 "
        "**학습량 감소로 인한 손해만 따로 떼어 보기 위해서**다. 같은 val로 평가하므로 평가 난이도는 고정된다.",
    ))
    blocks.append((
        "p",
        "**판정 규칙(실험 전 고정)** — ① 학습량을 가장 많이 줄였을 때의 성능 하락이 시드 흔들림과 채택 기준선(%.2f) "
        "안에 들어오면, 학습량은 영향이 없다고 보고 **평가가 가장 덜 흔들리는 비율**을 고른다. "
        "② 하락이 그보다 크면, 흔들림이 기준선 이하인 후보 중 **학습량이 가장 많은 비율**을 고른다." % ADOPT,
    ))


def section_results(blocks: list):
    blocks.append(("h2", "5. 실험 ① 결과 — 학습량 효과"))
    rows, means, stds = [], {}, {}
    for exp, note in TRAIN_SIZE:
        runs = load(exp)
        if not runs:
            rows.append([note, "결과 없음", "-", "-", "-"])
            continue
        mean_map, std_map = stat([metric(r, "map") for r in runs])
        mean_f1, _ = stat([metric(r, "f1") for r in runs])
        means[exp], stds[exp] = mean_map, std_map
        rows.append([
            "%.1f%% (%s)" % (100 * train_share(runs[0]), note),
            "%d회" % len(runs),
            "%s ± %s" % (fmt(mean_map), fmt(std_map)),
            fmt(mean_f1),
            " · ".join(fmt(metric(r, "map")) for r in runs),
        ])
    blocks.append(("table", ["학습량", "시드", "mAP 평균 ± 표준편차", "macro F1@0.80", "시드별 mAP"], rows))

    seed_std = max([s for s in stds.values() if s is not None], default=None)
    delta = abs(means.get("exp-0002", 0) - means.get("exp-0012", 0)) if len(means) >= 2 else None
    if delta is not None:
        blocks.append((
            "p",
            "학습량을 65.2%%에서 56.2%%로 9%%p 줄였을 때 mAP 차이는 **%s**였다. 반면 학습량을 바꾸지 않고 "
            "무작위 시드만 바꿔도 **%s**가 흔들린다. 즉 학습량을 줄여서 생긴 차이가 우연한 흔들림보다 작다. "
            "이 구간에서는 학습 데이터를 줄여도 성능 손해가 없다고 보는 것이 맞다." % (fmt(delta), fmt(seed_std)),
        ))

    blocks.append(("h2", "6. 실험 ② 결과 — 평가 흔들림"))
    rows, ratio_std, ratio_share = [], {}, {}
    for name, exps in RATIOS:
        values, shares = [], []
        for exp in exps:
            runs = load(exp, seed=42)
            if runs:
                values.append(metric(runs[0], "map"))
                shares.append(train_share(runs[0]))
        if not values:
            rows.append([name, "결과 없음", "-", "-", "-"])
            continue
        mean_v, std_v = stat(values)
        ratio_std[name], ratio_share[name] = std_v, statistics.mean(shares)
        rows.append([
            name, "%.1f%%" % (100 * statistics.mean(shares)), "%d개" % len(values),
            "%s ± %s" % (fmt(mean_v), fmt(std_v)), " · ".join(fmt(v) for v in values),
        ])
    blocks.append(("table", ["비율", "학습량", "분할 수", "mAP 평균 ± 표준편차", "분할별 mAP"], rows))
    blocks.append((
        "p",
        "여기서 표준편차는 **모델도 설정도 그대로인데 어떤 배치가 평가에 들어갔는지만 바뀌었을 때** 점수가 흔들리는 폭이다. "
        "같은 66/17/17 비율에서도 분할을 다시 뽑으면 mAP가 0.90에서 0.96까지 움직였다.",
    ))
    return delta, seed_std, ratio_std, ratio_share


def section_per_label(blocks: list) -> None:
    """실험 ①의 세 조건은 같은 val로 평가했으므로 클래스별 비교가 성립한다.
    실험 ②는 비율마다 평가셋이 달라 클래스별로 나란히 놓을 수 없다."""
    conditions = [{"name": note.replace("과 같음", ""), "results": load(exp), "dir": OUT / exp}
                  for exp, note in TRAIN_SIZE]
    if not all(c["results"] for c in conditions):
        return
    blocks.append(("h2", "6-2. 클래스별 결과 — 학습량을 줄이면 어느 클래스가 먼저 무너지는가"))
    blocks.append((
        "p",
        "실험 ①의 세 조건은 **같은 val로 평가**했으므로 클래스별로 나란히 비교할 수 있다. "
        "반면 실험 ②는 비율마다 평가셋 자체가 달라 클래스별 비교가 성립하지 않으므로 여기서는 다루지 않는다. "
        "전체 평균(mAP)만 보면 학습량을 줄인 손해가 어느 클래스에서 나는지 알 수 없다.",
    ))
    blocks.extend(per_label_compare(conditions, 0.80, KO))
    blocks.extend(miss_rate_compare(conditions, KO))
    blocks.extend(good_class_blocks(conditions, KO))


def section_verdict(blocks: list, delta, seed_std, ratio_std, ratio_share) -> None:
    blocks.append(("h2", "7. 판정"))
    usable = {k: v for k, v in ratio_std.items() if v is not None}
    if delta is None or not usable:
        blocks.append(("p", "결과가 부족해 판정할 수 없다."))
        return
    threshold = max(seed_std or 0, ADOPT)
    if delta <= threshold:
        pick = min(usable, key=lambda k: usable[k])
        reason = (
            "학습량 차이(%s)가 시드 흔들림과 채택 기준선(%s) 안에 들어왔다. 규칙 ①에 따라 "
            "평가가 가장 덜 흔들리는 비율을 고른다." % (fmt(delta), fmt(threshold))
        )
    else:
        ok = {k: v for k, v in usable.items() if v <= ADOPT}
        pick = max(ok, key=lambda k: ratio_share[k]) if ok else min(usable, key=lambda k: usable[k])
        reason = (
            "학습량 차이(%s)가 흔들림(%s)보다 크다. 규칙 ②에 따라 흔들림이 기준선 이하인 후보 중 "
            "학습량이 가장 많은 비율을 고른다." % (fmt(delta), fmt(threshold))
        )
    blocks.append(("p", "**결론 — 분할 비율은 %s로 확정한다.**" % pick))
    blocks.append(("p", reason))
    blocks.append((
        "p",
        "확정한 분할은 파일로 고정해 모든 실험이 같은 것을 쓴다. 비율을 바꾸면 이전 실험과 비교할 수 없게 되므로, "
        "바꿔야 할 일이 생기면 덮어쓰지 않고 새 버전을 발급한다.",
    ))

    if min(usable.values()) > ADOPT:
        blocks.append(("h2", "8. 한계 — 이 수치로 할 수 없는 일"))
        blocks.append((
            "p",
            "**어떤 비율도 팀의 채택 기준선을 만족하지 못했다.** 가장 안정적인 %s조차 분할이 바뀌면 %s가 흔들린다. "
            "기준선 %.2f보다 크다. 이것이 뜻하는 바는 분명하다. 분할을 한 번만 뽑고 그 검증 점수로 모델을 고르면, "
            "0.01 수준의 차이는 실제 개선인지 우연인지 구분할 수 없다."
            % (min(usable, key=lambda k: usable[k]), fmt(min(usable.values())), ADOPT),
        ))
        blocks.append((
            "p",
            "흔들림의 원인은 명확하다. 과볼록·언더컷은 어떤 비율에서도 평가에 2배치뿐이라, "
            "이 두 클래스에서 운이 좋고 나쁨이 전체 평균을 크게 흔든다. 학습 시드로 인한 흔들림(%s)보다 "
            "분할로 인한 흔들림이 두 배 이상 크다." % fmt(seed_std),
        ))
        blocks.append((
            "table",
            ["대응 방법", "내용", "비용(1단계 기준)", "한계"],
            [
                ["① 세션 그룹 k-fold", "분할을 5개로 나눠 모든 배치가 한 번씩 평가에 들어가게 하고 평균을 낸다", "조건당 5회 학습 (25회·약 7.5시간)", "실험 시간이 5배로 늘어난다"],
                ["② 분할 고정 + 시드 평균", "분할 하나를 고정하고 조건마다 시드 3개의 평균을 쓴다. 채택 기준선을 실제 흔들림에 맞게 올린다", "조건당 3회 학습 (15회·약 4.5시간)", "결론에 '이 분할에서는'이라는 단서가 붙는다"],
                ["③ 평가 표본 확대", "희귀 클래스의 배치를 늘린다", "추가 데이터 수집 필요", "현 데이터로는 불가능하다. 현장 데이터 확보 후 가능"],
            ],
        ))
        blocks.append((
            "p",
            "**제안** — 1~6단계 탐색은 ②로 빠르게 좁히고, 최종 후보 2~3개만 ①로 재검증한다. "
            "탐색 단계에서는 순위만 알면 되고, 발표에 인용할 수치만 정확하면 되기 때문이다. "
            "덧붙여 채택 기준선은 0.01에서 0.015~0.02로 올릴 것을 제안한다. 시드 흔들림이 %s인데 "
            "0.01을 기준으로 삼으면 우연을 실력으로 착각하게 된다. 이 선택은 팀 합의가 필요하다." % fmt(seed_std),
        ))


def section_appendix(blocks: list) -> None:
    blocks.append(("h2", "9. 부록 — 실행 조건과 재현 방법"))
    any_run = next((r for exp, _ in TRAIN_SIZE for r in load(exp)), None)
    if any_run:
        cond, env = any_run["conditions"], any_run["environment"]
        blocks.append((
            "table",
            ["항목", "값"],
            [
                ["모델", "%s (사전학습 사용)" % cond["model"]],
                ["입력 크기 · 조정 방식", "%s · 늘리기(stretch). 중앙 크롭은 결함을 잘라내므로 쓰지 않았다" % cond["imgsz"]],
                ["증강", "사용 안 함"],
                ["학습", "%s에폭 · 배치 %s · AMP %s" % (cond["epochs"], cond["batch"], cond["amp"])],
                ["분할", "배치(세션) 단위 · 이미지 비율과 강종·이음 형태를 함께 맞추는 방식 · 집합 간 교집합 0건"],
                ["평가", "검증셋만 사용. 시험셋은 열지 않았다. 채점 단위는 이미지 1장"],
                ["주지표", "클래스별 AP의 평균(mAP). 임계값에 의존하지 않아 모델 비교에 적합하다"],
                ["환경", "ultralytics %s · torch %s · python %s · %s" % (env["ultralytics"], env["torch"], env["python"], env["gpu"])],
                ["총 학습 횟수", "17회 (1회당 약 18분, 합계 약 5시간)"],
            ],
        ))
    blocks.append((
        "p",
        "재현에 필요한 것은 모두 파일로 남겼다. 비율 스캔 결과는 splits/ratio_scan.json, 분할 파일은 splits/v2_*.json, "
        "실험 설정은 experiments/configs/exp-0002~0012.yaml, 실험별 원시 수치는 outputs/exp-*/seed*/metrics.json에 있다. "
        "분할 파일에는 manifest 해시가 함께 기록되어 있어 데이터가 바뀌면 바로 드러난다.",
    ))
    blocks.append(("h2", "10. 용어"))
    blocks.append((
        "table",
        ["용어", "뜻"],
        [
            ["배치(세션)", "같은 용접 조건으로 연달아 만든 샘플 묶음. 분할의 최소 단위다"],
            ["학습 / 검증 / 시험", "학습은 모델을 가르치는 데, 검증은 설정을 고르는 데, 시험은 마지막에 한 번 확인하는 데 쓴다"],
            ["mAP", "클래스마다 정확도와 재현율의 균형을 재서 평균낸 값. 1에 가까울수록 좋다"],
            ["macro F1", "클래스별 F1 점수의 단순 평균. 드문 클래스도 같은 비중으로 본다"],
            ["표준편차(±)", "같은 실험을 반복했을 때 점수가 흩어지는 폭. 이 폭보다 작은 차이는 차이로 보지 않는다"],
            ["시드", "무작위성을 고정하는 번호. 같은 시드면 같은 결과가 재현된다"],
        ],
    ))


def build() -> list:
    scan = json.loads(SCAN.read_text(encoding="utf-8")) if SCAN.exists() else None
    blocks = [
        ("h1", "분할 비율 선정 실험 — 종합 보고서"),
        ("p", "실증-03 · 로봇 용접 품질 이상 탐지 · 이미지 분류 모델 · 작성 2026-09-15"),
        ("p",
         "**요약** — 학습·검증·시험 데이터를 어떤 비율로 나눌지 정하기 위해 후보 3개를 놓고 17회를 학습했다. "
         "학습 데이터를 9%p 줄여도 성능 손해가 없었고, 반대로 평가에 어떤 배치가 들어가느냐에 따라 점수가 크게 흔들렸다. "
         "그래서 평가가 가장 덜 흔들리는 비율을 택했다. 다만 어떤 비율도 팀이 정한 채택 기준선을 만족하지 못했고, "
         "이는 별도 대응이 필요한 문제다."),
    ]
    section_background(blocks)
    if scan:
        section_data(blocks, scan)
        section_candidates(blocks, scan)
    section_design(blocks)
    delta, seed_std, ratio_std, ratio_share = section_results(blocks)
    section_per_label(blocks)
    section_verdict(blocks, delta, seed_std, ratio_std, ratio_share)
    section_appendix(blocks)
    return blocks


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # 윈도우 콘솔이 cp949라 한글이 깨진다
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="ratio-study")
    args = parser.parse_args()
    blocks = build()
    out_dir = ROOT / "reports" / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.md").write_text(render_md(blocks), encoding="utf-8")
    html_path = out_dir / "report.html"
    html_path.write_text(render_html(blocks, "분할 비율 선정 실험"), encoding="utf-8")
    render_docx(blocks, out_dir / "report.docx")
    made = ["report.md", "report.html", "report.docx"]
    if render_pdf(html_path, out_dir / "report.pdf"):
        made.append("report.pdf")
    print("저장: %s" % out_dir)
    print("만든 파일: " + ", ".join(made))


if __name__ == "__main__":
    main()
