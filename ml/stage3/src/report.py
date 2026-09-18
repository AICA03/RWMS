"""3단계 — 보고서(md)를 만든다. 잰 값은 전부 싣는다.

읽는 것은 전부 JSON 이다. 모델을 다시 돌리지 않으므로, 보고서의 숫자와 그림이
같은 예측에서 나온다는 것이 보장된다.

없는 조각은 "미완료"로 표시하고 넘어간다 — 학습이 도는 중에도 중간 보고서를
만들 수 있어야 하기 때문이다.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

NAMES = {
    "A-detect": "A · 검출 (yolo11s)",
    "B-seg": "B · 세그멘테이션 (yolo11s-seg)",
    "C-base": "C · 분류 기본형 (yolo11s-cls, 12클래스 softmax)",
    "D-head": "D · 분류 헤드변경형 (yolo11s-cls, 10헤드 sigmoid)",
    "ref-v26x": "참고 · v26-x (격자 최고)",
    "ref-v11m": "참고 · v11-m (1단계 채택본)",
}
JUDGED = ["A-detect", "B-seg", "C-base", "D-head"]


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def sec(title: str) -> str:
    return f"\n\n## {title}\n"


def axis1_table(d: dict) -> str:
    if not d:
        return "_미완료 — 축 1 채점 결과가 아직 없다._\n"
    out = ["| 후보 | 표본 | ROC-AUC | AP | 반복 | 반복 AP 평균 ± 표준편차 |",
           "|---|---:|---:|---:|---|---:|"]
    for key in list(NAMES):
        e = d["entries"].get(key)
        if not e:
            continue
        mark = "**" if key in JUDGED else ""
        out.append(f"| {mark}{NAMES[key]}{mark} | {e['n']} | {e['roc_auc']:.4f} | {e['ap']:.4f} | "
                   f"{e['repeat_kind']} {e['n_repeats']}개 | {e['ap_repeat_mean']} ± {e['ap_repeat_std']} |")
    out.append("")
    out.append("참고선(ref-*)은 **판정에 쓰지 않는다.** 백본 통일 조건(C)이 분류 채널의 "
               "어느 지점인지 보이기 위한 것이다.")
    return "\n".join(out)


def axis1_thresholds(d: dict) -> str:
    if not d:
        return ""
    out = ["\n### 임계값별 — 미검출률과 정상 오탐\n",
           "| 후보 | 임계값 | 재현율 | 정밀도 | F1 | 미검출률 | 정상 오탐 |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for key in JUDGED:
        e = d["entries"].get(key)
        if not e:
            continue
        for thr, m in e["thresholds"].items():
            out.append(f"| {NAMES[key].split(' · ')[0]} | {thr} | {m['recall']:.4f} | "
                       f"{m['precision']:.4f} | {m['f1']:.4f} | {m['miss_rate']:.4f} | "
                       f"{m['good_fp_rate']:.4f} |")
    return "\n".join(out)


def axis3_table(d: dict, label: str) -> str:
    if not d:
        return f"_미완료 — {label} 위치 채점 결과가 아직 없다._\n"
    out = [f"\n### {label}\n",
           "| conf | 재현율 | 정밀도 | F1 | 장당 오탐 | 정상 판재 오탐 | 조각 간 표준편차 |",
           "|---:|---:|---:|---:|---:|---:|---:|"]
    for thr, m in d["sweep"].items():
        out.append(f"| {thr} | {m['recall']:.4f} | {m['precision']:.4f} | {m['f1']:.4f} | "
                   f"{m['fp_per_image']:.3f} | {m['good_fp_rate']} | {m['recall_fold_std']} |")
    return "\n".join(out)


def axis3_per_class(d: dict, label: str, conf: str = "0.20") -> str:
    if not d or conf not in d["sweep"]:
        return ""
    pc = d["sweep"][conf]["per_class"]
    out = [f"\n### {label} — 클래스별 (conf {conf})\n",
           "| 클래스 | 정답 수 | 재현율 | 헛박스 | 장당 오탐 |", "|---|---:|---:|---:|---:|"]
    for c, v in sorted(pc.items(), key=lambda x: -(x[1]["recall"] or 0)):
        out.append(f"| {c} | {v['n_gt']} | {v['recall']} | {v['fp']} | {v['fp_per_image']} |")
    return "\n".join(out)


def agg(values: list) -> str:
    if not values:
        return "—"
    import statistics
    m = statistics.fmean(values)
    s = statistics.pstdev(values) if len(values) > 1 else 0.0
    return f"{m:.4f} ± {s:.4f}"


def axis2_section(c_files: list[Path], d_full: dict | None, d_sum: dict | None) -> str:
    """축 2 — 결함 10종 식별. C 와 D 만 참여한다."""
    cs = [load(f) for f in c_files]
    cs = [c for c in cs if c]
    if not cs and not d_full:
        return "_미완료 — 축 2 평가 결과가 아직 없다._\n"

    out = ["C(기본형)는 12클래스 softmax 출력을 결함 10종으로 환산해 재고, "
           "D(헤드변경형)는 10헤드 sigmoid 를 그대로 쓴다. 평가셋은 공식 val 3,545장 전체다.", ""]

    if cs:
        n = cs[0].get("n_images")
        out += [f"| 지표 | C · 기본형 (시드 {len(cs)}개) |", "|---|---:|",
                f"| mAP | {agg([c['metrics']['map'] for c in cs])} |",
                f"| macro F1 @0.80 | {agg([c['metrics']['macro']['f1@0.80'] for c in cs])} |",
                f"| micro F1 @0.80 | {agg([c['metrics']['micro']['f1@0.80'] for c in cs])} |",
                f"| 정상 대 이상 ROC-AUC | {agg([c['metrics']['roc_auc_binary'] for c in cs])} |",
                f"| 12클래스 정확도 | {agg([c['metrics']['accuracy_12class'] for c in cs])} |",
                f"| 평가 표본 | {n}장 |", ""]

    if d_sum:
        out += ["| 지표 | D · 헤드변경형 |", "|---|---:|"]
        for k, v in d_sum.items():
            out.append(f"| {k} | {v['mean']:.4f} ± {v['std']:.4f} (n={v['n']}) |")
        out.append("")

    if cs:
        labels = list(cs[0]["metrics"]["per_label"])
        out += ["\n### 클래스별 — C 기본형 (시드 평균 ± 표준편차)\n",
                "| 클래스 | 표본 | AP | F1@0.80 | 재현율@0.80 | 미검출률@0.80 |",
                "|---|---:|---:|---:|---:|---:|"]
        for lab in labels:
            sup = cs[0]["metrics"]["per_label"][lab]["support"]
            ap = agg([c["metrics"]["per_label"][lab]["ap"] for c in cs])
            f1 = agg([c["metrics"]["per_label"][lab]["f1@0.80"] for c in cs])
            rc = [c["metrics"]["per_label"][lab]["recall@0.80"] for c in cs]
            out.append(f"| {lab} | {sup} | {ap} | {f1} | {agg(rc)} | {agg([1 - r for r in rc])} |")
        out += ["", "**미검출률은 결함을 \"정상\"이라고 판정한 비율이다.** 전체 평균이 좋아도 "
                    "이 값이 큰 클래스가 실제 위험이다."]

    if d_full:
        out += ["\n### 클래스별 — D 헤드변경형\n", "```json",
                json.dumps(d_full, ensure_ascii=False, indent=2)[:1800], "```",
                "_전체는 `cls_head_seeds/full_metrics.json` 에 있다._"]
    return "\n".join(out)


def cost_table(d: dict) -> str:
    if not d:
        return "_미완료 — 비용 측정이 아직 없다._\n"
    out = ["| 후보 | 파라미터(M) | GFLOPs | 파일(MB) | 입력 | GPU p50 | GPU p95 | CPU p50 | CPU p95 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for k, v in d["entries"].items():
        out.append(f"| {k} | {v['params_M']} | {v['GFLOPs']} | {v['file_MB']} | {v['imgsz']} | "
                   f"{v['gpu_p50_ms']} | {v['gpu_p95_ms']} | {v['cpu_p50_ms']} | {v['cpu_p95_ms']} |")
    out.append("")
    out.append(f"_{d.get('note', '')}_ 입력 단위는 {d.get('input_unit', '이미지 1장')}이다.")
    return "\n".join(out)


def viz_section(viz_dir: Path) -> str:
    out = []
    for mode, label in (("box", "검출"), ("seg", "세그멘테이션")):
        man = load(viz_dir / f"{mode}_manifest.json")
        if not man:
            continue
        out.append(f"\n### {label}\n")
        out.append("초록 = 사람이 친 정답 · 파랑 = 맞은 예측 · 빨강 = 헛박스 · 주황 = 세그 마스크\n")
        for kind, desc in (("miss", "놓친 장"), ("falsepos", "정상 판재를 결함으로 본 장"),
                           ("hit", "정상 동작")):
            items = [m for m in man if m["kind"] == kind]
            if not items:
                continue
            out.append(f"\n**{desc}** — {len(items)}장\n")
            for m in items:
                rel = Path(m["file"]).relative_to(Path(m["file"]).parents[3])
                out.append(f"![{m['category']}]({rel})")
                out.append(f"_{m['category']} · 조각{m['fold']} · 정답 {m['n_gt']} · "
                           f"예측 {m['n_pred']} · 맞음 {m['n_matched']}_\n")
    return "\n".join(out) if out else "_미완료 — 그림이 아직 없다._\n"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--index", type=Path, required=True)
    p.add_argument("--grid", type=Path, default=Path("/data/runs/fp_output"),
                   help="2단계 격자 결과 폴더 — C(exp-0013)의 축 2 지표를 여기서 읽는다")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    W = args.work
    index = load(args.index)
    axis1 = load(W / "scores/axis1.json") or load(W / "scores/axis1_partial.json")
    a3box = load(W / "scores/axis3_box.json")
    a3seg = load(W / "scores/axis3_seg.json")
    cost = load(W / "scores/cost.json")
    mask = load(W / "mask_fill.json")
    logbox = load(W / "train_log_box.json")
    logseg = load(W / "train_log_seg.json")
    dsum = load(W / "cls_head_seeds/seed_summary.json")

    md = ["# 3단계 — 태스크 비교 실험 결과",
          "",
          "_실증-03 · 검출 · 세그멘테이션 · 분류(기본형) · 분류(헤드변경형)_",
          "",
          "네 태스크를 `yolo11s` 백본으로 통일해 비교한다. 기존 비교가 모델 크기·헤드·에폭·"
          "증강·시드 다섯 축을 동시에 바꾼 채 결론을 냈기 때문에 다시 측정한다.",
          ]

    md.append(sec("1. 데이터와 공통 평가셋"))
    if index:
        md += [
            f"- 박싱 이미지 **{sum(index['folds']['sizes'])}장** · 조각 {index['folds']['k']}개 "
            f"{index['folds']['sizes']}",
            f"- 배치 대조 — 공식 train {index['batch_match'].get('train', 0)} · "
            f"val {index['batch_match'].get('val', 0)} · "
            f"**test {index['batch_match'].get('test', 0)}** (시험셋 오염 없음)",
            f"- **축 1 공통 평가셋 {index['common_eval_size']}장** "
            f"(정상 {index['common_eval_by_class'].get('Good', 0)} · "
            f"결함 {index['common_eval_size'] - index['common_eval_by_class'].get('Good', 0)})",
            "",
            "| 클래스 | 공통 평가셋 장수 |", "|---|---:|",
        ]
        for k, v in sorted(index["common_eval_by_class"].items(), key=lambda x: -x[1]):
            md.append(f"| {k} | {v} |")
        md += ["", "**Crater_Cracks 와 Overlap 은 표본이 10장 미만이다.** 축 1의 전체 지표에는 "
                   "쓰지만 클래스별 결론은 내지 않는다."]

    md.append(sec("2. 축 1 — 이미지 단위 이상 탐지 (주 판정 축)"))
    md += ["네 태스크를 모두 \"이미지 1장 → 이상 점수 하나\"로 환산해 같은 지표로 잰다.",
           "분류는 결함 10종 점수의 최댓값, 검출·세그는 예측 conf 의 최댓값(없으면 0)이다.", "",
           axis1_table(axis1), axis1_thresholds(axis1)]
    md += ["", "> **반복의 뜻이 태스크마다 다르다.** C·D 는 시드 5개(같은 데이터를 5번 학습), "
               "A·B 는 조각 5개(데이터를 5로 나눠 각자 학습)다. 표준편차를 나란히 읽을 때 "
               "이 차이를 함께 말해야 한다."]

    md.append(sec("3. 축 2 — 결함 종류 식별 (분류만)"))
    md += ["> **A(검출)와 B(세그)는 이 축에 참여할 수 없다.** 단일 클래스로 학습해 "
           "\"여기 뭔가 있습니다\"까지만 말한다. 성능이 아니라 구조적 한계다.", "",
           axis2_section(sorted(Path(args.grid).glob("exp-0013/seed*/metrics.json")),
                         load(W / "cls_head_seeds/full_metrics.json"), dsum)]

    md.append(sec("4. 축 3 — 위치 (검출 · 세그만)"))
    md += [axis3_table(a3box, "검출 (A)"), axis3_per_class(a3box, "검출 (A)"),
           axis3_table(a3seg, "세그멘테이션 (B)"), axis3_per_class(a3seg, "세그멘테이션 (B)")]

    md.append(sec("5. 축 4 — 비용"))
    md.append(cost_table(cost))

    md.append(sec("6. 세그 정답 마스크 품질"))
    if mask:
        md += [f"- SAM: `{mask['sam']}` · 마스크 {mask['n_masks']}개 · 빈 라벨 {mask['n_empty_labels']}장",
               f"- 판정 {mask['overall']} · 채움비 중앙 **{mask['fill_median']}**", "",
               "채움비 = 마스크 면적 / 정답 박스 면적. 0.85 이상이면 박스를 통째로 덮은 것(FULL), "
               "0.05 미만이면 거의 못 잡은 것(TINY)이다.", "",
               "| 클래스 | 전체 | ok | FULL | TINY | 채움비 중앙 |", "|---|---:|---:|---:|---:|---:|"]
        for k, v in sorted(mask["per_class"].items()):
            md.append(f"| {k} | {v['n']} | {v['ok']} | {v['full']} | {v['tiny']} | {v['fill_median']} |")
    else:
        md.append("_미완료._")

    md.append(sec("7. 검출 이미지"))
    md.append(viz_section(W / "viz"))

    md.append(sec("8. 실행 조건"))
    md += ["| 항목 | 값 |", "|---|---|",
           "| 분할 | `v2_661717_s42.json` (배치 단위, 0단계 확정) |",
           "| 백본 | `yolo11s` 계열 통일 |",
           "| C·D | 10에폭 · 224 stretch · batch 128 · 증강 없음 · draft 없음 · 시드 5개 |",
           "| A·B | 250에폭(patience 40) · imgsz 640 · batch 8 · 조각 5개 |",
           "| 채점 | 검출·세그는 IoU 0.3 · 신뢰도 내림차순 1:1 그리디 매칭 |",
           "| 시험셋 | 열지 않음 (7단계에서 한 번만) |"]
    if logbox:
        md += ["", "### 검출 조각별 실행 기록", "",
               "| 조각 | 소요(초) | val 장수 | 시드 |", "|---:|---:|---:|---:|"]
        for r in logbox:
            md.append(f"| {r['fold']} | {r['seconds']} | {r['n_val']} | {r['seed']} |")
    if logseg:
        md += ["", "### 세그 조각별 실행 기록", "",
               "| 조각 | 소요(초) | val 장수 | 시드 |", "|---:|---:|---:|---:|"]
        for r in logseg:
            md.append(f"| {r['fold']} | {r['seconds']} | {r['n_val']} | {r['seed']} |")
    if dsum:
        md += ["", "### D 시드별 원본 값 (평균만 싣지 않는다)", "",
               "| 지표 | 평균 | 표준편차 | n | 개별 값 |", "|---|---:|---:|---:|---|"]
        for k, v in dsum.items():
            vals = ", ".join(f"{x:.4f}" for x in v.get("values", []))
            md.append(f"| {k} | {v['mean']:.4f} | {v['std']:.4f} | {v['n']} | {vals} |")

    md.append(sec("9. 유보사항"))
    md += [
        "- **A·B 와 C·D 는 학습 데이터 규모가 다르다.** 박스 라벨이 1,031장에만 있어 "
        "검출·세그는 조각당 811~840장으로 학습한다. 분류는 13,155장이다. 설계로 없앨 수 없는 차이다.",
        "- **`yolo11s` 는 분류 채널의 최적점이 아니다.** 2단계 격자에서 v11-s 는 0.9500, "
        "최고는 v26-x 0.9679다. 백본을 검출과 맞추려고 치른 대가이며, 참고선을 함께 실은 이유다.",
        "- **태스크 간 학습 설정이 다르다.** C·D 사이는 헤드 외 전부 같지만, A·B 는 각자의 "
        "표준 설정(250에폭·640·기본 증강)을 쓴다. 에폭 수만 보면 25배지만 이미지 제시 횟수로는 "
        "1.5배다(분류 131,550 대 검출 약 206,000).",
        "- **231장이 아직 국소 박스 기준이다.** 용락·오버랩·크레이터의 정답 박스가 나머지와 "
        "다른 기준으로 쳐져 있어 A·B 가 과소평가된다.",
        "- **체크포인트 선택 지표가 평가 지표와 다르다.** 네 태스크 모두 해당하며 1·2단계와 같은 유보다.",
        "- **축 1 표본이 217장이다.** 공식 val 3,545장에 비해 작다. 반복 간 표준편차를 함께 본다.",
    ]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"저장: {args.out}  ({len(md)}줄)")


if __name__ == "__main__":
    main()
