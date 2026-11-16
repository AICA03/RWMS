# -*- coding: utf-8 -*-
r"""세 시드가 모두 틀리는 검증 사진("매번 놓치는 사진") 재검 화면 — 사진을 넣은 HTML 파일 하나.

사용법: python -X utf8 make_miss_review_html.py                      (기본: 자른 사진 원본 크기 그대로 · webp 82 → 약 50MiB)
        python -X utf8 make_miss_review_html.py --side 1600 --quality 78   (긴 변을 줄여 가볍게 → 약 17MiB. 작은 결함이 흐려진다)

- 대상 = 데이터셋 811 검증 1,205장 가운데, 아래 두 조건의 모델(각 시드 42 · 1337 · 2026)이 **세 시드 모두** 틀린 사진의 합집합.
  기준 모델 `Boc6`(11-13 공유 · 학습 자르기 있음) · 자르기 끔 모델 `Boc6nocrop`(11-14 확정한 학습 방식).
  틀림 = 결함 사진을 정상이라 답함(놓친 결함) 또는 정상 사진을 결함이라 답함.
- 화면은 라벨 도구(label_template.html)에 패치를 얹어 만든다(단축키 · 모아보기 · 큰 화면 확대를 그대로 쓰려고 —
  선례 ml/field_cls/cam_field_cls.py review_html). 패치 대상이 기대 횟수만큼 없으면 멈춘다(템플릿 개정 감지).
  패키지(zip) 대신 사진을 base64 로 넣은 파일 하나로 만든다 — 팀원이 파일 하나만 받아 열면 된다(11-16 팀장 지시).
- 보는 사람은 사진마다 "내가 보기에 맞는 라벨"을 고른다(기존 라벨 · 모델 답은 화면에 적혀 있다). 미리 채워 두지 않으므로
  CSV 에 행이 있는 사진 = 그 사람이 본 사진이다.
- 산출물(현장 사진 포함 — 깃에 올리지 않는다): <out>/놓침재검_811_<날짜>.html · review_map.csv
"""
from __future__ import annotations

import argparse
import base64
import csv
import io
import json
import os
import re
import sys

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "label_template.html")
PREDS = os.path.join(HERE, "..", "outputs", "ncloud")
VAL = ["C:/data/dataset_v8c_roots/dataset_v7c/val_manifest.csv", "C:/data/dataset_v11add/811/val_manifest.csv"]
IMG_DIRS = ["C:/data/dataset_v7/val/images", "C:/data/dataset_v11add/images"]
SEEDS = (42, 1337, 2026)
MODELS = [("Boc6", "기준 모델"), ("Boc6nocrop", "자르기 끔 모델")]   # (런 태그, 화면에 쓰는 이름)
KO = {"good": "정상", "porosity": "기공", "crack": "크레이터 크랙", "burnthrough": "용락", "overconvex": "과볼록"}
ORDER = ["크레이터 크랙", "기공", "용락", "과볼록", "정상"]
JUDGE = ["정상", "기공", "크레이터 크랙", "용락", "과볼록", "판단 어려움"]

HELP_HTML = """<span class="help"><b>세 번 학습한 모델이 세 번 다 틀린 검증 사진</b>입니다 — 라벨이 틀린 것인지, 모델이 못 보는 것인지 사람이 봐야 갈립니다.
    <b>사진을 클릭해 크게 보고(휠 = 확대), 내가 보기에 맞는 라벨을 고릅니다.</b> 기존 라벨이 맞으면 같은 라벨을, 틀렸으면 맞는 라벨을,
    모르겠으면 「판단 어려움」을 고르고 이유를 메모에 적습니다. 결함이 2종 이상이면 Shift + 라벨키로 추가 결함을 넣습니다.
    고르면 카드가 초록색이 됩니다. 끝나면 <b>CSV 내려받기</b> → 노션에 올립니다.
    (기준 모델 = 11/13 에 공유한 모델 · 자르기 끔 모델 = 11/14 부터의 학습 방식으로 다시 학습한 모델 · 각각 세 번 학습 · 결함 점수는 0~1)</span>"""
EDITOR_HINT = ('<span class="hint">휠 = 확대/축소 · 더블클릭 = 100% · 숫자 키 = 내가 보기에 맞는 라벨 · '
               'Shift + 숫자 키 = 추가 결함 · A / D = 이전·다음</span>')


def review_html(sheet, items, imgs):
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()

    def sub(old, new, n=1):
        nonlocal html
        assert html.count(old) == n, "label_template 이 바뀌었다 — %d곳(기대 %d): %s" % (html.count(old), n, old[:60])
        html = html.replace(old, new)

    def resub(pat, new):
        nonlocal html
        html, n = re.subn(pat, lambda _: new, html, flags=re.S)
        assert n == 1, "label_template 이 바뀌었다 — %d곳(기대 1): %s" % (n, pat)

    # 이름·저장 키 — 라벨 도구의 저장 내용·단축키 설정과 섞이지 않게 분리
    sub("<title>현장 사진 라벨링</title>", "<title>매번 놓치는 사진 재검</title>")
    sub("document.title = '현장 사진 라벨링 — ' + SHEET;", "document.title = '매번 놓치는 사진 재검 — ' + SHEET;")
    sub("const KEYMAP_KEY = 'field-labels:keymap';", "const KEYMAP_KEY = 'miss-review:keymap';")
    sub("const KEY = 'field-labels:' + SHEET;", "const KEY = 'miss-review:' + SHEET;")
    # 라벨 = 5클래스 + 판단 어려움, 도구 동작은 넘기기만
    sub("const LABELS = ['정상', '기공', '크레이터 크랙', '용락', '과볼록', '편용접', '기타', '작업 누락', '수정 작업',"
        " '라벨', '비드가 아닌 것', '삭제 요망'];", "const LABELS = %s;" % json.dumps(JUDGE, ensure_ascii=False))
    resub(r"const TOOL_ACTIONS = \[\n.*?\n\];",
          "const TOOL_ACTIONS = [\n  ['prev', '이전 사진'], ['next', '다음 사진'], ['close', '큰 화면 닫기'],\n];")
    sub("const DEFAULT_KEYMAP = [\n",
        "const DEFAULT_KEYMAP = [['Digit1', '정상'], ['Digit2', '기공'], ['Digit3', '크레이터 크랙'], ['Digit4', '용락'],\n"
        "  ['Digit5', '과볼록'], ['Digit6', '판단 어려움'], ['KeyA', 'prev'], ['KeyD', 'next']];\n"
        "const LABEL_TOOL_KEYMAP = [\n")
    sub("const FIXED_KEYS = [['Esc', '닫기'], ['← / →', '이전·다음 사진'], ['Delete', '선택 박스 삭제'],"
        " ['Shift+라벨키', '보조 라벨 (추가1→추가2)']];",
        "const FIXED_KEYS = [['Esc', '닫기'], ['← / →', '이전·다음 사진'], ['휠', '확대/축소'], ['더블클릭', '100%로'],"
        " ['Shift+라벨키', '추가 결함 (추가1→추가2)']];")
    # 사진을 파일 안에 넣는다
    sub('<script src="items.js"></script>',
        "<script>\nconst SHEET = %s;\nconst ITEMS = %s;\nconst IMG = %s;   // id → [작은 사진, 큰 사진]\n</script>" % (
            json.dumps(sheet, ensure_ascii=False), json.dumps(items, ensure_ascii=False), json.dumps(imgs)))
    sub('src="thumbs/${pad(it.id)}.jpg"', 'src="${IMG[it.id][0]}"')
    sub("img.src = 'large/' + pad(ed.it.id) + '.jpg';", "img.src = IMG[ed.it.id][1];")
    # 목록 화면
    resub(r'<span class="help">.*?</span>', HELP_HTML)
    sub('    <option value="bead">비드만 (정상+결함)</option>\n    <option value="tagpair">라벨+다음 장</option>\n', "")
    sub('<option value="todo">라벨 안 한 것만</option>', '<option value="todo">아직 안 본 것만</option>')
    sub('<label>라벨 <select id="labf"></select></label>',
        '<label>내 판단 <select id="labf"></select></label>\n  <label>구분 <select id="clsf"></select></label>')
    sub("""$('labf').innerHTML = '<option value="">라벨 전체</option>'""",
        """$('clsf').innerHTML = '<option value="">전체</option>' + [...new Set(ITEMS.map(it => it.gt))].map(s => `<option value="${s}">${s}</option>`).join('');
$('labf').innerHTML = '<option value="">전체</option>'""")
    sub("if (!('labf' in state)) state.labf = '';", "if (!('labf' in state)) state.labf = '';\nif (!('clsf' in state)) state.clsf = '';")
    sub("$('labf').value = state.labf;", "$('labf').value = state.labf; $('clsf').value = state.clsf;")
    sub("for (const id of ['who', 'from', 'to', 'view', 'labf']) {", "for (const id of ['who', 'from', 'to', 'view', 'labf', 'clsf']) {")
    sub("state.view = $('view').value; state.labf = $('labf').value;",
        "state.view = $('view').value; state.labf = $('labf').value; state.clsf = $('clsf').value;")
    sub("function mine() { return ITEMS.filter(it => it.id >= state.from && it.id <= state.to); }",
        "function mine() { return ITEMS.filter(it => it.id >= state.from && it.id <= state.to && (!state.clsf || it.gt === state.clsf)); }")
    sub('<div><span class="id">#${it.id}</span> <span class="f">${it.file}</span></div>',
        '<div><span class="id">#${it.id}</span> <span class="f">${it.file}</span></div>\n    <div class="info">${it.info}</div>')
    sub('title="클릭: 박스·자르기 그리기"', 'title="클릭: 크게 보기"')
    sub("'— 라벨 선택 —'", "'— 내가 보기에 맞는 라벨 —'", 2)
    sub("`내 범위 ${m.length}장 중 ${done}장 라벨 완료 (전체 ${ITEMS.length}장)`",
        "`${m.length}장 중 ${done}장 확인 (전체 ${ITEMS.length}장)`")
    sub("a.download = `labels_${state.who}.csv`; a.click();", "a.download = `놓침재검_${state.who}.csv`; a.click();")
    # 큰 화면 — 박스·자르기는 끄고 기존 라벨·모델 답을 아래 줄에 적는다
    resub(r'<span class="hint">.*?</span>', EDITOR_HINT)
    sub('<label>라벨 <select id="el1"></select></label>',
        '<span class="info" id="einfo2"></span>\n    <label>내 판단 <select id="el1"></select></label>')
    sub("$('el1').value = e.label;", "$('einfo2').innerHTML = ed.it.info;\n  $('el1').value = e.label;")
    sub("cv.addEventListener('pointerdown', ev => {\n  if (!ed || !ed.img) return;",
        "cv.addEventListener('pointerdown', ev => {\n  return;   // 재검 화면: 박스·자르기 그리기 없음\n  if (!ed || !ed.img) return;")
    sub("let cur = 'crosshair';", "let cur = 'default';")
    sub("cursor:crosshair", "cursor:default")
    sub("</style>", ".info{font-size:12px;color:#333;margin:3px 0;line-height:1.5}\n"
                    ".info .miss,.info .over{display:inline-block;border-radius:4px;padding:0 6px;color:#fff;font-weight:bold}\n"
                    ".info .miss{background:#c62828} .info .over{background:#1565c0}\n"
                    "#einfo2{flex-basis:100%;font-size:13px;margin:0}\n"
                    "header label:nth-of-type(2),.stat,#mBox,#mCrop,#delAll,#clrCrop{display:none}\n</style>")
    return html


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--side", type=int, default=0, help="큰 사진의 긴 변 상한(px) — 0 이면 줄이지 않는다")
    ap.add_argument("--quality", type=int, default=82, help="큰 사진 webp 품질")
    ap.add_argument("--out", default="C:/data/검수_20261116_공통놓침재검")
    ap.add_argument("--name", default="놓침재검_811_1116")
    args = ap.parse_args()

    val = {}
    for p in VAL:
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                val[r["file"]] = r
    preds = {}
    for tag, _ in MODELS:
        for s in SEEDS:
            with open(os.path.join(PREDS, "v11_811_%s_26s_1120rectS_s%d" % (tag, s), "preds.csv"), encoding="utf-8-sig", newline="") as f:
                preds[tag, s] = {r["file"]: r for r in csv.DictReader(f)}
            assert set(preds[tag, s]) == set(val), (tag, s)

    def n_wrong(tag, f):
        defect = val[f]["label"] != "정상"
        return sum((preds[tag, s][f]["pred_class"] == "good") == defect for s in SEEDS)

    picked = [f for f in val if any(n_wrong(tag, f) == 3 for tag, _ in MODELS)]
    picked.sort(key=lambda f: (val[f]["label"] == "정상", ORDER.index(val[f]["label"]), f))

    def data_uri(im, side, q):
        w, h = im.size
        s = min(1.0, side / max(w, h)) if side else 1.0
        if s < 1:
            im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
        b = io.BytesIO()
        im.save(b, "WEBP", quality=q, method=4)
        return "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode("ascii"), im.size, b.tell()

    items, imgs, rows, big = [], {}, [], 0
    for i, f in enumerate(picked, 1):
        r = val[f]
        defect = r["label"] != "정상"
        labels = " + ".join(x for x in (r["label"], r["label2"], r["label3"]) if x)
        parts = []
        for tag, name in MODELS:
            ans = " · ".join(KO[preds[tag, s][f]["pred_class"]] for s in SEEDS)
            sc = " · ".join("%.2f" % float(preds[tag, s][f]["defect_score"]) for s in SEEDS)
            parts.append("%s <b>%d/3</b> 틀림 — 답 %s (결함 점수 %s)" % (name, n_wrong(tag, f), ans, sc))
        kind = "놓친 결함" if defect else "결함이라 한 정상"
        info = '<span class="%s">%s</span> 기존 라벨 <b>%s</b><br>%s' % ("miss" if defect else "over", kind, labels, "<br>".join(parts))
        im = Image.open(next(os.path.join(d, f) for d in IMG_DIRS if os.path.exists(os.path.join(d, f)))).convert("RGB")
        large, (w, h), n = data_uri(im, args.side, args.quality)
        thumb, _, _ = data_uri(im, 560, 72)
        big += n
        imgs[i] = [thumb, large]
        items.append({"id": i, "file": f, "w": w, "h": h, "info": info,
                      "gt": "놓친 결함 — " + r["label"] if defect else kind})
        rows.append([i, f, kind, r["label"], r["label2"], r["label3"], r["package"], r["id"], r["orig_file"], r["part_no"],
                     r["side"], r["out_w"], r["out_h"], w, h] + [n_wrong(tag, f) for tag, _ in MODELS]
                    + [preds[tag, s][f]["pred_class"] for tag, _ in MODELS for s in SEEDS]
                    + [preds[tag, s][f]["defect_score"] for tag, _ in MODELS for s in SEEDS])

    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, args.name + ".html")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(review_html(args.name, items, imgs))
    with open(os.path.join(args.out, "review_map.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "file", "kind", "label", "label2", "label3", "package", "src_id", "orig_file", "part_no", "side",
                    "crop_w", "crop_h", "shown_w", "shown_h"] + ["n_wrong_%s" % tag for tag, _ in MODELS]
                   + ["pred_%s_s%d" % (tag, s) for tag, _ in MODELS for s in SEEDS]
                   + ["score_%s_s%d" % (tag, s) for tag, _ in MODELS for s in SEEDS])
        w.writerows(rows)

    def count(pred):
        return sum(1 for f in picked if pred(f))

    a, b = MODELS[0][0], MODELS[1][0]
    print("대상 %d장 = 놓친 결함 %d + 결함이라 한 정상 %d" % (len(picked), count(lambda f: val[f]["label"] != "정상"),
                                                 count(lambda f: val[f]["label"] == "정상")))
    print("  %s 3/3: %d · %s 3/3: %d · 둘 다: %d" % (a, count(lambda f: n_wrong(a, f) == 3), b, count(lambda f: n_wrong(b, f) == 3),
                                                  count(lambda f: n_wrong(a, f) == 3 and n_wrong(b, f) == 3)))
    print("  라벨별:", {lab: count(lambda f, lab=lab: val[f]["label"] == lab) for lab in ORDER})
    print("큰 사진 %s · webp %d → 사진 합계 %.1f MiB · HTML %.1f MiB → %s" % (
        "긴 변 ≤ %dpx" % args.side if args.side else "원본 크기", args.quality, big / 2 ** 20, os.path.getsize(path) / 2 ** 20, path))


if __name__ == "__main__":
    main()
