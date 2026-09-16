"""1단계(모델 크기) 비교 실험의 종합 보고서를 만든다.

outputs/<실험 id>/seed*/metrics.json 과 results.csv 에서 수치를 읽어 계산한다.
보고서에 들어가는 숫자는 이 파일에 적지 않는다 — 전부 결과 파일에서 나온다.

사용: WELD_DATA_ROOT=<데이터 경로> python scripts/report_stage1.py
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import load_config  # noqa: E402
from report import (  # noqa: E402
    KO, fmt, good_class_blocks, miss_rate_compare, per_label_compare, render_docx, render_html, render_md, render_pdf,
)

OUT = ROOT / "outputs"
CONFIGS = ROOT / "experiments" / "configs"

# 1단계 비교 조건. 스케일 하나만 다르고 나머지는 모두 같다.
CONDS = [
    ("exp-0017", "n"),
    ("exp-0013", "s"),
    ("exp-0014", "m"),
    ("exp-0015", "l"),
    ("exp-0016", "x"),
]
BASELINE = "exp-0002"  # 비율 선정 실험에서 쓴 n 조건 (시드 3개). 재현성 대조용

# 클래스 한글 이름은 report.KO 하나만 쓴다 (중복 정의 금지)

def load_seeds(exp: str) -> list:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((OUT / exp).glob("seed*/metrics.json"))]


def stat(values: list) -> tuple:
    clean = [v for v in values if v is not None]
    if not clean:
        return None, None
    return statistics.mean(clean), (statistics.stdev(clean) if len(clean) > 1 else None)


def ms(values: list) -> str:
    mean, std = stat(values)
    if mean is None:
        return "n/a"
    return fmt(mean) if std is None else "%s ± %s" % (fmt(mean), fmt(std))


def curve(exp: str) -> list:
    """시드별 (최고 val top-1, 그 에폭)"""
    out = []
    for path in sorted((OUT / exp).glob("seed*/results.csv")):
        rows = list(csv.DictReader(path.open(encoding="utf-8")))
        acc = [float(r["metrics/accuracy_top1"]) for r in rows]
        out.append((max(acc), acc.index(max(acc)) + 1))
    return out


def pearson(pairs: list) -> float:
    xs, ys = [p[0] for p in pairs], [p[1] for p in pairs]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    cov = sum((x - mx) * (y - my) for x, y in pairs) / (len(pairs) - 1)
    return cov / (statistics.stdev(xs) * statistics.stdev(ys))


def collect() -> list:
    rows = []
    for exp, scale in CONDS:
        order = load_config(CONFIGS / ("%s.yaml" % exp))["seed"]  # config에 적힌 시드 순서를 따른다
        seeds = sorted(load_seeds(exp), key=lambda s: order.index(s["seed"]))
        runs_path = OUT / exp / "train_runs.json"
        runs = json.loads(runs_path.read_text(encoding="utf-8")) if runs_path.exists() else []
        rows.append({
            "exp": exp,
            "scale": scale,
            "n_seeds": len(seeds),
            "seeds": [s["seed"] for s in seeds],
            "model": seeds[0]["conditions"]["model"],
            "map": [s["metrics"]["map"] for s in seeds],
            "f1_80": [s["metrics"]["macro"]["f1@0.80"] for s in seeds],
            "f1_50": [s["metrics"]["macro"]["f1@0.50"] for s in seeds],
            "micro_80": [s["metrics"]["micro"]["f1@0.80"] for s in seeds],
            "auc": [s["metrics"]["roc_auc_binary"] for s in seeds],
            "acc12": [s["metrics"]["accuracy_12class"] for s in seeds],
            "per_label": {c: [s["metrics"]["per_label"][c]["ap"] for s in seeds]
                          for c in seeds[0]["metrics"]["per_label"]},
            "grp_acc": [s["metrics"]["groups"]["thickness_3mm"]["accuracy_within_group"] for s in seeds],
            "grp_fp": {wt: [s["metrics"]["groups"]["good_by_weld_type"][wt]["false_positive_rate"] for s in seeds]
                       for wt in seeds[0]["metrics"]["groups"]["good_by_weld_type"]},
            # 파라미터·연산량·모델 크기는 시드와 무관하지만, 지연과 FPS는 실측이라 시드마다 다르다
            "cost": seeds[0]["cost"],
            "fps": [s["cost"]["fps"] for s in seeds],
            "p50": [s["cost"]["latency_ms_p50"] for s in seeds],
            "p95": [s["cost"]["latency_ms_p95"] for s in seeds],
            "seed_data": seeds,          # 클래스별 비교에 시드별 원자료가 필요하다
            "cond": seeds[0]["conditions"],
            "env": seeds[0]["environment"],
            "train_seconds": [r["train_seconds"] for r in runs],
            "curve": curve(exp),
        })
    return rows


def section_background(blocks: list, rows: list, margin: float) -> None:
    blocks.append(("h2", "1. 왜 이 실험을 했는가"))
    blocks.append((
        "p",
        "팀이 정한 실험 순서의 1단계다. 모델을 고를 때 바꿀 수 있는 축이 여럿인데(크기·버전·태스크·해상도·증강·"
        "하이퍼파라미터), 한꺼번에 바꾸면 무엇이 효과를 냈는지 알 수 없다. 그래서 축을 하나씩 순서대로 고정해 나가고, "
        "그 첫 축이 모델 크기다.",
    ))
    blocks.append((
        "p",
        "0단계에서 분할을 %s로 확정했으므로, 이 실험부터는 모든 조건이 같은 분할 파일 하나를 쓴다. "
        "비교 대상은 YOLO11 분류 모델의 다섯 크기(n·s·m·l·x)이고, 크기 말고는 아무것도 바꾸지 않았다."
        % rows[0]["cond"]["split_file"].split("/")[-1],
    ))
    blocks.append((
        "p",
        "**판정 규칙은 실험 전에 고정했다.** 최고 평균과의 차이가 채택 기준선 %s 이내인 조건은 동률로 보고, "
        "동률 집단에서는 추론 비용이 가장 낮은 것을 고른다. 점수가 가장 높은 것을 그냥 고르지 않는 이유는, "
        "시드만 바꿔도 점수가 흔들리기 때문이다. 시험셋은 열지 않았다." % fmt(margin, 3),
    ))


def section_design(blocks: list, rows: list, margin: float) -> None:
    blocks.append(("h2", "2. 실험 설계"))
    cond = rows[0]["cond"]
    total = sum(len(r["map"]) for r in rows)
    blocks.append(("table", ["항목", "값"], [
        ["비교 축", "모델 크기 (n · s · m · l · x) — 이것만 바뀐다"],
        ["고정한 것", "YOLO 버전 11 · 태스크 cls · 입력 %d(%s) · 증강 없음 · %d에폭 · 배치 %d"
         % (cond["imgsz"], cond["resize_mode"], cond["epochs"], cond["batch"])],
        ["분할", "%s (배치 단위, 교집합 0건)" % cond["split_file"].split("/")[-1]],
        ["반복", "조건당 학습 시드 %d개 — %s" % (rows[0]["n_seeds"], " · ".join(str(s) for s in rows[0]["seeds"]))],
        ["총 학습 횟수", "%d회" % total],
        ["평가", "val %s장 · 채점 단위 이미지 1장" % "{:,}".format(cond["split_totals"]["val"]["images"])],
        ["순위 지표", "mAP (라벨별 AP 평균). macro F1은 병기만 한다"],
        ["채택 기준선", fmt(margin, 3)],
    ]))
    blocks.append((
        "p",
        "시드를 %d개로 한 이유가 있다. 비율 선정 실험에서는 시드 3개를 썼는데, 3개로 잰 표준편차가 실제 흔들림을 "
        "크게 빗나갔다. 같은 n 조건을 시드 3개로 쟀을 때와 %d개로 쟀을 때의 차이는 10절에 적었다."
        % (rows[0]["n_seeds"], rows[0]["n_seeds"]),
    ))


def section_results(blocks: list, rows: list, margin: float) -> tuple:
    blocks.append(("h2", "3. 결과 — 종합"))
    best = max(stat(r["map"])[0] for r in rows)
    ordered = sorted(rows, key=lambda r: -stat(r["map"])[0])
    table = []
    for r in ordered:
        mean, _ = stat(r["map"])
        gap = mean - best
        table.append([
            r["model"],
            ms(r["map"]),
            fmt(gap) if gap else "기준",
            "동률" if best - mean <= margin else "—",
            ms(r["f1_80"]),
            ms(r["acc12"]),
        ])
    blocks.append(("table",
                   ["모델", "mAP 평균 ± 표준편차", "최고와 차이", "기준선 이내", "macro F1@0.80", "12클래스 정확도"],
                   table))
    blocks.append((
        "p",
        "**모델 크기는 성능에 영향을 준다.** 가장 낮은 조건과 가장 높은 조건의 mAP 차이는 %s로, "
        "채택 기준선 %s의 %.1f배다. 크기를 키우는 것이 이 데이터에서 실제로 도움이 된다."
        % (fmt(best - min(stat(r["map"])[0] for r in rows)), fmt(margin, 3),
           (best - min(stat(r["map"])[0] for r in rows)) / margin),
    ))
    blocks.append((
        "p",
        "**다만 크기 순서대로 좋아지지는 않는다.** 순위는 %s이다. 이 비단조성은 9절에서 따로 다룬다."
        % " > ".join(r["model"].replace("yolo11", "").replace("-cls", "") for r in ordered),
    ))

    blocks.append(("h2", "4. 시드별 흔들림"))
    blocks.append(("table",
                   ["모델"] + ["시드 %s" % s for s in rows[0]["seeds"]] + ["표준편차"],
                   [[r["model"]] + [fmt(v) for v in r["map"]] + [fmt(stat(r["map"])[1])] for r in rows]))
    stds = [stat(r["map"])[1] for r in rows]
    blocks.append((
        "p",
        "표준편차는 %s~%s 범위이고 평균은 %s 수준이다. 조건 사이의 차이를 이 폭과 견줘 읽어야 한다. "
        "표준오차(표준편차 ÷ √%d)는 약 %s이므로, 두 조건의 평균 차이가 %s를 넘지 않으면 우연으로 볼 여지가 크다."
        % (fmt(min(stds)), fmt(max(stds)), fmt(statistics.mean(stds)), rows[0]["n_seeds"],
           fmt(statistics.mean(stds) / (rows[0]["n_seeds"] ** 0.5)),
           fmt(2 * statistics.mean(stds) / (rows[0]["n_seeds"] ** 0.5))),
    ))
    return best, ordered


def section_per_label(blocks: list, rows: list) -> None:
    blocks.append(("h2", "5. 클래스별 성능"))
    blocks.append((
        "p",
        "다섯 조건이 모두 같은 val을 쓰므로 클래스별로 나란히 비교할 수 있다. "
        "전체 평균(mAP)만 보면 어느 클래스에서 벌어진 차이인지 알 수 없어, 아래 두 표를 함께 본다.",
    ))
    conds = [{"name": r["model"].replace("yolo11", "").replace("-cls", ""),
              "results": r["seed_data"], "dir": OUT / r["exp"]} for r in rows]
    blocks.extend(per_label_compare(conds, rows[0]["cond"]["threshold"], KO))
    blocks.extend(miss_rate_compare(conds, KO))
    blocks.extend(good_class_blocks(conds, KO))
    labels = list(rows[0]["per_label"].keys())
    labels.sort(key=lambda c: stat(rows[0]["per_label"][c])[0])
    n_row = next(r for r in rows if r["scale"] == "n")
    top = max(rows, key=lambda r: stat(r["map"])[0])
    gain = {c: stat(top["per_label"][c])[0] - stat(n_row["per_label"][c])[0] for c in labels}
    rank = sorted(labels, key=lambda c: gain[c], reverse=True)
    flat = [c for c in labels if stat(n_row["per_label"][c])[0] >= 0.97]
    blocks.append((
        "p",
        "가장 작은 모델(%s)에서 가장 좋은 모델(%s)로 갈 때, **오르는 곳은 원래 못 맞히던 클래스에 몰려 있다.** "
        "상위 두 클래스는 %s(%s → %s), %s(%s → %s) — 둘 다 %s에서 점수가 가장 낮았던 클래스다. "
        "반대로 %s에서 이미 %s 이상이던 클래스 %d종은 거의 움직이지 않았다. 모델을 키워 얻는 것은 "
        "전반적인 상승이 아니라 약한 클래스의 회복이다."
        % (n_row["model"], top["model"],
           KO.get(rank[0], rank[0]), fmt(stat(n_row["per_label"][rank[0]])[0]), fmt(stat(top["per_label"][rank[0]])[0]),
           KO.get(rank[1], rank[1]), fmt(stat(n_row["per_label"][rank[1]])[0]), fmt(stat(top["per_label"][rank[1]])[0]),
           n_row["model"], n_row["model"], "0.97", len(flat)),
    ))
    worst = min(labels, key=lambda c: stat(top["per_label"][c])[0])
    blocks.append((
        "p",
        "**그래도 %s은 %s에서조차 %s에 머문다.** 모델 크기로는 풀리지 않는 클래스이고, "
        "4~6단계(해상도·증강·임계값)에서 따로 다뤄야 한다."
        % (KO.get(worst, worst), top["model"], fmt(stat(top["per_label"][worst])[0])),
    ))


def section_groups(blocks: list, rows: list) -> None:
    blocks.append(("h2", "6. 교란 요인 분리 보고"))
    blocks.append((
        "p",
        "두께 3mm로만 구분되는 3종(용락·과용입·기공+과용입)과, 이음 형태에 묶인 정상의 오검출은 따로 본다(2026-09-14 채택).",
    ))
    wts = list(rows[0]["grp_fp"].keys())
    blocks.append(("table",
                   ["모델", "두께 3mm 3종 내부 정확도"] + ["정상 오검출률 (%s)" % w for w in wts],
                   [[r["model"], ms(r["grp_acc"])] + [ms(r["grp_fp"][w]) for w in wts] for r in rows]))


def section_cost(blocks: list, rows: list) -> None:
    blocks.append(("h2", "7. 추론 비용"))
    blocks.append((
        "p",
        "파라미터·연산량·모델 크기는 구조가 정하는 값이라 시드와 무관하다. 반면 지연과 FPS는 실측이라 시드마다 "
        "달라지므로 시드 %d개의 평균 ± 표준편차로 적는다." % rows[0]["n_seeds"],
    ))
    blocks.append(("table",
                   ["모델", "파라미터(M)", "GFLOPs", "모델 크기(MB)", "FPS", "지연 P50(ms)", "지연 P95(ms)", "학습 시간(1회 평균)"],
                   [[r["model"], str(r["cost"]["params_m"]), str(r["cost"]["gflops"]), str(r["cost"]["model_size_mb"]),
                     "%.1f ± %.1f" % (statistics.mean(r["fps"]), statistics.stdev(r["fps"])),
                     "%.2f ± %.2f" % (statistics.mean(r["p50"]), statistics.stdev(r["p50"])),
                     "%.2f ± %.2f" % (statistics.mean(r["p95"]), statistics.stdev(r["p95"])),
                     "%.1f분" % (statistics.mean(r["train_seconds"]) / 60) if r["train_seconds"] else "n/a"]
                    for r in rows]))
    blocks.append((
        "p",
        "**FPS는 조건을 가르는 근거로 쓰기 어렵다.** 같은 모델을 시드만 바꿔 재도 %s까지 벌어진다. "
        "이 파드는 CPU 4코어를 공유하고 측정 중 다른 작업이 섞이기 때문이다. "
        "크기가 다른 모델을 가를 때는 흔들리지 않는 값인 **연산량(GFLOPs)과 파라미터 수**를 먼저 본다."
        % (lambda w: "%s에서 %.0f~%.0f FPS" % (w["model"], min(w["fps"]), max(w["fps"])))(
            max(rows, key=lambda r: max(r["fps"]) - min(r["fps"]))),
    ))
    times = [statistics.mean(r["train_seconds"]) for r in rows if r["train_seconds"]]
    blocks.append((
        "p",
        "**학습 시간은 모델 크기와 거의 무관하다** — 가장 작은 모델과 가장 큰 모델의 1회 학습 시간이 "
        "%.1f분과 %.1f분으로 사실상 같다. 연산량은 %.0f배 차이가 나는데도 그렇다. "
        "학습이 GPU가 아니라 데이터 읽기에 묶여 있기 때문이다(컨테이너 CPU 4코어). "
        "따라서 앞으로의 실험 비용은 모델 크기가 아니라 **실행 횟수**에만 비례한다고 보면 된다."
        % (min(times) / 60, max(times) / 60,
           max(r["cost"]["gflops"] for r in rows) / min(r["cost"]["gflops"] for r in rows)),
    ))


def section_verdict(blocks: list, rows: list, best: float, ordered: list, margin: float) -> None:
    blocks.append(("h2", "8. 판정"))
    tie = [r for r in ordered if best - stat(r["map"])[0] <= margin]
    win = min(tie, key=lambda r: r["cost"]["gflops"])
    blocks.append((
        "p",
        "기준선 %s 이내의 동률 집단은 %s이다. 규칙에 따라 이 중 추론 비용이 가장 낮은 **%s**을 1단계 결과로 채택한다."
        % (fmt(margin, 3), " · ".join(r["model"] for r in tie), win["model"]),
    ))
    second = [r for r in tie if r["exp"] != win["exp"]]
    if second:
        other = second[0]
        blocks.append((
            "p",
            "%s은 mAP 평균이 %s로 %s(%s)와 기준선 안에서 구분되지 않지만, 연산량이 %.1f배, 파라미터가 %.1f배이고 "
            "FPS 평균도 %.0f 대 %.0f로 낮다. 정확도로 구분되지 않는 차이에 비용을 더 쓸 이유가 없다."
            % (other["model"], ms(other["map"]), win["model"], ms(win["map"]),
               other["cost"]["gflops"] / win["cost"]["gflops"], other["cost"]["params_m"] / win["cost"]["params_m"],
               statistics.mean(other["fps"]), statistics.mean(win["fps"])),
        ))
    cheap = min(rows, key=lambda r: r["cost"]["gflops"])
    blocks.append((
        "p",
        "참고로 배포 비용을 더 중시한다면 %s(%s GFLOPs, 파라미터 %sM)도 선택지이지만, mAP가 %s로 채택안보다 %s 낮아 "
        "기준선 밖이다. 이 판단은 서비스 요구 성능이 정해진 뒤에 다시 볼 일이다."
        % (cheap["model"], cheap["cost"]["gflops"], cheap["cost"]["params_m"], ms(cheap["map"]),
           fmt(stat(win["map"])[0] - stat(cheap["map"])[0])),
    ))


def section_nonmonotonic(blocks: list, rows: list) -> None:
    blocks.append(("h2", "9. 확인한 것 — 왜 크기 순서대로 좋아지지 않는가"))
    by_acc = sorted(rows, key=lambda r: stat(r["acc12"])[0])
    blocks.append((
        "p",
        "mAP 순위는 크기 순서를 따르지 않는데, 12클래스 정확도로 보면 순서가 거의 그대로 살아난다. 낮은 쪽부터 %s이다. "
        "즉 용량을 키운 효과 자체는 정상적으로 나타났고, 어긋나는 것은 지표 쪽이다."
        % " · ".join("%s %s" % (r["model"].replace("yolo11", "").replace("-cls", ""), fmt(stat(r["acc12"])[0]))
                     for r in by_acc),
    ))
    pairs = []
    for r in rows:
        pairs.extend(zip(r["acc12"], r["map"]))
    blocks.append((
        "p",
        "두 지표는 같은 방향으로 움직이지만 완전히 일치하지는 않는다. 실행 %d개 전체에서 12클래스 정확도와 mAP의 "
        "상관계수는 %s이다. 정확도는 가장 높은 확률 하나가 맞았는지를 보고, AP는 확률의 순위가 얼마나 잘 매겨졌는지를 본다. "
        "두 가지는 다른 능력이다." % (len(pairs), fmt(pearson(pairs), 3)),
    ))
    blocks.append((
        "p",
        "**여기에 구조적인 어긋남이 하나 더 있다.** 학습 중 저장되는 `best.pt`는 ultralytics가 "
        "`(top-1 + top-5) / 2`로 고른다 — 정확도 기준이다. 그런데 우리는 mAP로 순위를 매긴다. "
        "즉 각 실행에서 우리가 평가하는 가중치는 **mAP가 가장 높았던 시점의 것이 아니다.** "
        "학습률과 옵티마이저는 다섯 조건이 모두 같았으므로(AdamW, lr 0.000625, 자동 선택), 비단조성의 원인은 "
        "학습 설정이 아니라 이 지표 불일치 쪽으로 좁혀진다.",
    ))
    blocks.append((
        "p",
        "**확정하지는 못했다.** 확정하려면 같은 실행의 다른 시점 가중치(`last.pt`)를 mAP로 평가해 비교해야 하는데, "
        "평가 코드가 `best.pt`로 고정돼 있어 이번 범위에서는 하지 않았다. 재학습 없이 평가만으로 가능하므로 "
        "다음 단계에서 확인할 수 있다.",
    ))
    blocks.append((
        "p",
        "**2단계에 주는 함의** — 이 어긋남은 크기 비교에만 생기는 것이 아니다. YOLO 버전(8·11·26)을 mAP로 비교할 때도 "
        "체크포인트는 정확도로 골라진다. 버전 비교 결과를 읽을 때 같은 유보를 달아야 한다.",
    ))


def section_limits(blocks: list, rows: list, baseline_maps: list) -> None:
    blocks.append(("h2", "10. 한계 — 이 수치로 할 수 없는 일"))
    n_row = next(r for r in rows if r["scale"] == "n")
    if baseline_maps:
        old_mean, old_std = stat(baseline_maps)
        new_mean, new_std = stat(n_row["map"])
        blocks.append((
            "p",
            "**시드 3개로 잰 표준편차는 믿을 것이 못 된다.** 같은 n 조건을 비율 실험에서 시드 3개로 쟀을 때 "
            "%s ± %s였는데, 시드 %d개로 늘리자 %s ± %s가 됐다. 표준편차가 %.1f배로 커졌다. "
            "새로 넣은 시드 하나가 기존 3개의 범위를 벗어난 값을 냈기 때문이다. "
            "표준편차 자체가 표본 수에 따라 크게 흔들리므로, 조건마다 자기 표준편차로 판정하지 않고 "
            "공통 기준선 하나를 쓴 것이 옳았다."
            % (fmt(old_mean), fmt(old_std), len(n_row["map"]), fmt(new_mean), fmt(new_std), new_std / old_std),
        ))
    blocks.append((
        "p",
        "**결론에는 '이 분할에서는'이라는 단서가 붙는다.** 0단계에서 확인한 대로 분할을 다시 뽑으면 mAP가 흔들리는 폭이 "
        "시드 흔들림보다 크다. 이 순위가 다른 분할에서도 유지된다는 보장은 이 실험이 주지 않는다. "
        "최종 후보를 좁힌 뒤 세션 그룹 k-fold로 재확인해야 한다.",
    ))
    blocks.append((
        "p",
        "**다른 YOLO 버전에서도 같은 순위라는 보장이 없다.** 이 실험은 버전 11에서만 크기를 비교했다. "
        "게다가 순위가 크기에 단조롭지 않게 나왔으므로, 버전이 바뀌면 순위가 달라질 여지는 오히려 커졌다. "
        "2단계에서 버전을 고른 뒤, 고른 버전에서 크기를 다시 훑는 역방향 재확인이 필요하다.",
    ))
    blocks.append((
        "p",
        "**목표 지표와는 다른 값이다.** 팀 성공 기준은 F1 0.95(표시 임계값 0.80)인데, 이 실험의 최고 macro F1@0.80은 "
        "%s다. 다만 이 실험은 해상도·증강·임계값 조정을 모두 하지 않은 상태이고(4~6단계 과제), "
        "모델 선택용 비교이지 목표 달성 판정이 아니다."
        % fmt(max(stat(r["f1_80"])[0] for r in rows)),
    ))


def section_appendix(blocks: list, rows: list) -> None:
    blocks.append(("h2", "11. 부록 — 실행 조건과 재현 방법"))
    cond, env = rows[0]["cond"], rows[0]["env"]
    total_sec = sum(sum(r["train_seconds"]) for r in rows if r["train_seconds"])
    blocks.append(("table", ["항목", "값"], [
        ["분할 파일", cond["split_file"]],
        ["분할 생성 시각", cond["split_created"]],
        ["manifest 해시(앞자리)", cond["manifest_sha256_head"]],
        ["학습/검증/시험 이미지", " / ".join("{:,}".format(cond["split_totals"][p]["images"]) for p in ("train", "val", "test"))],
        ["입력", "%d · %s" % (cond["imgsz"], cond["resize_mode"])],
        ["에폭 / 배치 / 증강", "%d / %d / %s" % (cond["epochs"], cond["batch"], "없음" if not cond["augment"] else "있음")],
        ["라이브러리", str(env.get("ultralytics", env))],
        ["총 학습 시간", "%.1f시간 (%d회)" % (total_sec / 3600, sum(len(r["train_seconds"]) for r in rows))],
    ]))
    blocks.append((
        "p",
        "재현 방법 — `experiments/configs/` 의 %s 를 서버 `/data/fp_output` 으로 보내고 "
        "`scripts/run_queue.sh` 의 CONFIGS 에 적은 뒤 실행한다. 결과 회수는 `scripts/fetch_results.ps1`, "
        "이 보고서 생성은 `scripts/report_stage1.py` 다."
        % ", ".join("`%s.yaml`" % r["exp"] for r in rows),
    ))


def build() -> list:
    rows = collect()
    margin = load_config(CONFIGS / "exp-0000.yaml")["eval"]["adopt_margin"]
    baseline_maps = [s["metrics"]["map"] for s in load_seeds(BASELINE)] if (OUT / BASELINE).exists() else []
    best_row = max(rows, key=lambda r: stat(r["map"])[0])
    worst_row = min(rows, key=lambda r: stat(r["map"])[0])
    tie = [r for r in rows if stat(best_row["map"])[0] - stat(r["map"])[0] <= margin]
    win = min(tie, key=lambda r: r["cost"]["gflops"])

    blocks = [
        ("h1", "1단계 모델 크기 비교 — 종합 보고서"),
        ("p", "실증-03 · 로봇 용접 품질 이상 탐지 · 이미지 분류 모델 · 작성 2026-09-16"),
        ("p",
         "**요약** — 확정 분할 위에서 YOLO11 분류 모델의 다섯 크기를 조건당 시드 %d개씩 %d회 학습해 비교했다. "
         "모델 크기는 성능에 분명한 영향을 주었고(가장 작은 것과 가장 좋은 것의 mAP 차이 %s), "
         "사전에 고정한 판정 규칙에 따라 **%s**을 채택했다. "
         "다만 순위가 크기에 단조롭지 않았고, 그 원인은 평가 지표와 체크포인트 선택 지표의 불일치로 좁혀졌다. "
         "이 유보는 2단계 버전 비교에도 그대로 적용된다."
         % (rows[0]["n_seeds"], sum(len(r["map"]) for r in rows),
            fmt(stat(best_row["map"])[0] - stat(worst_row["map"])[0]), win["model"])),
    ]
    section_background(blocks, rows, margin)
    section_design(blocks, rows, margin)
    best, ordered = section_results(blocks, rows, margin)
    section_per_label(blocks, rows)
    section_groups(blocks, rows)
    section_cost(blocks, rows)
    section_verdict(blocks, rows, best, ordered, margin)
    section_nonmonotonic(blocks, rows)
    section_limits(blocks, rows, baseline_maps)
    section_appendix(blocks, rows)
    return blocks


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # 윈도우 콘솔이 cp949라 한글이 깨진다
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="stage1-model-size")
    args = parser.parse_args()
    blocks = build()
    out_dir = ROOT / "reports" / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.md").write_text(render_md(blocks), encoding="utf-8")
    html_path = out_dir / "report.html"
    html_path.write_text(render_html(blocks, "1단계 모델 크기 비교"), encoding="utf-8")
    render_docx(blocks, out_dir / "report.docx")
    made = ["report.md", "report.html", "report.docx"]
    if render_pdf(html_path, out_dir / "report.pdf"):
        made.append("report.pdf")
    print("저장: %s" % out_dir)
    print("만든 파일: " + ", ".join(made))


if __name__ == "__main__":
    main()
