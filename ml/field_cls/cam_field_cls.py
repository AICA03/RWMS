# -*- coding: utf-8 -*-
r"""현장 분류 모델 CAM 히트맵 — 재학습 없이 "어느 부분 때문에 결함으로 봤나"를 지도로 뽑는다.

Classify 헤드가 conv → 평균풀링 → 선형이라 클래스 로짓 = mean_hw(W·A) + b 로 정확히 분해된다
(Grad-CAM 근사가 아니라 항등식 — 배치마다 assert). 지도 M:
  softmax(트랙 A)   : M = CAM[결함 1등] − CAM[good]  (평균 = 두 로짓의 차)
  multilabel(트랙 B): M = CAM[결함 1등]              (평균 = 그 헤드 로짓)
가림 시험: M 상위 칸(--top-frac)을 이미지 평균색으로 가린 뒤의 결함 점수를, 같은 수의 무작위 칸을
가렸을 때와 비교한다. 대상은 결함 라벨 전부 + 결함 점수 0.5 이상인 정상 라벨(과검).
전처리·결함 점수 정의는 eval_field_cls.py --rect 경로와 같다.
분해식은 Intel 데이터의 CAM 위치 검증(09-20, ml/src/cam_cls.py·cam_hit.py — 결함 박스 238장 대조)과
같다. 현장 데이터에는 결함 박스가 없어, 위치가 맞는지는 아래 판정 패키지로 사람이 확인한다.

산출물(--out):
  cam_summary.csv·json · cam_maps.npz(지도 원본 0~255, 가림 시험 대상만)
  <name>_<TAG>/ + .zip — 판정 패키지. 라벨 도구(field_dataset/label_template.html)에 패치를 얹은
    판정판이다: 목록·보기 필터·편집기·단축키는 그대로, 라벨 자리에 판정 4종, 편집기에 히트맵 켜기/끄기.
    zip 은 노션 직접 첨부 한도(--zip-mib) 안에 들도록 큰 사진 크기·품질을 고른다.

  python ml/field_cls/cam_field_cls.py --src C:/data/dataset_v7 --labels-from ml/field_dataset/manifests_v8c \
      --rect 1493 1120 --models A=C:/data/weights_v8ab/v8A_s2026.pt B=C:/data/weights_v8ab/v8B_s2026.pt \
      --multilabel B --out C:/data/검수_20261111_CAM히트맵 --name cam_review_1111
  (패키지만 다시: 같은 --src·--labels-from·--out·--name 에 --package-only — 모델 재실행 없음)

--show normal: 정상 라벨을 모델도 정상으로 본 사진의 열람용 패키지(판정 대상 아님 — 결함 사진의 지도와 견줘 보는 용도).
지도 정의는 같다(결함 쪽으로 가장 기운 곳). 요약·지도 파일이 덮이지 않게 --out 은 판정 패키지와 다른 폴더로 준다.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eval_field_cls import load_rows  # noqa: E402
from field_labels import CLASS_TO_LABEL, GOOD, LABEL_TO_CLASS  # noqa: E402

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "field_dataset", "label_template.html")
JUDGE = ["적중", "부분", "빗나감", "판단불가"]
OVER = "과검(정상 라벨)"
# 큰 사진 후보 (긴 변 px, webp 품질) — 앞에서부터 zip 한도에 드는 첫 조합을 쓴다
LARGE_CANDS = [(1600, 78), (1600, 68), (1440, 70), (1440, 60), (1280, 66), (1280, 56)]


def run_model(tag, weights, multilabel, rows, args, maps):
    import cv2
    import torch
    import torch.nn.functional as F
    import torchvision.transforms as T
    from PIL import Image
    from ultralytics import YOLO

    w_in, h_in = args.rect
    tf = T.Compose([T.Resize((h_in, w_in)), T.ToTensor()])
    dev = torch.device("cpu" if args.device == "cpu" else "cuda:%s" % args.device)
    model = YOLO(weights)
    net = model.model.eval().to(dev)
    head = net.model[-1]
    names = [model.names[i] for i in range(len(model.names))]
    gi = names.index(GOOD)
    didx = torch.tensor([i for i in range(len(names)) if i != gi], device=dev)
    feat = {}
    head.conv.register_forward_hook(lambda m, i, o: feat.__setitem__("a", o))

    def judge(x):  # → 클래스 확률, 결함 점수, 결함 1등 인덱스, 로짓
        logits = net(x)[1]
        p = torch.sigmoid(logits) if multilabel else logits.softmax(1)
        dmax, darg = p[:, didx].max(1)
        return p, (dmax if multilabel else 1 - p[:, gi]), didx[darg], logits

    recs = {}
    with torch.no_grad():
        for i in range(0, len(rows), args.batch):
            chunk = rows[i:i + args.batch]
            ims = []
            for r in chunk:
                im = cv2.imread(r["_path"])
                if im is None:
                    raise FileNotFoundError(r["_path"])
                ims.append(im)
            x = torch.stack([tf(Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))) for im in ims]).to(dev)
            p, ds, top, logits = judge(x)
            cam = torch.einsum("ck,bkhw->bchw", head.linear.weight, feat["a"]) \
                + head.linear.bias[None, :, None, None]
            err = (cam.mean((2, 3)) - logits).abs().max().item()
            assert err < 1e-3, "CAM 분해가 로짓과 안 맞는다 (오차 %.4f) — 헤드 구조 확인 필요" % err
            ar = torch.arange(len(chunk), device=dev)
            m = cam[ar, top] if multilabel else cam[ar, top] - cam[ar, gi]  # (n, h, w)
            hh, ww = m.shape[1:]

            # 가림 시험 — 결함 라벨 + 과검만
            show = [j for j, r in enumerate(chunk) if r["label"].strip() != "정상" or ds[j] >= 0.5]
            occ = {}
            if show:
                k = max(1, round(args.top_frac * hh * ww))
                flat = m[show].flatten(1)
                mk_top = torch.zeros_like(flat).scatter_(1, flat.topk(k, 1).indices, 1.0)
                mk_rnd = torch.zeros_like(flat)
                for q, j in enumerate(show):
                    g = torch.Generator().manual_seed(args.seed + i + j)
                    mk_rnd[q, torch.randperm(hh * ww, generator=g)[:k].to(dev)] = 1.0
                xs = x[show]
                fill = xs.mean((2, 3), keepdim=True)
                after = []
                for mk in (mk_top, mk_rnd):
                    up = F.interpolate(mk.view(-1, 1, hh, ww), size=(h_in, w_in), mode="nearest")
                    after.append(judge(xs * (1 - up) + fill * up)[1])
                for q, j in enumerate(show):
                    occ[j] = (round(after[0][q].item(), 4), round(after[1][q].item(), 4))

            for j, r in enumerate(chunk):
                py, px = divmod(int(m[j].argmax()), ww)
                score = ds[j].item()
                if multilabel:
                    pred = names[top[j]] if score >= 0.5 else GOOD
                else:
                    pred = names[int(p[j].argmax())]
                recs[r["file"]] = {
                    "pred": pred, "ds": round(score, 4), "top": names[top[j]],
                    "ds_top": occ[j][0] if j in occ else None, "ds_rnd": occ[j][1] if j in occ else None,
                    "px": round((px + 0.5) / ww, 3), "py": round((py + 0.5) / hh, 3),
                }
                if j in occ or args.show == "normal":  # 지도 원본: 양의 근거만 정점 255 로 정규화
                    pos = m[j].clamp(min=0)
                    maps["%s/%s" % (tag, r["file"])] = (pos / pos.max().clamp(min=1e-6) * 255).byte().cpu().numpy()
            if (i // args.batch) % 25 == 0:
                print("[%s] %d/%d" % (tag, min(i + args.batch, len(rows)), len(rows)), flush=True)

    # 요약 — 결함 라벨만 (과검은 건수만)
    dfc = [recs[r["file"]] for r in rows if r["label"].strip() != "정상"]
    hit = [d for d in dfc if d["ds"] >= 0.5]
    n_over = sum(1 for r in rows if r["label"].strip() == "정상" and recs[r["file"]]["ds"] >= 0.5)
    summary = {
        "tag": tag, "mode": "multilabel" if multilabel else "softmax", "weights": weights,
        "n_defect": len(dfc), "n_defect_detected@0.5": len(hit), "n_over@0.5": n_over,
        "mean_ds": round(sum(d["ds"] for d in dfc) / max(1, len(dfc)), 4),
        "mean_ds_after_top_mask": round(sum(d["ds_top"] for d in dfc) / max(1, len(dfc)), 4),
        "mean_ds_after_random_mask": round(sum(d["ds_rnd"] for d in dfc) / max(1, len(dfc)), 4),
        "frac_top_drop_gt_random": round(sum(d["ds_top"] < d["ds_rnd"] for d in dfc) / max(1, len(dfc)), 4),
        "detected_flipped_by_top_mask": sum(d["ds_top"] < 0.5 for d in hit),
        "detected_flipped_by_random_mask": sum(d["ds_rnd"] < 0.5 for d in hit),
    }
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return recs, summary


HELP_HTML = """<span class="help">사진을 클릭하면 큰 화면에서 봅니다. <b style="color:#c62828">붉은 곳</b>은 모델이 "결함"으로 기운 근거가 큰 부분입니다(노랑이 가장 강함).
    큰 화면에서 히트맵을 껐다 켜며 실제 결함과 겹치는지 보고 판정을 고릅니다 —
    <b>적중</b>: 붉은 곳이 실제 결함 위 · <b>부분</b>: 결함과 다른 곳이 함께 · <b>빗나감</b>: 결함이 아닌 곳 · <b>판단불가</b>: 사진에서 결함 위치를 모르겠음.
    「과검(정상 라벨)」 사진은 붉은 곳에 실제 결함이 보이면 적중(라벨 오류 의심), 아니면 빗나감입니다.
    <b>⚠미검</b>은 모델이 정상으로 본 결함 사진입니다 — 근거가 약해도 가장 기운 곳을 같은 진하기로 그리니 위치만 보세요. 판정하면 카드가 초록색이 되고, 끝나면 「CSV 내려받기」.</span>"""
HELP_NORMAL_HTML = """<span class="help">정상 라벨을 모델도 정상으로 본 사진입니다. 사진을 클릭하면 큰 화면에서 봅니다. <b style="color:#c62828">붉은 곳</b>은 그래도 "결함" 쪽으로 가장 기운 부분입니다(노랑이 가장 강함).
    사진마다 가장 센 곳을 같은 진하기로 그리니 근거 자체는 약합니다 — 위치만 보세요.
    판정은 안 해도 됩니다. 붉은 곳에 실제 결함이 보일 때만 <b>적중</b>(라벨 누락 의심)으로 표시해 두면 「CSV 내려받기」로 모을 수 있습니다.</span>"""
EDITOR_BAR_HTML = """<button id="heatBtn">히트맵 켜기/끄기</button>
    <label>진하기 <input type="range" id="heatOp" min="0.2" max="1" step="0.1" value="0.7" style="flex:none;min-width:90px;width:90px"></label>
    <span class="hint">붉을수록 모델이 "결함"으로 기운 근거가 큰 곳 · 휠 = 확대/축소, 더블클릭 = 100%</span>"""
HEAT_JS = """// ───────── 히트맵 (CAM 판정판 추가) ─────────
let heatOn = true;
function toggleHeat() { heatOn = !heatOn; redraw(); }
$('heatBtn').onclick = ev => { toggleHeat(); ev.target.blur(); };
$('heatOp').oninput = redraw;
$('heatOp').onchange = ev => ev.target.blur();   // 슬라이더에 포커스가 남으면 단축키가 안 먹는다

"""


def review_html(normal=False):
    """라벨 도구 템플릿 → CAM 판정판. 패치 대상이 기대 횟수만큼 없으면 멈춘다(템플릿 개정 감지)."""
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
    sub("<title>현장 사진 라벨링</title>", "<title>CAM 히트맵 판정</title>")
    sub("document.title = '현장 사진 라벨링 — ' + SHEET;", "document.title = 'CAM 히트맵 판정 — ' + SHEET;")
    sub("const KEYMAP_KEY = 'field-labels:keymap';", "const KEYMAP_KEY = 'cam-review:keymap';")
    sub("const KEY = 'field-labels:' + SHEET;", "const KEY = 'cam-review:' + SHEET;")
    # 라벨 → 판정 4종, 단축키 기본값
    sub("const LABELS = ['정상', '기공', '크레이터 크랙', '용락', '과볼록', '편용접', '기타', '작업 누락', '수정 작업',"
        " '라벨', '비드가 아닌 것', '삭제 요망'];", "const LABELS = %s;" % json.dumps(JUDGE, ensure_ascii=False))
    sub("const TOOL_ACTIONS = [\n", "const TOOL_ACTIONS = [\n  ['heat', '히트맵 켜기/끄기'],\n")
    sub("const DEFAULT_KEYMAP = [\n",
        "const DEFAULT_KEYMAP = [['Digit1', '적중'], ['Digit2', '부분'], ['Digit3', '빗나감'], ['Digit4', '판단불가'],\n"
        "  ['KeyW', 'heat'], ['KeyA', 'prev'], ['KeyD', 'next']];\n"
        "const LABEL_TOOL_KEYMAP = [\n")
    sub("const FIXED_KEYS = [['Esc', '닫기'], ['← / →', '이전·다음 사진'], ['Delete', '선택 박스 삭제'],"
        " ['Shift+라벨키', '보조 라벨 (추가1→추가2)']];",
        "const FIXED_KEYS = [['Esc', '닫기'], ['← / →', '이전·다음 사진'], ['휠', '확대/축소'], ['더블클릭', '100%로']];")
    # 목록 화면
    resub(r'<span class="help">.*?</span>', HELP_NORMAL_HTML if normal else HELP_HTML)
    sub('    <option value="bead">비드만 (정상+결함)</option>\n    <option value="tagpair">라벨+다음 장</option>\n', "")
    sub('<option value="todo">라벨 안 한 것만</option>', '<option value="todo">판정 안 한 것만</option>')
    sub('<label>라벨 <select id="labf"></select></label>',
        '<label>판정 <select id="labf"></select></label>\n  <label>결함 종류 <select id="clsf"></select></label>')
    sub("""$('labf').innerHTML = '<option value="">라벨 전체</option>'""",
        """$('clsf').innerHTML = '<option value="">전체</option>' + [...new Set(ITEMS.map(it => it.gt))].map(s => `<option value="${s}">${s}</option>`).join('');
$('labf').innerHTML = '<option value="">판정 전체</option>'""")
    sub("if (!('labf' in state)) state.labf = '';", "if (!('labf' in state)) state.labf = '';\nif (!('clsf' in state)) state.clsf = '';")
    sub("$('labf').value = state.labf;", "$('labf').value = state.labf; $('clsf').value = state.clsf;")
    sub("for (const id of ['who', 'from', 'to', 'view', 'labf']) {", "for (const id of ['who', 'from', 'to', 'view', 'labf', 'clsf']) {")
    sub("state.view = $('view').value; state.labf = $('labf').value;",
        "state.view = $('view').value; state.labf = $('labf').value; state.clsf = $('clsf').value;")
    sub("function mine() { return ITEMS.filter(it => it.id >= state.from && it.id <= state.to); }",
        "function mine() { return ITEMS.filter(it => it.id >= state.from && it.id <= state.to && (!state.clsf || it.gt === state.clsf)); }")
    sub('<div><span class="id">#${it.id}</span> <span class="f">${it.file}</span></div>',
        '<div><span class="id">#${it.id}</span> <span class="f">${it.file}</span></div>\n    <div class="info">${it.info}</div>')
    sub("thumbs/${pad(it.id)}.jpg", "thumbs/${pad(it.id)}.webp")
    sub('title="클릭: 박스·자르기 그리기"', 'title="클릭: 크게 보기"')
    sub("'— 라벨 선택 —'", "'— 판정 선택 —'", 2)
    sub("장 라벨 완료 (전체", "장 판정 완료 (전체")
    sub("a.download = `labels_${state.who}.csv`; a.click();", "a.download = `cam_판정_${SHEET}_${state.who}.csv`; a.click();")
    # 편집기 — 박스·자르기는 끄고 히트맵을 얹는다
    resub(r'<span class="hint">.*?</span>', EDITOR_BAR_HTML)
    sub('<label>라벨 <select id="el1"></select></label>', '<label>판정 <select id="el1"></select></label>')
    sub('<label>추가1 <select id="el2">', '<label hidden>추가1 <select id="el2">')
    sub('<label>추가2 <select id="el3">', '<label hidden>추가2 <select id="el3">')
    sub("(${ed.idx + 1}/${ed.list.length})`;", "(${ed.idx + 1}/${ed.list.length})  —  ${ed.it.info}`;")
    sub("img.src = 'large/' + pad(ed.it.id) + '.jpg';",
        "img.src = 'large/' + pad(ed.it.id) + '.webp';\n"
        "  ed.heat = null;\n"
        "  const hm = new Image(), hid = ed.it.id;\n"
        "  hm.onload = () => { if (ed && ed.it.id === hid) { ed.heat = hm; redraw(); } };\n"
        "  hm.src = 'heat/' + pad(hid) + '.png';")
    sub("ctx.drawImage(ed.img, 0, 0, cv.width, cv.height);",
        "ctx.drawImage(ed.img, 0, 0, cv.width, cv.height);\n"
        "  if (heatOn && ed.heat) { ctx.globalAlpha = +$('heatOp').value; ctx.drawImage(ed.heat, 0, 0, cv.width, cv.height); ctx.globalAlpha = 1; }")
    sub("cv.addEventListener('pointerdown', ev => {\n  if (!ed || !ed.img) return;",
        "cv.addEventListener('pointerdown', ev => {\n  return;   // CAM 판정판: 박스·자르기 그리기 없음\n  if (!ed || !ed.img) return;")
    sub("let cur = 'crosshair';", "let cur = 'default';")
    sub("cursor:crosshair", "cursor:default")
    sub("  switch (a) {\n", "  switch (a) {\n    case 'heat': toggleHeat(); return true;\n")
    sub("function runAction(a) {", HEAT_JS + "function runAction(a) {")
    sub("</style>", ".info{font-size:12px;color:#333;margin:3px 0}\n"
                    ".l2,.l3,.stat,#mBox,#mCrop,#delAll,#clrCrop{display:none}\n</style>")
    return html


def load_summary(path):
    recs = {}
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            recs.setdefault(r["model"], {})[r["file"]] = r
    return recs


def build_package(name, tag, shown, recs, maps, args):
    import cv2
    import numpy as np

    def enc(ext, im, params):
        ok, buf = cv2.imencode(ext, im, params)
        assert ok
        return buf.tobytes()

    def fit(im, side):
        h0, w0 = im.shape[:2]
        s = min(1.0, side / max(h0, w0))
        return im if s >= 1 else cv2.resize(im, (round(w0 * s), round(h0 * s)), interpolation=cv2.INTER_AREA)

    def heat_bgra(h8):
        v = h8.astype(np.float32) / 255
        a = np.clip((v - 0.1) / 0.9, 0, 1)    # 진하기 = 근거 크기에 비례(0.1 이하 번짐만 투명). 무지개색은 금속 광택과 섞여 안 읽힌다
        g = np.clip((v - 0.7) / 0.3, 0, 1)    # 한 가지 색(빨강), 정점 부근만 노랑
        return np.dstack([np.zeros_like(v), g * 255, np.full_like(v, 255), a * 255]).astype(np.uint8)

    dst = os.path.join(args.out, name)
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    for d in ("large", "thumbs", "heat"):
        os.makedirs(os.path.join(dst, d))

    budget = args.zip_mib * 2 ** 20 - len(shown) * 14000   # 썸네일·지도 몫(장당 약 14KB)을 뺀 큰 사진 예산
    for side, q in LARGE_CANDS:
        larges = [enc(".webp", fit(cv2.imread(r["_path"]), side), [cv2.IMWRITE_WEBP_QUALITY, q]) for r in shown]
        if sum(map(len, larges)) <= budget:
            break

    items, review = [], []
    for i, (r, large) in enumerate(zip(shown, larges), 1):
        d = recs[tag][r["file"]]
        h8 = maps["%s/%s" % (tag, r["file"])]
        im = cv2.imread(r["_path"])
        h0, w0 = im.shape[:2]
        heat = heat_bgra(h8)
        small = fit(im, args.thumb_w).astype(np.float32)   # 썸네일에는 히트맵을 구워 넣는다(목록에서 바로 보이게)
        hs = cv2.resize(heat, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32)
        al = hs[:, :, 3:4] / 255 * 0.7
        thumb = (small * (1 - al) + hs[:, :, :3] * al).astype(np.uint8)
        for sub_dir, ext, blob in (("large", "webp", large), ("heat", "png", enc(".png", heat, [])),
                                   ("thumbs", "webp", enc(".webp", thumb, [cv2.IMWRITE_WEBP_QUALITY, 70]))):
            with open(os.path.join(dst, sub_dir, "%04d.%s" % (i, ext)), "wb") as f:
                f.write(blob)
        label = r["label"].strip()
        labels = "+".join(x for x in (label, (r.get("label2") or "").strip(), (r.get("label3") or "").strip()) if x)
        pred = CLASS_TO_LABEL.get(d["pred"], d["pred"])
        # 지도는 사진마다 정점 기준으로 정규화돼 있어, 모델이 정상으로 본 사진도 같은 진하기로 보인다 — 표시해 둔다
        over = label == "정상" and float(d["ds"]) >= 0.5
        missed = "" if float(d["ds"]) >= 0.5 else " · 근거 약함" if label == "정상" else " · ⚠미검(근거 약함)"
        items.append({"id": i, "file": r["file"], "w": w0, "h": h0, "gt": OVER if over else label,
                      "info": "기존 라벨 %s · 모델 %s (결함 점수 %.2f)%s" % (labels, pred, float(d["ds"]), missed)})
        review.append([i, r["file"], label, (r.get("label2") or "").strip(), tag, pred, d["ds"],
                       d["ds_top"], d["ds_rnd"], d["px"], d["py"]])

    with open(os.path.join(dst, "items.js"), "w", encoding="utf-8") as f:
        f.write("const SHEET = %s;\nconst ITEMS = %s;\n" % (json.dumps(name), json.dumps(items, ensure_ascii=False)))
    with open(os.path.join(dst, "label.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(review_html(args.show == "normal"))
    with open(os.path.join(dst, "review_map.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "file", "label", "label2", "model", "pred_label", "defect_score",
                    "ds_after_top_mask", "ds_after_random_mask", "peak_x", "peak_y"])
        w.writerows(review)
    zpath = shutil.make_archive(dst, "zip", root_dir=args.out, base_dir=name)
    mib = os.path.getsize(zpath) / 2 ** 20
    print("패키지 %s — %d장 · 큰 사진 %dpx q%d · zip %.1f MiB%s" % (
        zpath, len(items), side, q, mib, "" if mib <= args.zip_mib else "  ⚠ 한도 초과"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=[], metavar="TAG=WEIGHTS", help="예: A=v8A_s2026.pt B=v8B_s2026.pt")
    ap.add_argument("--multilabel", nargs="*", default=[], metavar="TAG", help="BCE 학습(트랙 B) 모델의 태그")
    ap.add_argument("--src", nargs="+", required=True, help="dataset_vN 루트")
    ap.add_argument("--split", default="val")
    ap.add_argument("--labels-from", default="", metavar="MANIFESTS_DIR",
                    help="라벨 정정본 폴더(예: ml/field_dataset/manifests_v8c) — 그 <split>_manifest.csv 의 라벨·행으로 교체")
    ap.add_argument("--rect", type=int, nargs=2, metavar=("W", "H"))
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--top-frac", type=float, default=0.10, help="가림 시험에서 가릴 상위 칸 비율")
    ap.add_argument("--seed", type=int, default=2026, help="무작위 가림 시드")
    ap.add_argument("--limit", type=int, default=0, help="앞에서 N장만 (동작 확인용)")
    ap.add_argument("--out", required=True, help="출력 폴더")
    ap.add_argument("--name", default="cam_review", help="판정 패키지 이름 (뒤에 _TAG 가 붙는다)")
    ap.add_argument("--thumb-w", type=int, default=360, help="패키지 썸네일 긴 변(px)")
    ap.add_argument("--zip-mib", type=float, default=19.5, help="패키지 zip 목표 크기 (노션 직접 첨부 20MiB)")
    ap.add_argument("--parts", type=int, default=1,
                    help="패키지를 N부로 나눈다(_p1.._pN) — 한 zip 에 넣으면 사진 품질이 한도에 눌릴 때")
    ap.add_argument("--package-only", action="store_true", help="저장된 요약·지도로 패키지만 다시 만든다")
    ap.add_argument("--show", choices=["defect", "normal"], default="defect",
                    help="패키지 대상 — defect: 결함 라벨 + 과검(판정용) · normal: 정상 라벨을 모델도 정상으로 본 것(열람용)")
    args = ap.parse_args()

    import numpy as np

    rows = load_rows(args.src, args.split)
    if args.labels_from:  # 라벨 정정본 반영 — (package, id) 로 대조하고, 정정본에 없는 행(삭제분)은 뺀다
        with open(os.path.join(args.labels_from, "%s_manifest.csv" % args.split), encoding="utf-8-sig") as f:
            new = {(r["package"], r["id"]): r for r in csv.DictReader(f)}
        kept = [r for r in rows if (r["package"], r["id"]) in new]
        assert len(kept) == len(new), "정정본 %d행 중 %d행만 데이터셋에서 찾았다" % (len(new), len(kept))
        n_chg = 0
        for r in kept:
            n = new[(r["package"], r["id"])]
            n_chg += r["label"].strip() != n["label"].strip()
            r["label"], r["label2"], r["label3"] = n["label"], n["label2"], n["label3"]
        print("라벨 정정본 %s: %d행 → %d행 (제외 %d · 주 라벨 변경 %d)" % (
            args.labels_from, len(rows), len(kept), len(rows) - len(kept), n_chg), flush=True)
        rows = kept
    rows = [r for r in rows if r["label"].strip() in LABEL_TO_CLASS]
    if args.show == "normal":
        rows = [r for r in rows if r["label"].strip() == "정상"]
    if args.limit:
        rows = rows[:args.limit]
    os.makedirs(args.out, exist_ok=True)
    csv_path = os.path.join(args.out, "cam_summary.csv")
    maps_path = os.path.join(args.out, "cam_maps.npz")

    if not args.package_only:
        assert args.models and args.rect, "--models 와 --rect 가 필요하다 (--package-only 가 아니면)"
        maps, recs, summaries = {}, {}, []
        for spec in args.models:
            tag, weights = spec.split("=", 1)
            recs[tag], s = run_model(tag, weights, tag in args.multilabel, rows, args, maps)
            summaries.append(s)
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["file", "label", "model", "pred_class", "defect_score", "top_defect",
                        "ds_after_top_mask", "ds_after_random_mask", "peak_x", "peak_y"])
            for r in rows:
                for t in recs:
                    d = recs[t][r["file"]]
                    w.writerow([r["file"], r["label"].strip(), t, d["pred"], d["ds"], d["top"],
                                d["ds_top"], d["ds_rnd"], d["px"], d["py"]])
        with open(os.path.join(args.out, "cam_summary.json"), "w", encoding="utf-8") as f:
            json.dump({"split": args.split, "labels_from": args.labels_from, "show": args.show, "rect": args.rect,
                       "top_frac": args.top_frac, "n_images": len(rows),
                       "models": summaries}, f, ensure_ascii=False, indent=2)
        np.savez_compressed(maps_path, **maps)

    # 패키지는 항상 저장본에서 만든다 (두 경로가 같은 입력을 쓰게)
    recs = {t: {f: {"pred": d["pred_class"], "ds": d["defect_score"], "ds_top": d["ds_after_top_mask"],
                    "ds_rnd": d["ds_after_random_mask"], "px": d["peak_x"], "py": d["peak_y"]}
                for f, d in by_file.items()} for t, by_file in load_summary(csv_path).items()}
    maps = dict(np.load(maps_path))
    for tag in recs:
        shown = [r for r in rows if "%s/%s" % (tag, r["file"]) in maps]
        if args.show == "normal":  # 과검(결함 점수 0.5 이상)은 판정 패키지에 이미 있다
            shown = [r for r in shown if float(recs[tag][r["file"]]["ds"]) < 0.5]
        size = -(-len(shown) // args.parts)  # 올림 나눗셈 — 매니페스트 순서대로 균등 분할
        for p in range(args.parts):
            name = "%s_%s" % (args.name, tag) + ("_p%d" % (p + 1) if args.parts > 1 else "")
            build_package(name, tag, shown[p * size:(p + 1) * size], recs, maps, args)


if __name__ == "__main__":
    main()
