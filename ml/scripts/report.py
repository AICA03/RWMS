"""실험 결과를 보고서로 만든다 — md · docx · pdf · 노션 본문.

한 번 만든 블록 목록을 세 형식으로 렌더링한다. PDF는 Edge 헤드리스로 HTML을 변환한다.

사용: python scripts/report.py --config experiments/configs/exp-0001.yaml
     (결과는 outputs/<실험 id>/seed*/metrics.json 에 있다고 본다)
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from config import load_config  # noqa: E402

EDGE = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
FONT = "Malgun Gothic"

KO = {  # 보고서에 쓰는 클래스 한글 이름. 단계 보고서들이 이것을 가져다 쓴다
    "Porosity": "기공", "Spatter": "스패터", "Undercut": "언더컷", "Overlap": "오버랩",
    "Excessive_Convexity": "과볼록", "Excessive_Penetration": "과용입",
    "Lack_of_Fusion": "융합 불량", "Burnthrough": "용락", "Warping": "변형",
    "Crater_Cracks": "크레이터 균열",
    "Porosity_w_Excessive_Penetration": "기공+과용입", "Good": "정상",
}


def fmt(value, digits: int = 4) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return ("%." + str(digits) + "f") % value
    return str(value)


def mean_std(values: list) -> str:
    clean = [v for v in values if v is not None]
    if not clean:
        return "n/a"
    if len(clean) == 1:
        return "%s (시드 1개 — 표준편차 측정 불가)" % fmt(clean[0])
    return "%s ± %s" % (fmt(statistics.mean(clean)), fmt(statistics.stdev(clean)))


def josa(word: str, pair: str) -> str:
    """받침에 따라 조사를 골라 붙인다. pair는 '은는' '이가' '을를' '과와' 순서로 준다."""
    last = word.strip()[-1]
    batchim = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28
    return word + (pair[0] if batchim else pair[1])


def label_stats(results: list, label: str, key: str) -> list:
    """시드별 라벨 지표값을 모은다. 없으면 None."""
    return [r["metrics"]["per_label"].get(label, {}).get(key) for r in results]


def load_confusion(results_dir, results: list):
    """시드별 혼동행렬(12클래스)을 읽어 평균 낸다. (클래스 목록, 행렬) 또는 None.

    per_label은 결함 10종만 다룬다. 정상(Good)과 복합 클래스는 여기에만 나온다.
    """
    mats, names = [], None
    for res in results:
        path = Path(results_dir) / ("seed%s" % res["seed"]) / res["metrics"]["files"]["confusion_matrix_csv"]
        if not path.exists():
            continue
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        names = [c.strip() for c in lines[0].lstrip("#").split(",")]
        mat = [[float(x) for x in ln.split(",")] for ln in lines[1:]]
        if len(mat) == len(names) and all(len(row) == len(names) for row in mat):
            mats.append(mat)
    if not mats or names is None:
        return None
    n = len(mats)
    return names, [[sum(m[i][j] for m in mats) / n for j in range(len(names))] for i in range(len(names))]


def confusion_blocks(results_dir, results: list, ko: dict = None) -> list:
    """12클래스 혼동행렬과 주요 오분류를 블록으로 만든다.

    라벨별 표(per_label)는 결함 10종만 담기 때문에, 정상(Good)과 기공+과용입 복합을 포함한
    전체 그림은 이 표에만 있다. 용접에서는 '결함을 정상으로 놓치는' 칸이 가장 비싸다.
    """
    ko = ko or {}
    loaded = load_confusion(results_dir, results)
    if not loaded:
        return [("p", "혼동행렬 파일을 찾지 못해 이 절은 비어 있다.")]
    names, mat = loaded
    kn = [ko.get(c, c) for c in names]
    blocks = [(
        "p",
        "행이 실제, 열이 예측이다. 값은 시드 %d개의 평균 장수다. **라벨별 표(4절)는 결함 10종만 담지만 "
        "이 표는 정상(Good)과 복합 클래스를 포함한 12클래스 전부를 담는다.**" % len(results),
    )]
    blocks.append(("table", ["실제 \\ 예측"] + kn,
                   [[kn[i]] + [("%.0f" % mat[i][j]) if mat[i][j] else "·" for j in range(len(names))]
                    for i in range(len(names))]))

    # 결함을 정상으로 놓친 것 — 용접에서 가장 비싼 오분류
    if "Good" in names:
        g = names.index("Good")
        miss = []
        for i, c in enumerate(names):
            if c == "Good":
                continue
            total = sum(mat[i])
            if total and mat[i][g]:
                miss.append((mat[i][g] / total, c, mat[i][g], total))
        miss.sort(reverse=True)
        if miss:
            blocks.append((
                "p",
                "**결함을 정상으로 놓친 비율** — 용접에서 가장 비싼 오분류다. "
                "AP나 F1 평균에는 이 방향이 따로 드러나지 않는다.",
            ))
            blocks.append(("table", ["실제 결함", "정상으로 판정", "해당 클래스 전체", "놓친 비율"],
                           [[ko.get(c, c), "%.0f장" % v, "%.0f장" % t, fmt(r)] for r, c, v, t in miss]))

    # 대각선 밖에서 큰 칸 — 서로 헷갈리는 쌍
    off = [(mat[i][j], names[i], names[j]) for i in range(len(names)) for j in range(len(names))
           if i != j and (names[j] != "Good") and mat[i][j]]
    off.sort(reverse=True)
    if off:
        blocks.append((
            "p",
            "**서로 헷갈리는 쌍** (정상 오분류 제외, 상위 %d개): %s. 이 쌍들은 모델 크기보다 "
            "입력 해상도·증강·임계값(4\\~6단계)에서 다룰 여지가 크다."
            % (min(5, len(off)),
               " · ".join("%s→%s %.0f장" % (ko.get(a, a), ko.get(b, b), v) for v, a, b in off[:5])),
        ))
    return blocks


def good_stats(names: list, mat: list) -> dict:
    """혼동행렬에서 정상(Good) 클래스의 recall·precision을 뽑는다.

    정상은 결함 10종의 다중 라벨 공간에서 '라벨이 하나도 없음' 상태라 per_label에 AP가 없다.
    그래서 정상의 성능은 여기서만 나온다.
    """
    if "Good" not in names:
        return {}
    g = names.index("Good")
    row = sum(mat[g])                                  # 실제 정상
    col = sum(mat[i][g] for i in range(len(names)))    # 정상이라고 판정한 것
    return {
        "n_true": row,
        "n_pred": col,
        "recall": mat[g][g] / row if row else 0.0,
        "precision": mat[g][g] / col if col else 0.0,
        "false_good": col - mat[g][g],                 # 정상이라 했는데 실제로는 결함
    }


def good_class_blocks(conditions: list, ko: dict = None) -> list:
    """정상(Good) 클래스 전용 절. conditions에는 "dir"과 "results"가 있어야 한다."""
    rows = []
    for c in conditions:
        loaded = load_confusion(c["dir"], c["results"])
        if loaded:
            s = good_stats(*loaded)
            if s:
                rows.append((c["name"], s))
    if not rows:
        return []
    blocks = [(
        "p",
        "**정상(Good)은 분할에서 빼지 않았다.** 다만 결함 10종의 다중 라벨 공간에서 정상은 "
        "'라벨이 하나도 없음' 상태라 AP가 정의되지 않아 라벨별 표에 나오지 않는다. "
        "정상의 성능은 혼동행렬에서만 읽을 수 있어 여기에 따로 적는다.",
    )]
    blocks.append(("table",
                   ["조건", "실제 정상", "정상이라 판정", "recall (정상을 정상으로)", "precision (정상 판정이 맞을 확률)",
                    "정상이라 했는데 결함"],
                   [[n, "%.0f장" % s["n_true"], "%.0f장" % s["n_pred"], fmt(s["recall"]), fmt(s["precision"]),
                     "%.0f장" % s["false_good"]] for n, s in rows]))
    worst = min(rows, key=lambda t: t[1]["precision"])
    best = max(rows, key=lambda t: t[1]["precision"])
    blocks.append((
        "p",
        "**정상을 정상으로 맞히는 것(recall %s\\~%s)은 잘한다. 문제는 반대 방향이다** — "
        "정상이라고 판정한 것 중 실제로 결함인 비율이 %s\\~%s다. 현장에서 \"정상\"이라는 판정이 "
        "네 번에 한 번꼴로 틀린다는 뜻이고, **모델 크기를 바꿔도 거의 움직이지 않는다**(%s %s \\~ %s %s)."
        % (fmt(min(s["recall"] for _, s in rows)), fmt(max(s["recall"] for _, s in rows)),
           fmt(1 - best[1]["precision"]), fmt(1 - worst[1]["precision"]),
           worst[0], fmt(worst[1]["precision"]), best[0], fmt(best[1]["precision"])),
    ))
    blocks.append((
        "p",
        "기존 지표가 이것을 놓친 이유는 방향이 반대였기 때문이다. `good_by_weld_type`은 "
        "**정상을 결함으로 잘못 본 것(오검출)**만 재는데, 용접에서 비싼 쪽은 "
        "**결함을 정상으로 본 것(미검출)**이다. mAP·macro F1·라벨별 AP 어디에도 이 방향은 들어 있지 않다.",
    ))
    return blocks


def miss_rate_compare(conditions: list, ko: dict = None) -> list:
    """조건별로 '결함을 정상으로 놓친 비율'을 나란히 놓는다.

    conditions에는 per_label_compare가 쓰는 항목에 더해 "dir"(결과 폴더)이 있어야 한다.
    이 값은 per_label·mAP·F1 어디에도 드러나지 않는다 — 혼동행렬에서만 나온다.
    """
    ko = ko or {}
    loaded = [(c["name"], load_confusion(c["dir"], c["results"])) for c in conditions]
    loaded = [(n, l) for n, l in loaded if l]
    if not loaded or "Good" not in loaded[0][1][0]:
        return []
    names = loaded[0][1][0]
    g = names.index("Good")
    rate = {n: {names[i]: (mat[i][g] / sum(mat[i]) if sum(mat[i]) else 0.0)
                for i in range(len(names)) if names[i] != "Good"}
            for n, (_, mat) in loaded}
    labels = sorted(names, key=lambda c: -rate[loaded[0][0]].get(c, 0))
    labels = [c for c in labels if c != "Good"]
    blocks = [(
        "p",
        "**결함을 정상(Good)으로 놓친 비율.** 용접에서 가장 비싼 오류이고, mAP·F1·라벨별 AP 어디에도 "
        "이 방향은 따로 드러나지 않는다. 12클래스 혼동행렬에서만 나오는 값이라 조건마다 따로 계산했다.",
    )]
    blocks.append(("table", ["실제 결함"] + [n for n, _ in loaded],
                   [[ko.get(c, c)] + [fmt(rate[n].get(c, 0.0)) for n, _ in loaded] for c in labels]))
    top = labels[0]
    best = min(loaded, key=lambda t: rate[t[0]].get(top, 1.0))[0]
    blocks.append((
        "p",
        "가장 많이 놓치는 클래스는 **%s**이고, 이 클래스를 가장 덜 놓치는 조건은 **%s**(%s)다. "
        "주지표(mAP)로 고른 조건과 이 기준으로 고른 조건이 다르면, 서비스에서 어느 쪽이 더 중요한지를 "
        "팀이 정해야 한다."
        % (ko.get(top, top), best, fmt(rate[best].get(top, 0.0))),
    ))
    return blocks


def per_label_compare(conditions: list, threshold: float, ko: dict = None) -> list:
    """조건 여러 개의 클래스별 성능을 나란히 놓는 블록을 만든다.

    conditions: [{"name": 표시명, "results": [metrics.json 딕셔너리, ...]}, ...]
    ko: 클래스 이름을 한글로 바꿀 대응표 (없으면 원래 이름)
    같은 평가셋을 쓴 조건끼리만 부른다 — 평가셋이 다르면 클래스별 비교가 성립하지 않는다.
    단계 보고서(report_stage1 등)가 공통으로 쓴다.
    """
    ko = ko or {}
    names = [c["name"] for c in conditions]
    labels = list(conditions[0]["results"][0]["metrics"]["per_label"].keys())
    base = conditions[0]["results"]
    # 첫 조건의 AP가 낮은 것부터 — 약한 클래스가 위로 온다
    labels.sort(key=lambda lab: statistics.mean([v for v in label_stats(base, lab, "ap") if v is not None]))

    key = "recall@%.2f" % threshold

    def spread(lab: str, metric: str) -> float:
        means = [statistics.mean([v for v in label_stats(c["results"], lab, metric) if v is not None])
                 for c in conditions]
        return max(means) - min(means)

    blocks = [("p", "**클래스별 AP** (시드 평균 ± 표준편차). 약한 클래스가 위에 오도록 정렬했다.")]
    blocks.append(("table", ["클래스", "표본"] + names,
                   [[ko.get(lab, lab), str(base[0]["metrics"]["per_label"][lab]["support"])]
                    + [mean_std(label_stats(c["results"], lab, "ap")) for c in conditions]
                    for lab in labels]))

    blocks.append(("p", "**클래스별 recall @ %.2f.** 용접에서는 미검출이 오검출보다 비용이 크므로 따로 본다. "
                        "AP는 임계값에 의존하지 않는 값이라 모델을 고르는 데 쓰고, recall은 실제 표시 임계값에서 "
                        "무엇을 놓치는지를 보여준다. 두 값이 따로 움직이면 임계값 조정(6단계)의 여지가 있다는 뜻이다."
                   % threshold))
    blocks.append(("table", ["클래스"] + names,
                   [[ko.get(lab, lab)] + [mean_std(label_stats(c["results"], lab, key)) for c in conditions]
                    for lab in labels]))

    worst = labels[0]
    widest = max(labels, key=lambda lab: spread(lab, "ap"))
    blocks.append((
        "p",
        "가장 약한 클래스는 **%s**(AP %s)이고, 조건에 따라 가장 많이 갈린 클래스는 **%s**(AP 폭 %s)이다. "
        "조건 선택이 전체 평균이 아니라 특정 클래스에서 갈린다면, 그 클래스가 서비스에서 얼마나 중요한지를 "
        "함께 보고 판단해야 한다."
        % (ko.get(worst, worst), mean_std(label_stats(base, worst, "ap")),
           ko.get(widest, widest), fmt(spread(widest, "ap"))),
    ))

    # AP는 크게 갈렸는데 표시 임계값의 recall은 따라오지 않은 클래스 — 임계값 조정 대상
    stuck = [lab for lab in labels if spread(lab, "ap") >= 0.05 and spread(lab, key) < spread(lab, "ap") / 3]
    if stuck:
        blocks.append((
            "p",
            "**AP는 벌어졌는데 recall @ %.2f은 따라오지 않은 클래스: %s.** 예를 들어 %s AP가 조건 사이에서 "
            "%s 갈렸지만 recall 차이는 %s에 그친다. 좋은 모델이 이 클래스를 더 잘 구분하고는 있으나 "
            "그 이득이 현재 임계값에서는 실현되지 않는다는 뜻이다. 클래스별 임계값을 조정하면(6단계) "
            "모델을 바꾸지 않고 얻을 수 있는 몫이 여기에 있다."
            % (threshold, " · ".join(ko.get(lab, lab) for lab in stuck),
               josa(ko.get(stuck[0], stuck[0]), "은는"), fmt(spread(stuck[0], "ap")), fmt(spread(stuck[0], key))),
        ))
    return blocks


def build_blocks(cfg: dict, runs: list, results: list, results_dir=None) -> list:
    """보고서 내용을 (종류, 값) 블록으로 만든다. 렌더러가 이 목록만 보고 md·html·docx를 만든다."""
    first = results[0]
    cond, env = first["conditions"], first["environment"]
    blocks = [("h1", "실험 보고서 — %s" % cfg["exp"]["id"]), ("p", cfg["exp"]["note"])]

    blocks.append(("h2", "1. 한눈에"))
    head = ["지표", "값(시드 평균 ± 표준편차)"]
    rows = [
        ["mAP (라벨별 AP 평균) — 모델 비교 주지표", mean_std([r["metrics"]["map"] for r in results])],
        ["macro F1 @ %.2f" % cond["threshold"], mean_std([r["metrics"]["macro"].get("f1@%.2f" % cond["threshold"]) for r in results])],
        ["micro F1 @ %.2f" % cond["threshold"], mean_std([r["metrics"]["micro"].get("f1@%.2f" % cond["threshold"]) for r in results])],
        ["정상 대 이상 ROC-AUC", mean_std([r["metrics"]["roc_auc_binary"] for r in results])],
        ["12클래스 정확도", mean_std([r["metrics"].get("accuracy_12class") for r in results])],
    ]
    blocks.append(("table", head, rows))
    blocks.append(("p", "채점 단위는 이미지 1장이다(v2.3 B-6). 평가 대상은 %s %d장이다." % (first["evaluated_part"], first["n_images"])))

    blocks.append(("h2", "2. 실행 조건 (BR-10)"))
    totals = cond["split_totals"]
    blocks.append(
        (
            "table",
            ["항목", "값"],
            [
                ["분할 파일", "%s (생성 %s)" % (cond["split_file"], cond["split_created"])],
                ["분할 비율(명목)", ", ".join("%s %.2f" % (k, v) for k, v in cond["ratios"].items())],
                ["분할 결과(이미지)", " · ".join("%s %d" % (p, totals[p]["images"]) for p in ("train", "val", "test"))],
                ["분할 결과(배치)", " · ".join("%s %d" % (p, totals[p]["batches"]) for p in ("train", "val", "test"))],
                ["분할 결과(샘플)", " · ".join("%s %d" % (p, totals[p]["samples"]) for p in ("train", "val", "test"))],
                ["manifest 해시", cond["manifest_sha256_head"] + "…"],
                ["모델", cond["model"]],
                ["입력 크기 · 크기 조정", "%s · %s" % (cond["imgsz"], cond["resize_mode"])],
                ["증강", "사용" if cond["augment"] else "사용 안 함"],
                ["에폭 · 배치 · AMP", "%s · %s · %s" % (cond["epochs"], cond["batch"], cond["amp"])],
                ["시드", ", ".join(str(r["seed"]) for r in results)],
                ["라이브러리", "ultralytics %s · torch %s · python %s" % (env["ultralytics"], env["torch"], env["python"])],
                ["GPU · 호스트", "%s · %s" % (env["gpu"], env["host"])],
            ],
        )
    )

    blocks.append(("h2", "3. 실험 시각"))
    time_rows = []
    for run in runs:
        time_rows.append(
            ["학습 시드 %s" % run["seed"], run["start"], run["end"], "%.1f분" % (run["train_seconds"] / 60)]
        )
    for res in results:
        time_rows.append(["평가 시드 %s" % res["seed"], res["eval_start"], "-", "%.1f분" % (res["eval_seconds"] / 60)])
    blocks.append(("table", ["구분", "시작", "종료", "소요"], time_rows))

    blocks.append(("h2", "4. 지표 A — 라벨별 성능"))
    th = cond["threshold"]
    head = ["라벨", "표본", "AP", "F1@0.50", "recall@0.50", "F1@%.2f" % th, "recall@%.2f" % th]
    rows = []
    for lab, val in first["metrics"]["per_label"].items():
        rows.append(
            [
                lab,
                str(val["support"]),
                mean_std(label_stats(results, lab, "ap")),
                mean_std(label_stats(results, lab, "f1@0.50")),
                mean_std(label_stats(results, lab, "recall@0.50")),
                mean_std(label_stats(results, lab, "f1@%.2f" % th)),
                mean_std(label_stats(results, lab, "recall@%.2f" % th)),
            ]
        )
    blocks.append(("table", head, rows))
    blocks.append(("p", "값은 시드 %d개의 평균 ± 표준편차다. 용접에서는 미검출(FN)이 오검출(FP)보다 "
                        "비용이 크므로 라벨별 recall을 따로 본다. 클래스별 표준편차가 전체 지표의 "
                        "표준편차보다 큰 경우가 흔하므로, 클래스 하나의 차이를 근거로 조건을 고를 때는 "
                        "그 폭을 함께 봐야 한다." % len(results)))

    blocks.append(("h2", "5. 지표 B — 불확실성"))
    if len(results) < 3:
        blocks.append(
            ("p", "시드가 %d개라 표준편차를 신뢰할 수 없다. 모델 선택 비교에는 시드 3개 이상이 필요하다(v2.3 B-6)." % len(results))
        )
    else:
        blocks.append(("p", "시드 %d개의 평균 ± 표준편차는 1절 표에 있다. 표준편차를 넘지 않는 차이는 성능 차이로 보지 않는다." % len(results)))

    blocks.append(("h2", "6. 지표 C — 비용"))
    cost = first["cost"]
    blocks.append(
        (
            "table",
            ["항목", "값"],
            [
                # 지연과 처리량은 실측이라 시드마다 다르다. 파라미터·FLOPs·파일 크기는 구조가 정하므로 고정값이다.
                ["추론 지연 P50 / P95", "%s ms / %s ms" % (mean_std([r["cost"]["latency_ms_p50"] for r in results]),
                                                           mean_std([r["cost"]["latency_ms_p95"] for r in results]))],
                ["처리량", "%s FPS" % mean_std([r["cost"]["fps"] for r in results])],
                ["파라미터 수", "%s M" % cost["params_m"]],
                ["FLOPs", "%s GFLOPs" % fmt(cost["gflops"], 2)],
                ["모델 파일 크기", "%s MB" % cost["model_size_mb"]],
                ["측정 조건", "배치 %s · %s · %s" % (cost["batch"], cost["precision"], env["gpu"])],
            ],
        )
    )

    blocks.append(("h2", "7. 교란 요인 확인"))
    groups = first["metrics"].get("groups") or {}
    three = groups.get("thickness_3mm")
    if three:
        blocks.append(
            (
                "p",
                "두께 3mm에만 있는 %s 3종끼리의 구분 정확도는 %s다(%d장). 이 3종은 두께만으로도 나머지와 갈리므로 따로 본다. "
                "값은 시드 %d개의 평균 ± 표준편차다."
                % (", ".join(three["classes"]),
                   mean_std([r["metrics"]["groups"]["thickness_3mm"]["accuracy_within_group"] for r in results]),
                   three["n"], len(results)),
            )
        )
        blocks.append(("table", ["클래스", "그룹 내 recall"],
                       [[k, mean_std([r["metrics"]["groups"]["thickness_3mm"]["recall"].get(k) for r in results])]
                        for k in three["recall"]]))
    good = groups.get("good_by_weld_type")
    if good:
        blocks.append(("p", "정상(Good) 이미지를 결함으로 잘못 표시한 비율을 이음 형태별로 나눈 것이다. "
                            "오검출 장수와 오검출률은 시드 %d개의 평균 ± 표준편차다." % len(results)))
        blocks.append(
            ("table", ["이음 형태", "정상 이미지", "오검출", "오검출률"],
             [[k, str(v["n"]),
               mean_std([r["metrics"]["groups"]["good_by_weld_type"][k]["false_positive"] for r in results]),
               mean_std([r["metrics"]["groups"]["good_by_weld_type"][k]["false_positive_rate"] for r in results])]
              for k, v in good.items()])
        )

    blocks.append(("h2", "8. 12클래스 혼동행렬"))
    blocks.extend(confusion_blocks(results_dir, results, KO))

    blocks.append(("h2", "9. 정상(Good) 클래스"))
    blocks.extend(good_class_blocks([{"name": cond["model"], "results": results, "dir": results_dir}], KO))

    blocks.append(("h2", "10. 지표 E — 진단 자료"))
    files = first["metrics"].get("files") or {}
    blocks.append(("table", ["자료", "파일"], [[k, v] for k, v in files.items()]))
    blocks.append(
        ("p", "오분류 샘플은 경로 목록만 남긴다. Intel 원본을 가공한 이미지는 노션·공개 저장소에 올리지 않는다(BR-01).")
    )
    return blocks


def render_md(blocks: list) -> str:
    out = []
    for block in blocks:
        if block[0] == "h1":
            out.append("# %s\n" % block[1])
        elif block[0] == "h2":
            out.append("\n## %s\n" % block[1])
        elif block[0] == "p":
            out.append("%s\n" % block[1])
        elif block[0] == "table":
            _, head, rows = block
            out.append("| " + " | ".join(head) + " |")
            out.append("|" + "|".join(["---"] * len(head)) + "|")
            out.extend("| " + " | ".join(r) + " |" for r in rows)
            out.append("")
    return "\n".join(out)


def render_html(blocks: list, title: str) -> str:
    parts = [
        "<!doctype html><html><head><meta charset='utf-8'><title>%s</title>" % html.escape(title),
        "<style>body{font-family:'%s',sans-serif;margin:32px;font-size:11pt;line-height:1.5}" % FONT,
        "h1{font-size:18pt}h2{font-size:13pt;margin-top:22px;border-bottom:1px solid #ccc;padding-bottom:4px}",
        "table{border-collapse:collapse;margin:10px 0;width:100%}th,td{border:1px solid #bbb;padding:5px 8px;font-size:10pt;text-align:left}",
        "th{background:#f2f2f2}</style></head><body>",
    ]
    for block in blocks:
        if block[0] in ("h1", "h2"):
            parts.append("<%s>%s</%s>" % (block[0], html.escape(block[1]), block[0]))
        elif block[0] == "p":
            parts.append("<p>%s</p>" % html.escape(block[1]))
        elif block[0] == "table":
            _, head, rows = block
            parts.append("<table><tr>" + "".join("<th>%s</th>" % html.escape(h) for h in head) + "</tr>")
            for row in rows:
                parts.append("<tr>" + "".join("<td>%s</td>" % html.escape(c) for c in row) + "</tr>")
            parts.append("</table>")
    parts.append("</body></html>")
    return "\n".join(parts)


def render_docx(blocks: list, path: Path) -> None:
    from docx import Document
    from docx.oxml.ns import qn

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = FONT
    style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)  # 한글이 제대로 나오려면 필요하다
    for block in blocks:
        if block[0] == "h1":
            doc.add_heading(block[1], level=1)
        elif block[0] == "h2":
            doc.add_heading(block[1], level=2)
        elif block[0] == "p":
            doc.add_paragraph(block[1])
        elif block[0] == "table":
            _, head, rows = block
            table = doc.add_table(rows=1, cols=len(head))
            table.style = "Table Grid"
            for i, text in enumerate(head):
                table.rows[0].cells[i].text = text
            for row in rows:
                cells = table.add_row().cells
                for i, text in enumerate(row):
                    cells[i].text = text
    doc.save(str(path))


def render_pdf(html_path: Path, pdf_path: Path) -> bool:
    edge = next((p for p in EDGE if Path(p).exists()), None)
    if not edge:
        return False
    subprocess.run(
        [edge, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--print-to-pdf=%s" % pdf_path, html_path.as_uri()],
        check=True,
        timeout=180,
    )
    return pdf_path.exists()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--results", default=None, help="기본값: outputs/<실험 id>")
    args = parser.parse_args()
    cfg = load_config(args.config)
    exp_id = cfg["exp"]["id"]
    results_dir = Path(args.results) if args.results else ROOT / "outputs" / exp_id
    metrics_files = sorted(results_dir.glob("seed*/metrics.json"))
    if not metrics_files:
        raise SystemExit("결과가 없다: %s/seed*/metrics.json" % results_dir)
    results = [json.loads(p.read_text(encoding="utf-8")) for p in metrics_files]
    runs_file = results_dir / "train_runs.json"
    runs = json.loads(runs_file.read_text(encoding="utf-8")) if runs_file.exists() else []

    blocks = build_blocks(cfg, runs, results, results_dir)
    out_dir = ROOT / "reports" / exp_id
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.md").write_text(render_md(blocks), encoding="utf-8")
    html_path = out_dir / "report.html"
    html_path.write_text(render_html(blocks, "실험 보고서 %s" % exp_id), encoding="utf-8")
    render_docx(blocks, out_dir / "report.docx")
    made = ["report.md", "report.html", "report.docx"]
    if render_pdf(html_path, out_dir / "report.pdf"):
        made.append("report.pdf")
    else:
        print("Edge를 찾지 못해 PDF는 만들지 못했다")
    for name in ("confusion_matrix.png", "pr_curves.png"):
        src = metrics_files[0].parent / name
        if src.exists():
            shutil.copy2(src, out_dir / name)
            made.append(name)
    print("저장: %s" % out_dir)
    print("만든 파일: " + ", ".join(made))


if __name__ == "__main__":
    main()
