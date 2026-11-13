# -*- coding: utf-8 -*-
"""label_detect.html 을 실제 브라우저로 돌려 보는 하네스 — 실물 현장 사진으로 클릭·드래그·키 입력을 재현한다.

사용법: python -X utf8 test_label_detect.py            (Edge · CH=chrome 환경변수로 크롬)
필요: playwright(파이썬) · Pillow · C:/data 의 10·11차 현장 사진. 사진 사본·화면 캡처·내려받은 CSV 는 임시 폴더에 둔다(깃 밖).
"""
import csv
import glob
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageOps
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
HTML = HERE / "label_detect.html"
URL = HTML.as_uri()
WORK = Path(tempfile.gettempdir()) / "label_detect_test"
T = WORK / "test_imgs"
SHOTS = WORK / "shots"
D = Path("C:/data")
SRC = [
    (D / "field_20261111/iphone13_RH_dh/IMG_4951.JPG", "a/IMG_4951.JPG"),   # 크레이터 크랙
    (D / "field_20261111/iphone13_RH_dh/IMG_4958.JPG", "a/IMG_4958.JPG"),   # 용락
    (D / "field_20261111/iphone13_RH_dh/IMG_5002.JPG", "a/IMG_5002.JPG"),   # 과볼록
    (D / "field_20261111/iphone13_RH_dh/IMG_5007.JPG", "a/IMG_5007.JPG"),   # 기공
    (D / "field_20261109/iphone13_dh/IMG_4271.JPG", "a/IMG_4271.JPG"),      # EXIF 회전 6
    (D / "field_20261111/labeling_iphone13_RH_dh_1111/large/0001.jpg", "pk1/0001.jpg"),     # 이름이 같은 두 사진
    (D / "field_20261111/labeling_iphone13pro_LH_sw_1111/large/0001.jpg", "pk2/0001.jpg"),
]
for s, d in SRC:
    (T / d).parent.mkdir(parents=True, exist_ok=True)
    if not (T / d).exists():
        shutil.copyfile(s, T / d)
SHOTS.mkdir(parents=True, exist_ok=True)
FILES = [str(T / d) for _, d in SRC]

ok = fail = 0
errors, dialogs = [], []


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
    print(("PASS " if cond else "FAIL ") + name + (" — " + str(detail) if detail and not cond else ""))


def labels(page):
    return page.evaluate("state.labels")


def canvas_drag(page, fx0, fy0, fx1, fy1):
    """캔버스 비율 좌표로 드래그 (화면에 보이는 부분 기준)."""
    b = page.locator("#cv").bounding_box()
    x0, y0, x1, y1 = b["x"] + fx0 * b["width"], b["y"] + fy0 * b["height"], b["x"] + fx1 * b["width"], b["y"] + fy1 * b["height"]
    page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2); page.mouse.move(x1, y1); page.mouse.up()


def canvas_click(page, fx, fy):
    b = page.locator("#cv").bounding_box()
    page.mouse.click(b["x"] + fx * b["width"], b["y"] + fy * b["height"])


def near(a, b, tol=0.003):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def new_page(ctx):
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
    page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
    page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
    page.goto(URL)
    return page


def add_files(page, files):
    page.set_input_files("#addFile", files)
    page.wait_for_function("ITEMS.length > 0 && ITEMS.every(x => x.thumb || x.bad) && !thumbBusy", timeout=120000)


with sync_playwright() as p:
    browser = p.chromium.launch(channel=os.environ.get("CH", "msedge"), headless=True)
    ctx = browser.new_context(viewport={"width": 1600, "height": 900}, accept_downloads=True)
    page = new_page(ctx)

    # ── 1. 빈 화면
    check("1 빈 화면에 놓는 자리 안내가 보인다", page.locator("#empty").is_visible() and "끌어다" in page.locator("#empty").inner_text())
    page.screenshot(path=str(SHOTS / "01_empty.png"))

    # ── 2. 사진 추가 (이름이 같은 두 사진 포함)
    add_files(page, FILES)
    items = page.evaluate("ITEMS.map(x => ({id: x.id, file: x.file, bytes: x.bytes, w: x.w, h: x.h, bad: !!x.bad}))")
    check("2 일곱 장이 전부 올라온다 (같은 이름 0001.jpg 두 장 포함)", len(items) == 7 and sum(1 for x in items if x["file"] == "0001.jpg") == 2, items)
    check("2 열 수 없는 사진이 없다", not any(x["bad"] for x in items))
    rot = next(x for x in items if x["file"] == "IMG_4271.JPG")
    exp = ImageOps.exif_transpose(Image.open(T / "a/IMG_4271.JPG")).size
    check("2 EXIF 회전 사진의 크기가 회전 적용 기준이다", (rot["w"], rot["h"]) == exp, (rot, exp))
    check("2 bytes 가 실제 파일 크기와 같다", all(x["bytes"] in {os.path.getsize(f) for f in FILES} for x in items))
    check("2 빈 화면 안내가 사라진다", not page.locator("#empty").is_visible())
    page.screenshot(path=str(SHOTS / "02_grid.png"))

    # ── 3. 편집기: 박스 그리기·종류·선택·이동·크기·삭제·확대
    page.locator(".card", has_text="IMG_4951.JPG").locator(".thumb").click()
    page.wait_for_function("ed && ed.img")
    key = page.evaluate("ed.it.key")
    page.keyboard.press("3")
    canvas_drag(page, 0.50, 0.52, 0.60, 0.60)
    L = labels(page)[key]
    check("3 키 3 → 드래그 = 크레이터 크랙 박스", len(L["boxes"]) == 1 and L["boxes"][0][4] == "크레이터 크랙" and near(L["boxes"][0][:4], [0.50, 0.52, 0.10, 0.08]), L)
    page.keyboard.press("2")
    canvas_drag(page, 0.20, 0.20, 0.24, 0.25)
    L = labels(page)[key]
    check("3 키 2 → 드래그 = 기공 박스 (두 번째)", len(L["boxes"]) == 2 and L["boxes"][1][4] == "기공" and near(L["boxes"][1][:4], [0.20, 0.20, 0.04, 0.05]), L)
    check("3 그린 직후에는 선택이 없다", page.evaluate("ed.sel") == -1)
    canvas_click(page, 0.55, 0.56)
    check("3 클릭 = 박스 선택", page.evaluate("ed.sel") == 0)
    check("3 선택하면 그리기 종류도 그 박스 종류로 바뀐다", page.evaluate("state.cls") == "크레이터 크랙")
    page.keyboard.press("4")
    check("3 선택 후 키 4 = 종류 바꾸기(용락)", labels(page)[key]["boxes"][0][4] == "용락")
    page.keyboard.press("3")
    canvas_drag(page, 0.55, 0.56, 0.65, 0.66)   # 안쪽 드래그 = 이동 (+0.10, +0.10)
    L = labels(page)[key]
    check("3 선택 박스 안쪽 드래그 = 이동", near(L["boxes"][0][:4], [0.60, 0.62, 0.10, 0.08]) and L["boxes"][0][4] == "크레이터 크랙" and len(L["boxes"]) == 2, L)
    canvas_drag(page, 0.70, 0.70, 0.75, 0.74)   # 오른쪽 아래 모서리 = 크기
    L = labels(page)[key]
    check("3 모서리 드래그 = 크기 조절", near(L["boxes"][0][:4], [0.60, 0.62, 0.15, 0.12]), L)
    page.screenshot(path=str(SHOTS / "03_editor.png"))
    canvas_click(page, 0.22, 0.22)
    check("3 겹치지 않는 다른 박스 선택", page.evaluate("ed.sel") == 1)
    page.keyboard.press("Delete")
    L = labels(page)[key]
    check("3 Delete = 선택 박스 삭제", len(L["boxes"]) == 1 and L["boxes"][0][4] == "크레이터 크랙", L)
    # 확대 후 작은 박스
    b = page.locator("#cv").bounding_box()
    w0 = page.evaluate("cv.width")
    page.mouse.move(b["x"] + 0.3 * b["width"], b["y"] + 0.3 * b["height"])
    for _ in range(6):
        page.mouse.wheel(0, -200)
    page.wait_for_timeout(200)
    w1 = page.evaluate("cv.width")
    check("3 휠 = 확대", w1 > w0 * 2, (w0, w1))
    # 확대된 화면에서 보이는 한 점 근처에 작은 박스: 화면 좌표 → 캔버스 비율을 직접 계산해 비교
    vb = page.locator(".ewrap").bounding_box()
    cx, cy = vb["x"] + vb["width"] / 2, vb["y"] + vb["height"] / 2
    r = page.evaluate("(() => { const r = cv.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
    page.keyboard.press("2")
    page.mouse.move(cx, cy); page.mouse.down(); page.mouse.move(cx + 20, cy + 15); page.mouse.move(cx + 40, cy + 30); page.mouse.up()
    L = labels(page)[key]
    expb = [(cx - r[0]) / r[2], (cy - r[1]) / r[3], 40 / r[2], 30 / r[3]]
    check("3 확대 상태에서 그린 작은 박스의 좌표가 맞다", len(L["boxes"]) == 2 and near(L["boxes"][1][:4], expb, 0.001) and L["boxes"][1][4] == "기공", (L["boxes"], expb))
    page.screenshot(path=str(SHOTS / "04_zoom.png"))
    page.locator("#cv").dblclick(position={"x": 5, "y": 5})
    check("3 더블클릭 = 100%", page.evaluate("cv.width") == w0)
    L = labels(page)[key]
    check("3 더블클릭이 박스를 만들거나 지우지 않는다", len(L["boxes"]) == 2, L)
    page.fill("#ememo", '메모 "따옴표", 쉼표')
    page.locator("#einfo").click()

    # ── 4. 결함 없음 표시
    page.keyboard.press("1")
    check("4 박스가 있으면 결함 없음 표시를 거부하고 안내한다", not labels(page)[key].get("none") and page.locator("#emsg").inner_text() != "")
    page.keyboard.press("d")
    page.wait_for_function("ed && ed.img && ed.it.file === 'IMG_4958.JPG'")
    k2 = page.evaluate("ed.it.key")
    page.keyboard.press("1")
    check("4 키 1 = 결함 없음 표시", labels(page)[k2]["none"] is True and labels(page)[k2]["boxes"] == [])
    page.keyboard.press("1")
    check("4 다시 누르면 해제되고 항목이 사라진다", k2 not in labels(page))
    page.keyboard.press("1")
    canvas_drag(page, 0.4, 0.4, 0.5, 0.5)
    check("4 결함 없음 상태에서 박스를 그리면 표시가 풀린다", labels(page)[k2]["none"] is False and len(labels(page)[k2]["boxes"]) == 1)
    page.keyboard.press("w")
    check("4 W = 박스 전부 삭제 → 항목 사라짐", k2 not in labels(page))
    page.keyboard.press("1")
    page.screenshot(path=str(SHOTS / "05_none.png"))
    page.keyboard.press("ArrowRight")
    page.wait_for_function("ed && ed.img && ed.it.file === 'IMG_5002.JPG'")
    page.keyboard.press("a")
    page.wait_for_function("ed && ed.img && ed.it.file === 'IMG_4958.JPG'")
    check("4 → / A 로 이전·다음 이동", True)
    page.keyboard.press("Escape")
    check("4 Esc = 편집기 닫기", page.locator("#editor").is_hidden())

    # ── 5. 목록: 완료 표시·박스 겹쳐 보기·필터
    check("5 완료 카드 2장", page.locator(".card.done").count() == 2)
    check("5 목록 사진 위에 박스 2개가 겹쳐 보인다", page.locator(".card", has_text="IMG_4951.JPG").locator(".tw i").count() == 2)
    check("5 진행 문구", "7장 중 2장 완료 · 박스 2개" in page.locator("#count").inner_text(), page.locator("#count").inner_text())
    page.screenshot(path=str(SHOTS / "06_grid_done.png"))
    for v, n in (("todo", 5), ("boxed", 1), ("none", 1), ("all", 7)):
        page.select_option("#view", v)
        check(f"5 보기 {v} = {n}장", page.locator(".card").count() == n, page.locator(".card").count())
    page.select_option("#clsf", "크레이터 크랙")
    check("5 결함 필터 크레이터 크랙 = 1장", page.locator(".card").count() == 1)
    page.select_option("#clsf", "용락")
    check("5 결함 필터 용락 = 0장", page.locator(".card").count() == 0)
    page.select_option("#clsf", "")

    # ── 6. CSV 내려받기
    dialogs.clear()
    page.click("#save")
    check("6 이름이 없으면 내려받기를 막는다", any("이름" in d for d in dialogs), dialogs)
    page.fill("#who", "시험자")
    with page.expect_download() as dl:
        page.click("#save")
    out = WORK / "out.csv"
    dl.value.save_as(str(out))
    check("6 파일 이름", dl.value.suggested_filename == "defect_boxes_시험자.csv", dl.value.suggested_filename)
    raw = out.read_bytes()
    check("6 UTF-8 BOM (엑셀에서 한글이 깨지지 않게)", raw[:3] == b"\xef\xbb\xbf")
    rows = list(csv.DictReader(open(out, encoding="utf-8-sig", newline="")))
    check("6 열 구성", list(rows[0].keys()) == ["file", "bytes", "width", "height", "boxes", "none", "memo", "labeler"], list(rows[0].keys()))
    check("6 행 수 = 손댄 사진 2장", len(rows) == 2, len(rows))
    r1 = next(r for r in rows if r["file"] == "IMG_4951.JPG")
    r2 = next(r for r in rows if r["file"] == "IMG_4958.JPG")
    bx = json.loads(r1["boxes"])
    check("6 박스 행: 좌표·종류·크기·bytes·메모·작업자", len(bx) == 2 and bx[0][4] == "크레이터 크랙" and bx[1][4] == "기공" and r1["none"] == "0"
          and (int(r1["width"]), int(r1["height"])) == Image.open(T / "a/IMG_4951.JPG").size and int(r1["bytes"]) == os.path.getsize(T / "a/IMG_4951.JPG")
          and r1["memo"] == '메모 "따옴표", 쉼표' and r1["labeler"] == "시험자", r1)
    check("6 결함 없음 행", r2["none"] == "1" and json.loads(r2["boxes"]) == [], r2)
    before = labels(page)

    # ── 7. 창을 닫았다 다시 열기 → 같은 사진을 다시 올리면 복원
    page.reload()
    check("7 다시 열면 사진은 없고 저장된 작업 안내가 뜬다", page.evaluate("ITEMS.length") == 0 and "저장된 작업 2장" in page.locator("#saved").inner_text(), page.locator("#saved").inner_text())
    page.screenshot(path=str(SHOTS / "07_reopen.png"))
    add_files(page, FILES)
    check("7 같은 사진을 다시 올리면 박스가 그대로 나타난다", page.locator(".card.done").count() == 2 and labels(page) == before)
    check("7 이름·보기 설정도 유지", page.input_value("#who") == "시험자")

    # ── 8. 저장 비우기 → CSV 불러오기로 복원
    page.click("#reset")
    check("8 저장 비우기", labels(page) == {} and page.locator(".card.done").count() == 0)
    dialogs.clear()
    page.set_input_files("#loadFile", str(out))
    page.wait_for_function("Object.keys(state.labels).length === 2")
    after = labels(page)
    same = all(after[k]["boxes"] == before[k]["boxes"] and bool(after[k].get("none")) == bool(before[k].get("none"))
               and after[k]["memo"] == before[k]["memo"] and after[k]["who"] == "시험자" for k in before)   # 이름을 적기 전에 그린 박스도 내려받을 때 이름이 채워진다
    check("8 CSV 불러오기 = 내려받은 내용 그대로 복원", same and set(after) == set(before), (after, before))
    check("8 불러오기 결과 안내", any("적용 2건" in d for d in dialogs), dialogs)
    # 다시 내려받아 바이트 비교 (왕복)
    with page.expect_download() as dl:
        page.click("#save")
    out2 = WORK / "out2.csv"
    dl.value.save_as(str(out2))
    check("8 불러온 뒤 다시 내려받으면 같은 파일", out2.read_bytes() == raw)
    page.close()

    # ── 9. 끌어다 놓기 (drop 이벤트) — 새 창, 사진 + CSV 를 한꺼번에
    ctx2 = browser.new_context(viewport={"width": 1600, "height": 900}, accept_downloads=True)
    page = new_page(ctx2)
    page.evaluate("(() => { const i = document.createElement('input'); i.type = 'file'; i.multiple = true; i.id = 'tmp'; i.hidden = true; document.body.appendChild(i); })()")
    page.set_input_files("#tmp", FILES + [str(out)])
    page.evaluate("""(() => { const dt = new DataTransfer(); for (const f of document.getElementById('tmp').files) dt.items.add(f);
        window.__dt = dt; window.dispatchEvent(new DragEvent('dragenter', {dataTransfer: dt, bubbles: true})); })()""")
    check("9 끌고 들어오면 놓는 자리 강조가 뜬다", page.locator("#dropHi").is_visible())
    page.screenshot(path=str(SHOTS / "08_dragover.png"))
    dialogs.clear()
    page.evaluate("window.dispatchEvent(new DragEvent('drop', {dataTransfer: window.__dt, bubbles: true, cancelable: true}))")
    page.wait_for_function("ITEMS.length === 7 && ITEMS.every(x => x.thumb) && !thumbBusy && Object.keys(state.labels).length === 2", timeout=120000)
    check("9 놓으면 사진 7장 + CSV 2건이 한 번에 들어온다", page.locator(".card.done").count() == 2 and page.locator("#dropHi").is_hidden(), dialogs)
    dialogs.clear()
    page.evaluate("window.dispatchEvent(new DragEvent('drop', {dataTransfer: window.__dt, bubbles: true, cancelable: true}))")
    page.wait_for_timeout(500)
    check("9 같은 사진을 또 놓아도 중복되지 않는다", page.evaluate("ITEMS.length") == 7)

    # ── 10. 폴더 놓기: 하위 폴더까지 전부 꺼내는지 (브라우저의 폴더 항목 모양을 흉내 낸 객체로)
    n = page.evaluate("""(async () => {
        const fs = [...document.getElementById('tmp').files].filter(f => /jpe?g$/i.test(f.name));
        const fileEn = f => ({isFile: true, file: cb => cb(f)});
        const dirEn = (kids, per) => ({isDirectory: true, createReader() { let i = 0; return {readEntries(cb) { cb(kids.slice(i, i += per)); }}; }});
        const tree = dirEn([fileEn(fs[0]), dirEn([fileEn(fs[1]), fileEn(fs[2])], 1), fileEn(fs[3]), fileEn(fs[4])], 2);
        const got = await filesFromDrop({files: [], items: [{kind: 'file', webkitGetAsEntry: () => tree}]});
        return got.map(f => f.name);
    })()""")
    check("10 폴더(하위 폴더 포함)에서 파일 5개를 전부 꺼낸다", len(n) == 5 and len(set(n)) == 5, n)
    page.close()

    # ── 11. 단축키: 라벨링 도구에서 쓰던 설정을 처음 한 번 가져온다 (거기에 되쓰지 않는다)
    ctx3 = browser.new_context(viewport={"width": 1600, "height": 900})
    page = new_page(ctx3)
    lab = [["KeyS", "기공"], ["KeyJ", "prev"], ["KeyC", "편용접"], ["KeyE", "mode:crop"], ["Digit1", "정상"], ["KeyL", "next"]]
    page.evaluate("k => localStorage.setItem('field-labels:keymap', JSON.stringify(k))", lab)
    page.reload()
    km = page.evaluate("keymap")
    check("11 라벨링 도구 단축키 중 이 도구에 있는 동작만 가져온다", km == [["KeyS", "기공"], ["KeyJ", "prev"], ["Digit1", "정상"], ["KeyL", "next"]], km)
    add_files(page, FILES[:3])
    page.locator(".card").first.locator(".thumb").click()
    page.wait_for_function("ed && ed.img")
    page.keyboard.press("3")
    check("11 가져온 키맵에 없는 키(3)는 동작하지 않는다", page.evaluate("state.cls") == "기공")
    page.evaluate("state.cls = '용락'")
    page.keyboard.press("s")
    check("11 가져온 키(S = 기공)가 동작한다", page.evaluate("state.cls") == "기공")
    page.keyboard.press("l")
    page.wait_for_function("ed && ed.img && ed.idx === 1")
    check("11 가져온 키(L = 다음 사진)가 동작한다", True)
    page.click("#keyCfg2")
    page.screenshot(path=str(SHOTS / "09_keypanel.png"))
    page.select_option("#kpRows tr:nth-child(1) .kact", "용락")
    check("11 설정을 바꾸면 이 도구 키에만 저장된다", page.evaluate("JSON.parse(localStorage.getItem('field-detect:keymap'))")[0] == ["KeyS", "용락"]
          and page.evaluate("JSON.parse(localStorage.getItem('field-labels:keymap'))") == lab)
    page.click("#kpClose")
    page.keyboard.press("Escape")
    page.close()

    # ── 12. 기본 단축키 안내 (저장본이 없을 때)
    ctx4 = browser.new_context(viewport={"width": 1600, "height": 900})
    page = new_page(ctx4)
    leg = page.locator("#keysTop").inner_text()
    check("12 기본 단축키 안내", all(s in leg for s in ["결함 없음", "기공", "크레이터 크랙", "용락", "과볼록", "박스 전부 삭제", "이전 사진", "다음 사진"]), leg)

    # ── 13. 여러 장: 원본 100장을 한 번에 (미리보기 준비 시간)
    many = sorted(glob.glob(str(D / "field_20261111/iphone13_RH_dh/*.JPG")))[:100]
    t0 = time.time()
    add_files(page, many)
    dt = time.time() - t0
    check("13 원본 100장이 전부 올라오고 미리보기가 만들어진다", page.evaluate("ITEMS.length") == 100 and page.evaluate("ITEMS.filter(x => x.thumb).length") == 100)
    print("   원본 100장(약 %dMB) 미리보기 준비 %.1f초" % (sum(os.path.getsize(f) for f in many) / 1e6, dt))
    page.screenshot(path=str(SHOTS / "10_grid100.png"))
    page.locator(".card").nth(40).locator(".thumb").click()
    page.wait_for_function("ed && ed.img")
    t0 = time.time()
    for i in range(10):
        page.keyboard.press("d")
        page.wait_for_function("ed && ed.img && ed.idx === %d" % (41 + i))
    print("   편집기 다음 사진 넘기기 평균 %.2f초" % ((time.time() - t0) / 10))
    page.close()
    browser.close()

check("콘솔·페이지 오류 없음", not errors, errors)
print("\n결과: PASS %d · FAIL %d · 화면 캡처 %s" % (ok, fail, SHOTS))
sys.exit(1 if fail else 0)
