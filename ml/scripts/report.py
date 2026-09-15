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


def build_blocks(cfg: dict, runs: list, results: list) -> list:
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
    head = ["라벨", "표본", "AP", "F1@0.50", "F1@%.2f" % th, "recall@%.2f" % th]
    rows = []
    for lab, val in first["metrics"]["per_label"].items():
        rows.append(
            [
                lab,
                str(val["support"]),
                fmt(val["ap"]),
                fmt(val.get("f1@0.50")),
                fmt(val.get("f1@%.2f" % th)),
                fmt(val.get("recall@%.2f" % th)),
            ]
        )
    blocks.append(("table", head, rows))
    blocks.append(("p", "용접에서는 미검출(FN)이 오검출(FP)보다 비용이 크므로 라벨별 recall을 따로 본다."))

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
                ["추론 지연 P50 / P95", "%s ms / %s ms" % (cost["latency_ms_p50"], cost["latency_ms_p95"])],
                ["처리량", "%s FPS" % cost["fps"]],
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
                "두께 3mm에만 있는 %s 3종끼리의 구분 정확도는 %s다(%d장). 이 3종은 두께만으로도 나머지와 갈리므로 따로 본다."
                % (", ".join(three["classes"]), fmt(three["accuracy_within_group"]), three["n"]),
            )
        )
        blocks.append(("table", ["클래스", "그룹 내 recall"], [[k, fmt(v)] for k, v in three["recall"].items()]))
    good = groups.get("good_by_weld_type")
    if good:
        blocks.append(("p", "정상(Good) 이미지를 결함으로 잘못 표시한 비율을 이음 형태별로 나눈 것이다."))
        blocks.append(
            ("table", ["이음 형태", "정상 이미지", "오검출", "오검출률"], [[k, str(v["n"]), str(v["false_positive"]), fmt(v["false_positive_rate"])] for k, v in good.items()])
        )

    blocks.append(("h2", "8. 지표 E — 진단 자료"))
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

    blocks = build_blocks(cfg, runs, results)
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
