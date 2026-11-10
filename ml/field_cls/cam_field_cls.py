# -*- coding: utf-8 -*-
r"""현장 분류 모델 CAM 히트맵 — 재학습 없이 "어느 부분 때문에 결함으로 봤나"를 지도로 뽑는다.

Classify 헤드가 conv → 평균풀링 → 선형이라 클래스 로짓 = mean_hw(W·A) + b 로 정확히 분해된다
(Grad-CAM 근사가 아니라 항등식 — 배치마다 assert). 지도 M:
  softmax(트랙 A)   : M = CAM[결함 1등] − CAM[good]  (평균 = 두 로짓의 차)
  multilabel(트랙 B): M = CAM[결함 1등]              (평균 = 그 헤드 로짓)
가림 시험: M 상위 칸(--top-frac)을 이미지 평균색으로 가린 뒤의 결함 점수를, 같은 수의 무작위 칸을
가렸을 때와 비교한다. 대상은 결함 라벨 전부 + 결함 점수 0.5 이상인 정상 라벨(과검).
전처리·결함 점수 정의는 eval_field_cls.py --rect 경로와 같다.

  python ml/field_cls/cam_field_cls.py --src C:/data/dataset_v7 --rect 1493 1120 \
      --models A=C:/data/weights_v8ab/v8A_s2026.pt B=C:/data/weights_v8ab/v8B_s2026.pt \
      --multilabel B --out C:/data/검수_20261111_CAM히트맵
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from eval_field_cls import load_rows  # noqa: E402
from field_labels import GOOD, LABEL_TO_CLASS  # noqa: E402


def b64(ext, arr, params=()):
    import cv2
    ok, buf = cv2.imencode(ext, arr, list(params))
    assert ok
    return base64.b64encode(buf.tobytes()).decode("ascii")


def run_model(tag, weights, multilabel, rows, args, thumbs):
    import cv2
    import numpy as np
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
                pos = m[j].clamp(min=0)
                h8 = (pos / pos.max().clamp(min=1e-6) * 255).byte().cpu().numpy()
                bgra = np.dstack([cv2.applyColorMap(h8, cv2.COLORMAP_JET), h8])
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
                    "heat": b64(".png", bgra),
                }
                if j in occ and r["file"] not in thumbs:
                    h0, w0 = ims[j].shape[:2]
                    small = cv2.resize(ims[j], (args.thumb_w, round(h0 * args.thumb_w / w0)),
                                       interpolation=cv2.INTER_AREA)
                    thumbs[r["file"]] = b64(".jpg", small, (cv2.IMWRITE_JPEG_QUALITY, 70))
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


HTML = r"""<!doctype html><html lang="ko"><meta charset="utf-8"><title>CAM 히트맵 검토</title>
<style>
body{font:14px/1.5 system-ui,"Malgun Gothic",sans-serif;margin:0;background:#111;color:#eee}
header{position:sticky;top:0;z-index:5;background:#1b1b1b;border-bottom:1px solid #333;padding:8px 12px;
 display:flex;flex-wrap:wrap;gap:12px;align-items:center}
select,button{font:inherit;background:#2a2a2a;color:#eee;border:1px solid #555;border-radius:4px;padding:3px 8px;cursor:pointer}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:10px;padding:10px}
.card{background:#1b1b1b;border-radius:6px;overflow:hidden}
.pic{position:relative}.pic img{display:block;width:100%}
.pic img.heat{position:absolute;inset:0;height:100%;opacity:var(--op,.6);pointer-events:none}
body.noheat .heat{display:none}
.meta{padding:6px 8px;font-size:13px}.meta small{color:#aaa}
.btns{display:flex;gap:6px;padding:0 8px 8px}.btns button.on{background:#2d6cdf;border-color:#2d6cdf}
.help{color:#aaa;font-size:12px;flex-basis:100%}
</style>
<header>
 <b>CAM 히트맵 검토</b>
 <label>모델 <select id="model"></select></label>
 <label>분류 <select id="cls"></select></label>
 <label><input type="checkbox" id="todo"> 미판정만</label>
 <label>진하기 <input type="range" id="op" min="0" max="1" step="0.05" value="0.6"></label>
 <button id="toggle">히트맵 켜기/끄기 (H)</button>
 <span id="count"></span>
 <button id="export">판정 CSV 내보내기</button>
 <div class="help">붉을수록 모델이 "결함"으로 기운 근거가 큰 곳입니다. 판정 — 적중: 히트맵이 실제 결함 위 ·
 부분: 결함과 다른 곳이 함께 · 빗나감: 결함이 아닌 곳 · 판단불가: 사진에서 결함 위치를 모르겠음.
 「가림 후」는 히트맵 상위 10% 영역을 가렸을 때의 결함 점수(괄호는 무작위 영역을 가렸을 때)입니다.</div>
</header>
<div id="grid"></div>
<script>
const D=/*DATA*/;
const KEY='cam_review_'+D.key, J=JSON.parse(localStorage.getItem(KEY)||'{}');
const CH=['적중','부분','빗나감','판단불가'], OVER='과검(정상 라벨)';
const $=id=>document.getElementById(id);
const kind=it=>it.label==='정상'?OVER:it.label;
$('model').innerHTML=D.models.map(m=>`<option>${m}</option>`).join('');
$('cls').innerHTML=['전체',...new Set(D.items.map(kind))].map(c=>`<option>${c}</option>`).join('');
const f3=v=>v==null?'–':v.toFixed(3);
function render(){
  const md=$('model').value, c=$('cls').value, todo=$('todo').checked;
  const its=D.items.filter(it=>(c==='전체'||kind(it)===c)&&!(todo&&J[it.f+'|'+md]));
  $('grid').innerHTML=its.map(it=>{const r=it.m[md], j=J[it.f+'|'+md];
    return `<div class="card"><div class="pic"><img loading="lazy" src="data:image/jpeg;base64,${it.img}">
<img class="heat" src="data:image/png;base64,${r.heat}"></div>
<div class="meta"><b>${it.f}</b> · 부품 ${it.part} · 라벨 <b>${it.label}${it.l2?' + '+it.l2:''}</b><br>
<small>${md}: ${r.pred} · 결함 점수 ${f3(r.ds)} (1등 결함 ${r.top}) · 가림 후 ${f3(r.ds_top)} (무작위 ${f3(r.ds_rnd)})</small></div>
<div class="btns">${CH.map(x=>`<button class="${j===x?'on':''}" data-k="${it.f}|${md}" data-v="${x}">${x}</button>`).join('')}</div></div>`;
  }).join('');
  const done=D.items.filter(it=>J[it.f+'|'+md]).length;
  $('count').textContent=`표시 ${its.length} · 판정 ${done}/${D.items.length}`;
}
$('grid').onclick=e=>{const b=e.target.closest('button[data-k]'); if(!b)return;
  if(J[b.dataset.k]===b.dataset.v) delete J[b.dataset.k]; else J[b.dataset.k]=b.dataset.v;
  localStorage.setItem(KEY,JSON.stringify(J));
  b.parentNode.querySelectorAll('button').forEach(x=>x.classList.toggle('on',J[x.dataset.k]===x.dataset.v));
  const md=$('model').value;
  $('count').textContent=$('count').textContent.replace(/판정 \d+/,'판정 '+D.items.filter(it=>J[it.f+'|'+md]).length);};
['model','cls','todo'].forEach(id=>$(id).onchange=render);
$('op').oninput=e=>document.body.style.setProperty('--op',e.target.value);
const tg=()=>document.body.classList.toggle('noheat');
$('toggle').onclick=tg; document.onkeydown=e=>{if(e.key==='h'||e.key==='H'||e.key==='ㅗ')tg();};
$('export').onclick=()=>{const L=Object.fromEntries(D.items.map(it=>[it.f,it.label]));
  const rows=['file,label,model,judgment',...Object.entries(J).map(([k,v])=>{const [f,m]=k.split('|');return [f,L[f],m,v].join(',');})];
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob(['\ufeff'+rows.join('\n')],{type:'text/csv'}));
  a.download='cam_judgment_'+D.key+'.csv'; a.click();};
render();
</script></html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True, metavar="TAG=WEIGHTS", help="예: A=v8A_s2026.pt B=v8B_s2026.pt")
    ap.add_argument("--multilabel", nargs="*", default=[], metavar="TAG", help="BCE 학습(트랙 B) 모델의 태그")
    ap.add_argument("--src", nargs="+", required=True, help="dataset_vN 루트")
    ap.add_argument("--split", default="val")
    ap.add_argument("--rect", type=int, nargs=2, metavar=("W", "H"), required=True)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--top-frac", type=float, default=0.10, help="가림 시험에서 가릴 상위 칸 비율")
    ap.add_argument("--seed", type=int, default=2026, help="무작위 가림 시드")
    ap.add_argument("--thumb-w", type=int, default=560, help="뷰어 이미지 가로(px)")
    ap.add_argument("--limit", type=int, default=0, help="앞에서 N장만 (동작 확인용)")
    ap.add_argument("--out", required=True, help="출력 폴더 (cam_viewer.html · cam_summary.csv · cam_summary.json)")
    args = ap.parse_args()

    rows = [r for r in load_rows(args.src, args.split) if r["label"].strip() in LABEL_TO_CLASS]
    if args.limit:
        rows = rows[:args.limit]
    os.makedirs(args.out, exist_ok=True)

    thumbs, recs, summaries = {}, {}, []
    for spec in args.models:
        tag, weights = spec.split("=", 1)
        recs[tag], s = run_model(tag, weights, tag in args.multilabel, rows, args, thumbs)
        summaries.append(s)
    tags = list(recs)

    with open(os.path.join(args.out, "cam_summary.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "label", "model", "pred_class", "defect_score", "top_defect",
                    "ds_after_top_mask", "ds_after_random_mask", "peak_x", "peak_y"])
        for r in rows:
            for t in tags:
                d = recs[t][r["file"]]
                w.writerow([r["file"], r["label"].strip(), t, d["pred"], d["ds"], d["top"],
                            d["ds_top"], d["ds_rnd"], d["px"], d["py"]])
    with open(os.path.join(args.out, "cam_summary.json"), "w", encoding="utf-8") as f:
        json.dump({"split": args.split, "rect": args.rect, "top_frac": args.top_frac, "n_images": len(rows),
                   "models": summaries}, f, ensure_ascii=False, indent=2)

    items = [{"f": r["file"], "part": r.get("part_no", ""), "label": r["label"].strip(),
              "l2": (r.get("label2") or "").strip(), "img": thumbs[r["file"]],
              "m": {t: recs[t][r["file"]] for t in tags}} for r in rows if r["file"] in thumbs]
    data = {"key": "%s_%s" % (args.split, "".join(tags)), "models": tags, "items": items}
    path = os.path.join(args.out, "cam_viewer.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(HTML.replace("/*DATA*/", json.dumps(data, ensure_ascii=False)))
    print("뷰어 %s — %d장, %.1f MiB" % (path, len(items), os.path.getsize(path) / 2 ** 20))


if __name__ == "__main__":
    main()
