"""`report.md` 하나를 html · docx · pdf 로 렌더링한다.

왜 필요한가
  3단계 이후 실험(5차~)은 결과가 서버에 있고 보고서 본문을 사람이 쓴다. `report.py` 는
  config 와 metrics.json 에서 보고서를 **생성**하는 도구라 이 경우에 쓸 수 없다.
  이 스크립트는 반대 방향이다 — 이미 쓰인 md 를 나머지 세 형식으로 **옮긴다**.
  렌더러는 `report.py` 것을 그대로 쓰므로 0~2단계 보고서와 모양이 같다.

  **md 가 정본이다.** 고칠 일이 생기면 md 를 고치고 이 스크립트를 다시 돌린다.

사용: python scripts/render_report.py reports/n24-r3-448
     python scripts/render_report.py reports/n*            (여러 개)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from report import render_docx, render_html, render_pdf  # noqa: E402

INLINE = re.compile(r"\*\*|`|\\(?=[~*_#])")


def clean(text: str) -> str:
    """강조 표시를 지운다. 블록 렌더러가 서식을 갖지 않으므로 기호만 남으면 지저분하다."""
    return INLINE.sub("", text).strip()


def split_row(line: str) -> list:
    return [clean(c) for c in line.strip().strip("|").split("|")]


def md_to_blocks(text: str) -> list:
    """md 를 (종류, 값) 블록으로 바꾼다. 지원: h1·h2·표·목록·인용·코드·문단."""
    lines = text.splitlines()
    blocks: list = []
    para: list = []
    i = 0

    def flush() -> None:
        if para:
            blocks.append(("p", " ".join(para)))
            para.clear()

    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()

        if not stripped or set(stripped) <= {"-", "="} and len(stripped) >= 3:
            flush()
            i += 1
            continue

        if stripped.startswith("#"):
            flush()
            level = len(stripped) - len(stripped.lstrip("#"))
            blocks.append(("h1" if level == 1 else "h2", clean(stripped.lstrip("#"))))
            i += 1
            continue

        if stripped.startswith("```"):
            flush()
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                blocks.append(("p", lines[i].rstrip()))
                i += 1
            i += 1
            continue

        # 표 — 다음 줄이 구분선이어야 표다
        if stripped.startswith("|") and i + 1 < len(lines) and re.fullmatch(r"\|[\s:|-]+\|", lines[i + 1].strip()):
            flush()
            head = split_row(stripped)
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = split_row(lines[i])
                cells += [""] * (len(head) - len(cells))
                rows.append(cells[: len(head)])
                i += 1
            blocks.append(("table", head, rows))
            continue

        if stripped.startswith(">"):
            flush()
            blocks.append(("p", "▸ " + clean(stripped.lstrip(">"))))
            i += 1
            continue

        if re.match(r"[-*]\s+|\d+\.\s+", stripped):
            flush()
            indent = " " * (len(line) - len(line.lstrip()))
            bullet = re.sub(r"^[-*]\s+", "• ", stripped)
            blocks.append(("p", indent + clean(bullet)))
            i += 1
            continue

        para.append(clean(stripped))
        i += 1

    flush()
    return blocks


def render_one(dir_path: Path) -> None:
    dir_path = dir_path.resolve()  # Edge 는 file URI 를 받으므로 절대경로여야 한다
    md = dir_path / "report.md"
    if not md.exists():
        print("건너뜀 (report.md 없음): %s" % dir_path)
        return
    blocks = md_to_blocks(md.read_text(encoding="utf-8"))
    title = next((b[1] for b in blocks if b[0] == "h1"), dir_path.name)

    html_path = dir_path / "report.html"
    html_path.write_text(render_html(blocks, title), encoding="utf-8")
    render_docx(blocks, dir_path / "report.docx")
    made = ["report.md", "report.html", "report.docx"]
    if render_pdf(html_path, dir_path / "report.pdf"):
        made.append("report.pdf")
    else:
        print("  ⚠ PDF 실패 — Edge 를 찾지 못했다")
    print("%-34s %s" % (dir_path.name, " · ".join(made)))


def main() -> None:
    targets = [Path(a) for a in sys.argv[1:]]
    if not targets:
        print(__doc__)
        sys.exit(1)
    for path in targets:
        render_one(path)


if __name__ == "__main__":
    main()
