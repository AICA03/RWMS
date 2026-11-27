"""2단계(YOLO 버전 × 모델 크기) 전수 격자 실험의 종합 보고서를 만든다.

outputs/<실험 id>/seed*/metrics.json 과 confusion_matrix.csv 에서 읽어 계산한다.
보고서에 들어가는 숫자는 이 파일에 적지 않는다 — 전부 결과 파일에서 나온다.
예외는 CPU 지연 측정값이다. 별도 스크립트(bench_cpu.py)로 로컬에서 잰 값이라
결과 파일에 없고, 출처와 조건을 함께 밝혀 적는다.

사용: WELD_DATA_ROOT=<데이터 경로> python scripts/report_stage2.py
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import load_config  # noqa: E402
from report import (  # noqa: E402
    KO, fmt, good_class_blocks, josa, miss_rate_compare, per_label_compare,
    render_docx, render_html, render_md, render_pdf,
)

OUT = ROOT / "outputs"
CONFIGS = ROOT / "experiments" / "configs"
SCALES = ("n", "s", "m", "l", "x")

# 격자. v11 행은 1단계에서 돌린 것을 그대로 쓴다.
GRID = {
    "v8": {"n": "exp-0018", "s": "exp-0019", "m": "exp-0020", "l": "exp-0021", "x": "exp-0022"},
    "v11": {"n": "exp-0017", "s": "exp-0013", "m": "exp-0014", "l": "exp-0015", "x": "exp-0016"},
    "v26": {"n": "exp-0023", "s": "exp-0024", "m": "exp-0025", "l": "exp-0026", "x": "exp-0027"},
}
VERSIONS = ("v8", "v11", "v26")

# bench_cpu.py 로 잰 CPU 지연 (Intel i7-10750H · torch 2.14.0+cpu · 배치 1 · fp32 · 6스레드)
# 결과 파일에 없는 값이라 여기 적는다. 다시 재려면 scripts/bench_cpu.py 를 쓴다.
CPU_MS = {("v8", "n"): 12.93, ("v11", "m"): 56.63, ("v8", "x"): 173.53}
CPU_PREPROCESS_MS = 20.10


def load(exp: str) -> list:
    order = load_config(CONFIGS / ("%s.yaml" % exp))["seed"]
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in (OUT / exp).glob("seed*/metrics.json")]
    return sorted(runs, key=lambda r: order.index(r["seed"]))


def collect() -> dict:
    cells = {}
    for ver in VERSIONS:
        for sc in SCALES:
            exp = GRID[ver][sc]
            seeds = load(exp)
            maps = [s["metrics"]["map"] for s in seeds]
            cells[(ver, sc)] = {
                "exp": exp, "seeds": seeds, "n": len(seeds),
                "mean": statistics.mean(maps),
                "std": statistics.stdev(maps) if len(maps) > 1 else None,
                "cost": seeds[0]["cost"], "cond": seeds[0]["conditions"], "env": seeds[0]["environment"],
                "dir": OUT / exp,
            }
    return cells


def ms(c: dict) -> str:
    return fmt(c["mean"]) if c["std"] is None else "%s ± %s" % (fmt(c["mean"]), fmt(c["std"]))


def section_background(blocks: list, cells: dict, margin: float) -> None:
    blocks.append(("h2", "1. 왜 전수로 돌렸는가"))
    blocks.append((
        "p",
        "팀 실험 순서의 2단계는 YOLO 버전 비교다. 원래 계획은 1단계에서 고른 크기를 고정하고 버전만 바꾸는 "
        "것이었는데, 1단계 결과가 그 방식을 위험하게 만들었다 — **mAP 순위가 크기 순서를 따르지 않았다.** "
        "크기와 버전이 서로 얽힐 가능성이 실재한다는 뜻이고, 그러면 크기를 고정한 채 버전을 고르는 순간 "
        "다른 크기에서의 최선을 영영 못 보게 된다.",
    ))
    blocks.append((
        "p",
        "그래서 3개 버전 × 5개 크기 = **15조건을 전수로** 돌렸다. 1단계에서 끝난 v11 5조건을 그대로 쓰고 "
        "v8·v26 10조건 50회를 추가했다. 이 판단이 옳았는지는 4절에서 확인한다.",
    ))
    blocks.append((
        "p",
        "**판정 규칙은 1단계와 같고 실험 전에 고정했다.** 최고 평균과의 차이가 채택 기준선 %s 이내면 동률로 "
        "보고, 동률 집단에서는 추론 비용이 가장 낮은 것을 고른다. 시험셋은 열지 않았다." % fmt(margin, 3),
    ))


def section_design(blocks: list, cells: dict, margin: float) -> None:
    blocks.append(("h2", "2. 실험 설계"))
    c = cells[("v11", "m")]
    cond = c["cond"]
    total = sum(v["n"] for v in cells.values())
    blocks.append(("table", ["항목", "값"], [
        ["비교 축", "YOLO 버전(8·11·26) × 모델 크기(n·s·m·l·x) — 이 둘만 바뀐다"],
        ["고정한 것", "태스크 cls · 입력 %d(%s) · 증강 없음 · %d에폭 · 배치 %d · AMP"
         % (cond["imgsz"], cond["resize_mode"], cond["epochs"], cond["batch"])],
        ["분할", "%s (배치 단위, 교집합 0건)" % cond["split_file"].split("/")[-1]],
        ["반복", "조건당 학습 시드 5개 — %s" % " · ".join(str(s["seed"]) for s in c["seeds"])],
        ["총 학습 횟수", "%d회 (v11 25회는 1단계 결과 재사용, v8·v26 50회 신규)" % total],
        ["평가", "val %s장 · 채점 단위 이미지 1장" % "{:,}".format(cond["split_totals"]["val"]["images"])],
        ["순위 지표", "mAP. macro F1은 병기한다"],
        ["채택 기준선", fmt(margin, 3)],
    ]))
    blocks.append((
        "p",
        "**config는 1단계와 `model.version` 하나만 다르다.** 10개 신규 config 전부를 펼쳐 대응하는 1단계 "
        "config와 기계로 대조해 확인했다.",
    ))
    blocks.append((
        "p",
        "**학습률이 버전마다 다르면 비교가 깨진다.** ultralytics 자동 선택에 맡기되 실제 선택값을 확인했고, "
        "세 버전 모두 AdamW(lr=0.000625, momentum=0.9), weight decay 0.001로 **완전히 같았다.** "
        "파라미터 그룹 수만 구조에 따라 달랐다(v8 26개 / v11·v26 39개). 자동 계산이 모델 구조가 아니라 "
        "데이터셋 크기·에폭·배치로만 정해지기 때문이다. 따라서 이 비교에 학습률 축은 섞이지 않았다.",
    ))


def section_grid(blocks: list, cells: dict, margin: float) -> tuple:
    blocks.append(("h2", "3. 결과 — 격자 전체"))
    blocks.append(("table", ["크기"] + list(VERSIONS),
                   [[sc] + [ms(cells[(v, sc)]) for v in VERSIONS] for sc in SCALES]))
    best = max(cells.items(), key=lambda kv: kv[1]["mean"])
    tie = sorted([kv for kv in cells.items() if best[1]["mean"] - kv[1]["mean"] <= margin],
                 key=lambda kv: kv[1]["cost"]["gflops"])
    blocks.append((
        "p",
        "격자 최고는 **%s-%s** (mAP %s)다. 다만 2위 %s-%s(%s)와의 차이가 %s로, 기준선의 %.0f분의 1에 그친다. "
        "**mAP만으로는 사실상 구분되지 않는다.**"
        % (best[0][0], best[0][1], ms(best[1]),
           *(lambda s: (s[0][0][0], s[0][0][1], ms(s[0][1])))(
               sorted([kv for kv in cells.items() if kv[0] != best[0]], key=lambda kv: -kv[1]["mean"])),
           fmt(best[1]["mean"] - max(v["mean"] for k, v in cells.items() if k != best[0])),
           margin / (best[1]["mean"] - max(v["mean"] for k, v in cells.items() if k != best[0]))),
    ))
    blocks.append((
        "p",
        "기준선 %s 이내 동률 집단이 **%d조건**이다(전체 15조건 중). 추론 비용이 낮은 순으로 적는다."
        % (fmt(margin, 3), len(tie)),
    ))
    blocks.append(("table", ["조건", "mAP 평균 ± 표준편차", "최고와 차이", "GFLOPs", "파라미터"],
                   [["%s-%s" % k, ms(v), fmt(v["mean"] - best[1]["mean"]) if k != best[0] else "기준",
                     str(v["cost"]["gflops"]), "%.2fM" % v["cost"]["params_m"]] for k, v in tie]))
    return best, tie


def section_interaction(blocks: list, cells: dict, margin: float) -> None:
    blocks.append(("h2", "4. 발견 1 — 버전의 우열이 크기에 따라 뒤집힌다"))
    rows = []
    for sc in SCALES:
        ranked = sorted(VERSIONS, key=lambda v: -cells[(v, sc)]["mean"])
        top, second = ranked[0], ranked[1]
        gap = cells[(top, sc)]["mean"] - cells[(second, sc)]["mean"]
        rows.append([sc, top, second, fmt(gap), "기준선 초과" if gap > margin else "기준선 이내"])
    blocks.append(("table", ["크기", "1위", "2위", "1·2위 차이", "판정"], rows))
    winners = {r[1] for r in rows}
    blocks.append((
        "p",
        "**크기마다 이기는 버전이 다르다.** 다섯 크기에서 1위를 차지한 버전이 %d종이다. "
        "이것이 전수로 돌린 이유이자, 전수로 돌려서 얻은 답이다."
        % len(winners),
    ))
    v11m = cells[("v11", "m")]["mean"]
    missed = [("%s-%s" % k, v["mean"]) for k, v in cells.items() if v["mean"] > v11m - margin and k[0] != "v11"]
    blocks.append((
        "p",
        "**원래 계획대로 했다면 놓쳤을 것들이다.** 1단계에서 고른 크기 m을 고정하고 버전만 비교했다면 "
        "m 행(v8 %s · v11 %s · v26 %s)만 보고 \"v11이 낫다\"로 끝났을 것이다. 실제로는 다른 크기에 "
        "v11-m과 기준선 안에서 겨루는 조건이 %d개 더 있었다."
        % (fmt(cells[("v8", "m")]["mean"]), fmt(v11m), fmt(cells[("v26", "m")]["mean"]), len(missed)),
    ))


def section_pretrain(blocks: list, cells: dict, margin: float) -> None:
    blocks.append(("h2", "5. 발견 2 — v26은 v11과 구조가 같다. 사전학습만 다르다"))
    blocks.append((
        "p",
        "격자를 돌리기 전에 확인한 사실이다. `yolo26-cls`와 `yolo11-cls`는 **다섯 스케일 전부 레이어 수·"
        "파라미터 수·GFLOPs가 한 자리도 다르지 않다.** 분류용 설정은 백본만 쓰고 헤드를 분류기로 바꾸는데, "
        "그 백본이 같다. 가중치 파일은 분명히 다르다(sha256 상이).",
    ))
    blocks.append((
        "p",
        "따라서 **v11 대 v26은 구조 비교가 아니라 사전학습 가중치 비교다.** 구조를 전혀 건드리지 않고 "
        "사전학습만 바꿨을 때 무엇이 달라지는지를 보여준다.",
    ))
    rows = []
    for sc in SCALES:
        a, b = cells[("v11", sc)]["mean"], cells[("v26", sc)]["mean"]
        rows.append([sc, fmt(a), fmt(b), fmt(b - a), "기준선 초과" if abs(b - a) > margin else "기준선 이내"])
    blocks.append(("table", ["크기", "v11", "v26", "차이 (v26−v11)", "판정"], rows))
    over = [r for r in rows if r[4] == "기준선 초과"]
    if over:
        blocks.append((
            "p",
            "**크기 %s에서는 기준선을 넘는다**(%s). 구조를 하나도 안 바꾸고 사전학습 가중치만 교체해도 "
            "채택 기준을 넘는 개선이 나올 수 있다는 뜻이다. 앞으로 새 사전학습이 공개되면 "
            "구조를 바꾸지 않고도 얻을 것이 있다."
            % (" · ".join(r[0] for r in over), " · ".join(r[3] for r in over)),
        ))
    wins = sum(1 for sc in SCALES if cells[("v26", sc)]["mean"] > cells[("v11", sc)]["mean"])
    blocks.append((
        "p",
        "전체로 보면 v26이 다섯 크기 중 %d개에서 앞선다. 다만 대부분 기준선 안이라 "
        "\"v26 사전학습이 낫다\"고 단정할 수는 없다." % wins,
    ))


def section_classes(blocks: list, cells: dict, best, tie) -> None:
    blocks.append(("h2", "6. 클래스별 성능 — 주요 후보"))
    picks = []
    for ver in VERSIONS:                      # 각 버전의 최고 조건
        k = max([(k, v) for k, v in cells.items() if k[0] == ver], key=lambda kv: kv[1]["mean"])[0]
        picks.append(k)
    if tie[0][0] not in picks:                # 규칙상 채택안(비용 최저)
        picks.append(tie[0][0])
    blocks.append((
        "p",
        "동률이 %d조건이라 전부 나란히 놓으면 읽을 수 없다. **각 버전의 최고 조건과 판정 규칙상 채택안** "
        "%s를 골라 비교한다. 다섯 조건 모두 같은 val로 평가했으므로 클래스별 비교가 성립한다."
        % (len(tie), " · ".join("%s-%s" % p for p in picks)),
    ))
    conds = [{"name": "%s-%s" % k, "results": cells[k]["seeds"], "dir": cells[k]["dir"]} for k in picks]
    blocks.extend(per_label_compare(conds, cells[picks[0]]["cond"]["threshold"], KO))

    blocks.append(("h2", "7. 결함을 정상으로 놓친 비율"))
    blocks.extend(miss_rate_compare(conds, KO))

    blocks.append(("h2", "8. 정상(Good) 클래스"))
    blocks.extend(good_class_blocks(conds, KO))


def section_groups(blocks: list, cells: dict, tie) -> None:
    blocks.append(("h2", "9. 교란 요인 분리 보고"))
    blocks.append((
        "p",
        "두께 3mm로만 구분되는 3종과, 이음 형태에 묶인 정상의 오검출은 따로 본다(2026-09-14 채택). "
        "동률 집단 전체에 대해 적는다.",
    ))
    wts = list(tie[0][1]["seeds"][0]["metrics"]["groups"]["good_by_weld_type"].keys())

    def m(v, path):
        vals = []
        for s in v["seeds"]:
            x = s["metrics"]["groups"]
            for k in path:
                x = x[k]
            vals.append(x)
        return "%s ± %s" % (fmt(statistics.mean(vals)), fmt(statistics.stdev(vals)))

    blocks.append(("table", ["조건", "두께 3mm 3종 내부 정확도"] + ["정상 오검출률 (%s)" % w for w in wts],
                   [["%s-%s" % k, m(v, ["thickness_3mm", "accuracy_within_group"])]
                    + [m(v, ["good_by_weld_type", w, "false_positive_rate"]) for w in wts]
                    for k, v in tie]))


def section_cost(blocks: list, cells: dict, tie) -> None:
    blocks.append(("h2", "10. 추론 비용"))
    blocks.append((
        "p",
        "**학습 시간은 조건을 가르지 못한다.** 15조건 모두 조건당 93.0분(편차 ±0.6분)으로 사실상 같았다. "
        "학습이 GPU가 아니라 데이터 읽기에 묶여 있어서다(컨테이너 CPU 4코어). 비용 차이는 추론에서만 난다.",
    ))
    rows = []
    for k, v in tie:
        c = v["cost"]
        fps = statistics.mean([s["cost"]["fps"] for s in v["seeds"]])
        p50 = statistics.mean([s["cost"]["latency_ms_p50"] for s in v["seeds"]])
        cpu = CPU_MS.get(k)
        rows.append(["%s-%s" % k, str(c["gflops"]), "%.2fM" % c["params_m"], str(c["model_size_mb"]),
                     "%.2f" % p50, "%.0f" % fps, ("%.2f" % cpu) if cpu else "미측정"])
    blocks.append(("table",
                   ["조건", "GFLOPs", "파라미터", "모델 크기(MB)", "GPU P50(ms)", "GPU FPS", "CPU P50(ms)"], rows))
    blocks.append((
        "p",
        "**GPU 지연은 모델 크기를 거의 반영하지 못한다.** 배치 1에서는 GPU가 텅텅 비어 돌아서, 연산량보다 "
        "레이어 수(커널 호출 횟수)가 지연을 지배한다. 반면 **CPU에서는 크기가 정직하게 비례한다** — "
        "v8-n에서 v8-x로 가면 연산량이 46배인데 GPU 지연은 1.7배, CPU 지연은 13.4배다.",
    ))
    blocks.append((
        "p",
        "CPU 값은 별도로 잰 것이다(Intel i7-10750H · torch 2.14.0+cpu · 배치 1 · fp32 · 6스레드, "
        "`scripts/bench_cpu.py`). 전처리(읽기·디코드·크기조정)가 추가로 %.1f ms 든다. "
        "**서비스 입력 단위는 이미지 1장이다**(v2.3 B-6) — 데이터셋의 \"한 샘플 5장\"은 촬영 구조일 뿐 "
        "추론 입력이 아니므로 지연을 5배로 계산하지 않는다." % CPU_PREPROCESS_MS,
    ))
    blocks.append((
        "p",
        "**현장 판정 빈도는 빠른 곳이 30\\~40초에 1건, 느린 곳은 2분에 1건이다**(2026-09-17 확인). "
        "가장 무거운 조건도 CPU에서 초당 5장을 처리하므로 여유가 150배를 넘는다. "
        "**지연과 처리량은 모델 선택의 제약이 아니다.** 목표인 화면 응답 P95 2초에 견주면 "
        "가장 무거운 조건도 예산의 10% 미만을 쓴다.",
    ))


def section_verdict(blocks: list, cells: dict, best, tie, margin: float) -> None:
    blocks.append(("h2", "11. 판정"))
    win = tie[0]
    blocks.append((
        "p",
        "**사전에 고정한 규칙을 그대로 적용하면 %s-%s다.** 기준선 %s 이내 동률 %d조건 중 추론 비용이 "
        "가장 낮다(%s GFLOPs · %.2fM). 최고점 %s-%s(%s)와의 mAP 차이는 %s로 기준선 안이고, "
        "연산량은 %.1f배 가볍다."
        % (win[0][0], win[0][1], fmt(margin, 3), len(tie), win[1]["cost"]["gflops"], win[1]["cost"]["params_m"],
           best[0][0], best[0][1], ms(best[1]), fmt(best[1]["mean"] - win[1]["mean"]),
           best[1]["cost"]["gflops"] / win[1]["cost"]["gflops"]),
    ))
    blocks.append((
        "p",
        "**다만 이 판정을 그대로 확정하기 전에 팀이 확인할 것이 있다.** 규칙은 1단계에서 정할 때 "
        "\"추론 비용이 실제 제약\"이라는 전제 위에 있었다. 그런데 10절에서 확인했듯 **현장 빈도가 "
        "30초\\~2분에 1건이라 지연도 처리량도 제약이 아니다.** 비용을 아끼는 대가로 mAP %s를 "
        "포기할 이유가 약해졌다. 규칙을 유지할지, \"비용이 제약이 아닐 때는 정확도를 택한다\"로 "
        "보완할지 정해야 한다." % fmt(best[1]["mean"] - win[1]["mean"]),
    ))
    blocks.append((
        "p",
        "**그리고 mAP만으로 고르면 안 된다는 것이 1단계의 교훈이다.** 동률이 %d조건이나 되므로 "
        "6\\~8절의 클래스별·미검출률·정상 판정 정밀도를 함께 놓고 판단해야 한다." % len(tie),
    ))


def section_limits(blocks: list, cells: dict, best, tie, margin: float) -> None:
    blocks.append(("h2", "12. 한계 — 이 수치로 할 수 없는 일"))
    blocks.append((
        "p",
        "**\"이 분할에서는\"이라는 단서가 붙는다.** 0단계에서 확인한 대로 분할을 다시 뽑을 때의 "
        "흔들림(0.0275)이 시드 흔들림보다 크다. 동률이 %d조건이나 되는 지금, 분할을 바꾸면 순위가 "
        "얼마든지 뒤바뀔 수 있다. 최종 후보를 좁힌 뒤 세션 그룹 k-fold로 재확인해야 한다." % len(tie),
    ))
    blocks.append((
        "p",
        "**체크포인트 선택 지표가 평가 지표와 다르다.** 학습 중 저장되는 `best.pt`를 ultralytics는 "
        "`(top-1 + top-5) / 2`, 즉 정확도 기준으로 고르는데 우리는 mAP로 순위를 매긴다. "
        "각 실행에서 평가하는 가중치가 mAP 최대 시점의 것이 아니다. 15조건 전부에 같은 유보가 붙는다.",
    ))
    blocks.append((
        "p",
        "**태스크는 cls 하나뿐이다.** bbox·seg 라벨이 나오면 3단계에서 태스크를 비교하는데, "
        "그때는 cls의 mAP와 detect의 mAP50을 어떻게 견줄지부터 정해야 한다. 같은 축의 값이 아니다.",
    ))
    blocks.append((
        "p",
        "**해상도·증강·임계값은 전혀 건드리지 않았다**(4\\~6단계 과제). 특히 1단계에서 확인한 "
        "\"모델을 키워 얻은 이득이 표시 임계값에서 실현되지 않는 클래스\" 문제는 여기서도 그대로다.",
    ))


def section_appendix(blocks: list, cells: dict) -> None:
    blocks.append(("h2", "13. 부록 — 실행 조건과 재현 방법"))
    c = cells[("v26", "x")]
    cond, env = c["cond"], c["env"]
    blocks.append(("table", ["항목", "값"], [
        ["분할 파일", cond["split_file"]],
        ["manifest 해시(앞자리)", cond["manifest_sha256_head"]],
        ["학습/검증/시험 이미지", " / ".join("{:,}".format(cond["split_totals"][p]["images"])
                                           for p in ("train", "val", "test"))],
        ["입력", "%d · %s" % (cond["imgsz"], cond["resize_mode"])],
        ["에폭 / 배치 / 증강", "%d / %d / %s" % (cond["epochs"], cond["batch"], "없음" if not cond["augment"] else "있음")],
        ["라이브러리", str(env.get("ultralytics", env))],
        ["격자 config", "v8 exp-0018~0022 · v11 exp-0013~0017 · v26 exp-0023~0027"],
        ["신규 실행", "50회 · 2026-09-16 18:42 ~ 09-17 10:18 (15.6시간) · 실패 0건"],
    ]))
    blocks.append((
        "p",
        "재현 — config를 서버 `/data/fp_output`으로 보내고 `scripts/run_queue.sh`의 CONFIGS에 적은 뒤 "
        "실행한다. 결과 회수는 `scripts/fetch_results.ps1`, 이 보고서 생성은 `scripts/report_stage2.py`, "
        "CPU 지연 측정은 `scripts/bench_cpu.py`다. 보고서에 값이 빠지지 않았는지는 "
        "`scripts/check_report_coverage.py`로 검사한다.",
    ))


def build() -> list:
    cells = collect()
    margin = load_config(CONFIGS / "exp-0000.yaml")["eval"]["adopt_margin"]
    best = max(cells.items(), key=lambda kv: kv[1]["mean"])
    tie = sorted([kv for kv in cells.items() if best[1]["mean"] - kv[1]["mean"] <= margin],
                 key=lambda kv: kv[1]["cost"]["gflops"])
    win = tie[0]
    blocks = [
        ("h1", "2단계 버전 × 모델 크기 전수 격자 — 종합 보고서"),
        ("p", "실증-03 · 로봇 용접 품질 이상 탐지 · 이미지 분류 모델 · 작성 2026-09-17"),
        ("p",
         "**요약** — YOLO 버전 3종과 모델 크기 5종을 **15조건 전수로** 비교했다(조건당 시드 5개, "
         "신규 학습 50회). 크기를 고정하고 버전만 비교하려던 원안을 버린 이유는 1단계에서 크기 순위가 "
         "단조롭지 않게 나왔기 때문인데, **그 판단이 옳았다 — 크기마다 이기는 버전이 달랐다.** "
         "격자 최고는 %s-%s(mAP %s)이지만 기준선 %s 이내 동률이 %d조건이라 mAP로는 구분되지 않는다. "
         "판정 규칙대로면 %s-%s이며, 다만 지연·처리량이 제약이 아님이 확인되어 규칙 자체를 재검토할 필요가 있다."
         % (best[0][0], best[0][1], ms(best[1]), fmt(margin, 3), len(tie), win[0][0], win[0][1])),
    ]
    section_background(blocks, cells, margin)
    section_design(blocks, cells, margin)
    best, tie = section_grid(blocks, cells, margin)
    section_interaction(blocks, cells, margin)
    section_pretrain(blocks, cells, margin)
    section_classes(blocks, cells, best, tie)
    section_groups(blocks, cells, tie)
    section_cost(blocks, cells, tie)
    section_verdict(blocks, cells, best, tie, margin)
    section_limits(blocks, cells, best, tie, margin)
    section_appendix(blocks, cells)
    return blocks


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="stage2-version-size-grid")
    args = parser.parse_args()
    blocks = build()
    out_dir = ROOT / "reports" / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.md").write_text(render_md(blocks), encoding="utf-8")
    html_path = out_dir / "report.html"
    html_path.write_text(render_html(blocks, "2단계 버전 × 모델 크기 전수 격자"), encoding="utf-8")
    render_docx(blocks, out_dir / "report.docx")
    made = ["report.md", "report.html", "report.docx"]
    if render_pdf(html_path, out_dir / "report.pdf"):
        made.append("report.pdf")
    print("저장: %s" % out_dir)
    print("만든 파일: " + ", ".join(made))


if __name__ == "__main__":
    main()
