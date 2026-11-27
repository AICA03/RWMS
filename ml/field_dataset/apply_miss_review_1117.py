# -*- coding: utf-8 -*-
r"""매번 놓치는 사진 재검(11/16 배포 · 65장) 판정을 각 차수 라벨 정본에 반영 (11-18 팀장 지시).

입력:
- 검수_20261116_공통놓침재검\csv_판정_1117\놓침재검_김대호_수정.csv  (김광수 판정 65행에서 팀장이 세 장을 고친 최종본)
- 검수_20261116_공통놓침재검\review_map.csv                          (재검 번호 ↔ 패키지 · 원래 id · 재검 당시 라벨)

규칙:
1) 재검은 라벨을 미리 채우지 않고 "내가 보기에 맞는 라벨"을 고르게 했다 → 판정의 label·label2·label3 이 그 사진의
   라벨 전부다. 세 열을 판정 그대로 넣는다(boxes·crop·memo 는 보존).
2) 반영 전에 정본의 지금 라벨이 재검 당시 라벨(review_map)과 같은지 65장 전부 확인한다 — 다르면 중단.
3) 수정 파일은 .bak_1118_* 로 백업하고, 다시 쓴 파일에서 바뀐 줄이 정정 대상 행뿐인지 확인한 뒤 덮어쓴다.

사용: python apply_miss_review_1117.py [--apply]   (기본 dry-run)
주의: manifests_v11_811 은 손대지 않는다 — 분할 동결 라벨 패치는 make_manifests_v11c.py 가 따로 한다.
"""
from __future__ import annotations

import csv
import io
import shutil
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
APPLY = "--apply" in sys.argv

DATA = Path(r"C:/data")
REVIEW = DATA / "검수_20261116_공통놓침재검"
JUDGED = REVIEW / "csv_판정_1117" / "놓침재검_김대호_수정.csv"
TAG_SRC = "놓침 재검 정정(11-17)"
STAMP = time.strftime("bak_1118_%H%M")
USE5 = {"정상", "기공", "크레이터 크랙", "용락", "과볼록"}
TRIPLE = ("label", "label2", "label3")

ROUNDS = {  # 차수 → (폴더, 라벨 정본) — 재검 65장이 걸친 차수만이 아니라 전부(패키지 → 차수 색인용)
    "2차": ("field_20261015", "merged_labels.csv"),
    "3차": ("field_20261020", "merged_labels.csv"),
    "4차": ("field_20261022", "merged_labels.csv"),
    "5차": ("field_20261027", "merged_labels.csv"),
    "6차": ("field_20261029", "merged_labels.csv"),
    "7차": ("field_20261102", "labels_final_1102_2121.csv"),
    "8차": ("field_20261103", "labels_final_1103_1107.csv"),
    "9차": ("field_20261106", "labels_final_1106_1872_v2.csv"),
    "10차": ("field_20261109", "labels_final_1109_1526.csv"),
    "11차": ("field_20261111", "labels_final_1111_1494.csv"),
}


def bare(pkg):
    """9~11차 합본의 package 값에는 labeling_ 접두사가 없다 — 대조는 접두사를 뗀 이름으로 한다."""
    return pkg[len("labeling_"):] if pkg.startswith("labeling_") else pkg


def read_master(path):
    raw = path.read_bytes().decode("utf-8-sig")
    rdr = csv.DictReader(io.StringIO(raw, newline=""))
    return raw, rdr.fieldnames[:], list(rdr)


def dump(header, rows, quote_all):
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=header, quoting=csv.QUOTE_ALL if quote_all else csv.QUOTE_MINIMAL)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def triple(r):
    return tuple((r.get(k) or "").strip() for k in TRIPLE)


# ── 정본 로드 + (패키지, id) 색인 ──
masters, index = {}, {}
for rd, (folder, name) in ROUNDS.items():
    path = DATA / folder / name
    raw, header, rows = read_master(path)
    quote_all = raw.startswith('"')
    assert dump(header, rows, quote_all) == raw, f"{path}: 다시 쓴 내용이 원본과 다르다(형식 추정 실패) — 손대지 않는다"
    masters[rd] = {"path": path, "raw": raw, "header": header, "rows": rows, "quote_all": quote_all}
    for i, r in enumerate(rows):
        key = (bare(r["package"]), int(r["id"]))
        assert key not in index, f"정본 키 중복 {key}"
        index[key] = (rd, i)

with open(REVIEW / "review_map.csv", encoding="utf-8-sig", newline="") as f:
    rmap = {int(r["id"]): r for r in csv.DictReader(f)}
with open(JUDGED, encoding="utf-8-sig", newline="") as f:
    judged = list(csv.DictReader(f))
assert len(judged) == len(rmap) == 65 and {int(r["id"]) for r in judged} == set(rmap), "재검 CSV 가 65장 전부가 아니다"

# ── 대조 + 정정 목록 ──
fixes = []   # (차수, 행 번호, 재검 번호, 파일, 옛 라벨, 새 라벨)
for r in sorted(judged, key=lambda r: int(r["id"])):
    rid = int(r["id"])
    m = rmap[rid]
    assert r["file"] == m["file"], f"#{rid}: 파일명 불일치 {r['file']} / {m['file']}"
    rd, i = index[(bare(m["package"]), int(m["src_id"]))]
    dst = masters[rd]["rows"][i]
    assert dst["file"] == m["orig_file"], f"#{rid}: 원본 파일명 불일치 {dst['file']} / {m['orig_file']}"
    new = triple(r)
    # 정본은 재검 당시 라벨이거나(반영 전) 이미 판정대로다(반영 뒤 다시 돌린 경우) — 그 밖이면 다른 이유로 바뀐 것
    assert triple(dst) in (triple(m), new), f"#{rid}: 정본 {triple(dst)} ≠ 재검 당시 {triple(m)}"
    assert new[0] in USE5 and all(x in USE5 - {"정상"} for x in new[1:] if x), f"#{rid}: 5종 밖 라벨 {new}"
    assert len({x for x in new if x}) == len([x for x in new if x]), f"#{rid}: 라벨 중복 {new}"
    assert new[0] != "정상" or not any(new[1:]), f"#{rid}: 정상인데 추가 결함이 있다 {new}"
    if new != triple(dst):
        fixes.append((rd, i, rid, r["file"], triple(dst), new))

print(f"{'APPLY' if APPLY else 'DRY-RUN'} — 재검 65장 전부 정본과 대조 통과(정본 라벨 = 재검 당시 라벨 또는 이미 반영된 판정)")
print(f"정정 대상 {len(fixes)}장 (나머지 {65 - len(fixes)}장은 판정이 정본과 같다 — 0장이면 이미 반영된 것):")
for rd, i, rid, fname, old, new in fixes:
    row = masters[rd]["rows"][i]
    print(f"  #{rid:>2} {fname:<14} {rd:>3} {row['package']} id {row['id']}: "
          f"{' + '.join(x for x in old if x)} → {' + '.join(x for x in new if x)}"
          + ("" if old[0] != new[0] else "   (추가 결함만)"))
print("차수별:", {rd: sum(1 for f in fixes if f[0] == rd) for rd in ROUNDS if any(f[0] == rd for f in fixes)})

if not APPLY:
    print("\n(dry-run — 파일 미변경. --apply 로 반영)")
    sys.exit(0)

# ── 반영: 바뀐 줄이 정정 대상 행뿐인지 확인한 뒤 백업 · 덮어쓰기 ──
for rd, i, _rid, _fname, _old, new in fixes:
    row = masters[rd]["rows"][i]
    row["label"], row["label2"], row["label3"] = new
    if TAG_SRC not in (row.get("source") or ""):
        row["source"] = ((row.get("source") or "") + "|" + TAG_SRC).lstrip("|")
for rd in sorted({f[0] for f in fixes}, key=list(ROUNDS).index):
    m = masters[rd]
    out = dump(m["header"], m["rows"], m["quote_all"])
    a, b = m["raw"].split("\r\n"), out.split("\r\n")
    changed = [n for n, (x, y) in enumerate(zip(a, b)) if x != y]
    want = sum(1 for f in fixes if f[0] == rd)
    assert len(a) == len(b) and len(changed) == want, f"{rd}: 바뀐 줄 {len(changed)} ≠ 정정 {want}"
    shutil.copy2(m["path"], str(m["path"]) + "." + STAMP)
    m["path"].write_bytes(b"\xef\xbb\xbf" + out.encode("utf-8"))
    print(f"{rd}: {m['path'].name} — {want}줄 변경 · 백업 .{STAMP}")

# ── 재검증: 쓴 파일을 다시 읽어 65장 전부 판정과 같은지 ──
bad = 0
for r in judged:
    m = rmap[int(r["id"])]
    rd, i = index[(bare(m["package"]), int(m["src_id"]))]
    _, _, rows = read_master(masters[rd]["path"])
    if triple(rows[i]) != triple(r):
        bad += 1
        print(f"!! 미반영 #{r['id']} {r['file']}: {triple(rows[i])} (기대 {triple(r)})")
print(f"재검증: 65장 중 불일치 {bad}건")
assert bad == 0
