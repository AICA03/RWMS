# -*- coding: utf-8 -*-
"""크랙 라벨 전수 재검토 패키지 생성 — 2·3·4차 통합 (크랙 → 용락 오분류 의심, 10-23 사용자 지시).

세 수집의 merged_labels 에서 주/보조 라벨이 '크레이터 크랙'인 사진을 전부 모아, 팀이
[크랙 유지 / 용락으로 변경 / 기타] 판정 후 CSV 로 돌려줄 수 있는 자립형 HTML 을 만든다.
이미지 출처는 각 라벨링 패키지의 large/ (EXIF 회전 구움 — 박스 좌표계 일치).

산출: C:\data\crack_review_1023\ (images + index.html) + C:\data\crack_review_1023.zip
판정 CSV 는 각 차수 병합 스크립트의 OVERRIDES 로 반영한다. 2차·3차 반영 시 파생물
(dataset v2·v3, bbox_v3, 봉인 시험셋) 재생성 영향은 반영 시점에 별도 판단.
"""
import csv
import json
import os
import shutil
import sys
import zipfile

sys.stdout.reconfigure(encoding="utf-8")
OUT = r"C:\data\crack_review_1023"
os.makedirs(os.path.join(OUT, "images"), exist_ok=True)

COLLECTIONS = [
    ("2차", r"C:\data/field_20261015", {
        "labeling_dslr_dahye": ("DSLR", "dslr"),
        "labeling_iphone13pro_sungwoo": ("성우폰", "sw"),
        "labeling_iphone13_somin": ("소민폰", "sm")}),
    ("3차", r"C:\data/field_20261020", {
        "labeling_iphone13pro_sungwoo_1020": ("성우폰", "sw3"),
        "labeling_iphone13pro_sungwoo_boryu_1020": ("성우폰·보류", "sw3b"),
        "labeling_galaxy_s25_gs_1020": ("갤럭시", "gx3"),
        "labeling_galaxy_s25_gs_boryu_1020": ("갤럭시·보류", "gx3b")}),
    ("4차", r"C:\data/field_20261022", {
        "labeling_iphone13_dh_1022": ("아이폰", "dh4"),
        "labeling_galaxy_s25_gs_1022": ("갤럭시", "gx4"),
        "labeling_pegijang_1022": ("폐기장", "pg4")}),
]

items = []
for coll, root, pkgs in COLLECTIONS:
    part_of = {}
    pg_path = os.path.join(root, "part_groups.csv")
    if os.path.exists(pg_path):
        rows = list(csv.DictReader(open(pg_path, encoding="utf-8-sig")))
        has_pkg = rows and "package" in rows[0]
        for r in rows:
            pkg_key = r["package"] if has_pkg else "labeling_iphone13pro_sungwoo"
            for i in (r.get("사진_id(전체)") or "").split():
                part_of[(pkg_key, int(i))] = r["part_no"]
    for r in csv.DictReader(open(os.path.join(root, "merged_labels.csv"), encoding="utf-8-sig")):
        is_main = r["label"] == "크레이터 크랙"
        is_sub = r.get("label2") == "크레이터 크랙"
        if not (is_main or is_sub) or r["package"] not in pkgs:
            continue
        pkg = r["package"]
        i = int(r["id"])
        name, short = pkgs[pkg]
        dst_name = "%s_%04d.jpg" % (short, i)
        shutil.copy2(os.path.join(root, pkg, "large", "%04d.jpg" % i),
                     os.path.join(OUT, "images", dst_name))
        boxes = json.loads(r["boxes"]) if r["boxes"].strip() else []
        items.append({"key": "%s_%d" % (short, i), "img": "images/" + dst_name, "id": i,
                      "pkg": coll + " " + name, "part": part_of.get((pkg, i), ""),
                      "label": r["label"], "label2": r.get("label2", ""),
                      "kind": "주" if is_main else "보조", "boxes": boxes,
                      "package": pkg, "file": r["file"], "coll": coll})

items.sort(key=lambda x: (x["coll"], x["pkg"], x["id"]))
from collections import Counter
print("대상 %d장:" % len(items), dict(Counter(x["coll"] for x in items)),
      "(주 %d / 보조 %d)" % (sum(1 for x in items if x["kind"] == "주"),
                             sum(1 for x in items if x["kind"] == "보조")))

PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>크랙 → 용락 재검토</title>
<style>
body{font-family:sans-serif;margin:0;background:#f4f4f4;color:#222}
header{position:sticky;top:0;z-index:2;background:#fff;border-bottom:1px solid #ccc;padding:10px 16px;display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;font-size:14px}
header input[type=text]{width:90px}
.help{flex-basis:100%;color:#666;font-size:12px}
main{padding:12px 16px;display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:14px}
.card{background:#fff;border:2px solid #bbb;border-radius:8px;padding:8px;font-size:13px}
.card.done{border-color:#2e7d32;background:#f1f8f1}
.card.yr{border-color:#c62828;background:#fdf2f2}
.imgwrap{position:relative;display:block}
.imgwrap img{width:100%;display:block;border-radius:4px}
.bx{position:absolute;border:2px solid #ff1744;pointer-events:none}
.meta{margin:5px 0;font-size:13px}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.row label{cursor:pointer}
.row input.memo{flex:1;min-width:120px}
button{cursor:pointer}
</style></head><body>
<header>
  <label>이름 <input type="text" id="who" placeholder="홍길동"></label>
  <span id="count"></span>
  <button id="save">CSV 내려받기</button>
  <button id="load">CSV 불러오기</button>
  <input type="file" id="loadFile" accept=".csv" multiple hidden>
  <span class="help">크랙으로 라벨된 사진 전수입니다. <b>크랙 유지 / 용락으로 변경 / 기타(메모)</b> 중 하나를 고르세요.
  빨간 상자 = 라벨러 표시 비드 · 사진 클릭 = 원본 크기 새 탭 · 판정하면 카드가 초록(유지)/빨강(용락)으로 바뀝니다.
  저장은 브라우저별 — 끝나면 CSV 내려받아 김대호에게.</span>
</header>
<main id="grid"></main>
<script>
const ITEMS = __ITEMS__;
const KEY = 'crack-review-all-1023';
let st = {who:'', d:{}};
try{ Object.assign(st, JSON.parse(localStorage.getItem(KEY)||'{}')); }catch(e){}
const persist = () => { try{ localStorage.setItem(KEY, JSON.stringify(st)); }catch(e){} };
const $ = id => document.getElementById(id);
$('who').value = st.who;
$('who').oninput = () => { st.who = $('who').value.trim(); persist(); };

function card(it){
  const el = document.createElement('div');
  const d = st.d[it.key] || {};
  el.className = 'card' + (d.v==='유지' ? ' done' : d.v==='용락' ? ' yr' : d.v==='기타' ? ' done' : '');
  const boxes = it.boxes.map(b => '<div class="bx" style="left:'+(b[0]*100)+'%;top:'+(b[1]*100)+'%;width:'+(b[2]*100)+'%;height:'+(b[3]*100)+'%"></div>').join('');
  el.innerHTML =
    '<div class="meta"><b>'+it.pkg+' #'+it.id+'</b> · '+it.part+' · 현재: '+it.label+(it.label2?' / 보조 '+it.label2:'')+' <span style="color:#888">('+it.kind+' 라벨)</span></div>'
    + '<a class="imgwrap" href="'+it.img+'" target="_blank"><img loading="lazy" src="'+it.img+'">'+boxes+'</a>'
    + '<div class="row" style="margin-top:6px">'
    + '<label><input type="radio" name="r_'+it.key+'" value="유지"'+(d.v==='유지'?' checked':'')+'> 크랙 유지</label>'
    + '<label><input type="radio" name="r_'+it.key+'" value="용락"'+(d.v==='용락'?' checked':'')+'> <b style="color:#c62828">용락으로 변경</b></label>'
    + '<label><input type="radio" name="r_'+it.key+'" value="기타"'+(d.v==='기타'?' checked':'')+'> 기타</label>'
    + '<input class="memo" placeholder="메모 (선택)" value="'+(d.m||'').replace(/"/g,'&quot;')+'">'
    + '</div>';
  el.querySelectorAll('input[type=radio]').forEach(r => r.onchange = () => {
    st.d[it.key] = {v:r.value, m:el.querySelector('.memo').value, who:st.who}; persist(); render();
  });
  el.querySelector('.memo').oninput = ev => {
    const cur = st.d[it.key] || {}; cur.m = ev.target.value; cur.who = st.who; st.d[it.key] = cur; persist(); counter();
  };
  return el;
}
function counter(){
  const done = ITEMS.filter(it => (st.d[it.key]||{}).v).length;
  $('count').textContent = ITEMS.length + '장 중 ' + done + '장 판정 완료';
}
function render(){
  const g = $('grid'); g.innerHTML = '';
  ITEMS.forEach(it => g.appendChild(card(it)));
  counter();
}
$('save').onclick = () => {
  if(!st.who){ alert('이름을 적어 주세요.'); $('who').focus(); return; }
  const q = s => '"' + String(s==null?'':s).replace(/"/g,'""') + '"';
  const lines = ['key,collection,package,id,file,part_no,current,decision,memo,reviewer'];
  ITEMS.forEach(it => {
    const d = st.d[it.key]; if(!d || !d.v) return;
    lines.push([it.key, q(it.coll), q(it.package), it.id, q(it.file), q(it.part), q(it.label), q(d.v), q(d.m||''), q(d.who||st.who)].join(','));
  });
  if(lines.length===1){ alert('판정한 내용이 없습니다.'); return; }
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\\ufeff'+lines.join('\\n')],{type:'text/csv'}));
  a.download = 'crack_review_' + st.who + '.csv'; a.click();
};
$('load').onclick = () => $('loadFile').click();
$('loadFile').addEventListener('change', async ev => {
  let n = 0;
  for(const f of ev.target.files){
    const rows = (await f.text()).replace(/^\\ufeff/,'').split(/\\r?\\n/).map(l => l.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/).map(c => c.replace(/^"|"$/g,'').replace(/""/g,'"')));
    const head = rows.shift();
    const col = x => head.indexOf(x);
    for(const r of rows){
      if(r.length < 2) continue;
      const key = r[col('key')];
      if(ITEMS.some(it => it.key === key)){ st.d[key] = {v:r[col('decision')], m:r[col('memo')], who:r[col('reviewer')]}; n++; }
    }
  }
  persist(); render(); alert('적용 ' + n + '건');
  ev.target.value = '';
});
render();
</script></body></html>"""
open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(
    PAGE.replace("__ITEMS__", json.dumps(items, ensure_ascii=False)))

zp = OUT + ".zip"
if os.path.exists(zp):
    os.remove(zp)
with zipfile.ZipFile(zp, "w", zipfile.ZIP_STORED) as z:
    for dp, _, fs in os.walk(OUT):
        for f in fs:
            p = os.path.join(dp, f)
            z.write(p, os.path.relpath(p, os.path.dirname(OUT)))
print("zip: %.1fMB -> %s" % (os.path.getsize(zp) / 1e6, zp))
