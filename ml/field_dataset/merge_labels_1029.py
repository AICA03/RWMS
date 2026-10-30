# -*- coding: utf-8 -*-
"""6차 수집(10/29) 라벨 CSV 병합 + 검증 — 패키지 3개(갤럭시 v2 790 · 아이폰 918 · 폐기장 16).

사용법: python merge_labels_1029.py            (다운로드 폴더의 SOURCES 를 읽어 C:/data/field_20261029/merged_labels.csv 생성)

규칙
- 행이 어느 패키지 것인지는 (id, file) 이 패키지 items.js 와 일치하는지로 판별한다(갤럭시는 v2 패키지 — 누락 39장 합친 790장, id 전면 재부여).
- 같은 (package, id) 에 여러 파일의 행이 있으면: 사람 행 > 모델(프리필) 행 · 사람끼리는 라벨 있는 쪽 > 없는 쪽 · 둘 다 라벨이 있고 다르면 **충돌**로 보고하고 나중 파일을 임시 채택한다.
- 라벨 정리 규칙(10-30 팀장): label == label2 → label2 비움 · label == 정상 이고 label2 가 결함 → label2 를 메인으로 승격.
- 패키지에 있는데 어느 CSV 에도 없는 id 는 무라벨 행으로 보고한다(라벨 빈칸, labeler 빈칸).
- 산출: merged_labels.csv (package 열 포함) + merge_report_1029.md (확인 필요 항목).
"""
from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter, defaultdict

ROOT = r"C:/data/field_20261029"
DOWNLOADS = r"C:/Users/김대호/Downloads"
SOURCES = [  # 읽는 순서 = 충돌 시 나중 파일 우선
    "labels_김광수_0_600.csv",
    "labels_박수진_601-790.csv",
    "labels_신성우_1-918labeled.csv",
    "labels_김대호_폐기장_1029.csv",
]
PACKAGES = ["labeling_galaxy25_gs_1029v2", "labeling_iphone13_dh_1029", "labeling_폐기장_1029"]
DEFECTS = {"기공", "크레이터 크랙", "용락", "과볼록", "작업 누락", "편용접", "오버랩"}
ALLOWED = DEFECTS | {"정상", "라벨", "비드가 아닌 것", "삭제 요망", "기타"}
FIELDS = ["package", "id", "file", "label", "label2", "memo", "boxes", "crop", "labeler", "source"]


def load_items(pkg):
    s = open(os.path.join(ROOT, pkg, "items.js"), encoding="utf-8").read()
    items = json.loads(re.search(r"const ITEMS = (\[.*?\]);", s, re.S).group(1))
    return {int(it["id"]): it["file"] for it in items}


def main():
    pk_items = {p: load_items(p) for p in PACKAGES}
    rows_by_key: dict[tuple, list] = defaultdict(list)
    unmatched = []
    for src in SOURCES:
        with open(os.path.join(DOWNLOADS, src), encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                iid, fname = int(r["id"]), r["file"].strip()
                pkg = next((p for p in PACKAGES if pk_items[p].get(iid) == fname), None)
                if pkg is None:
                    unmatched.append((src, iid, fname)); continue
                rows_by_key[(pkg, iid)].append({**{k: (r.get(k) or "").strip() for k in ("label", "label2", "memo", "boxes", "crop", "labeler")},
                                                "package": pkg, "id": iid, "file": fname, "source": src})

    def is_human(r): return bool(r["labeler"]) and not r["labeler"].startswith("모델")

    merged, conflicts, rule_log = [], [], Counter()
    for pkg in PACKAGES:
        for iid in sorted(pk_items[pkg]):
            cands = rows_by_key.get((pkg, iid), [])
            humans = [c for c in cands if is_human(c)]
            labeled = [c for c in humans if c["label"]]
            if len(labeled) >= 2 and len({c["label"] for c in labeled}) > 1:
                conflicts.append(labeled)
            pick = (labeled or humans or cands or [None])[-1]
            if pick is None:
                merged.append({"package": pkg, "id": iid, "file": pk_items[pkg][iid], "label": "", "label2": "", "memo": "",
                               "boxes": "[]", "crop": "", "labeler": "", "source": "무라벨(CSV 에 없음)"})
                continue
            r = dict(pick)
            if r["label2"] and r["label"] == r["label2"]:
                r["label2"] = ""; rule_log["규칙1 중복 보조 제거"] += 1
            if r["label"] == "정상" and r["label2"] in DEFECTS:
                r["label"], r["label2"] = r["label2"], ""; rule_log["규칙2 보조→메인 승격"] += 1
                r["memo"] = (r["memo"] + " · " if r["memo"] else "") + "보조라벨 승격(10-30 규칙)"
            try:
                boxes = json.loads(r["boxes"] or "[]")
                good = [b for b in boxes if len(b) == 4 and b[2] > 0 and b[3] > 0]
                if len(good) != len(boxes):
                    rule_log["퇴화 박스 제거"] += len(boxes) - len(good)
                r["boxes"] = json.dumps(good)
            except Exception:
                rule_log["boxes 파싱 실패"] += 1
            merged.append(r)

    out = os.path.join(ROOT, "merged_labels.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(merged)

    # ---- 보고 ----
    rep = [f"# 6차 라벨 병합 보고 (2026-10-30)\n", f"입력 {len(SOURCES)}개 → `merged_labels.csv` {len(merged)}행 (패키지별 전수)\n"]
    rep.append("| 패키지 | 전체 | 사람 검수 | 라벨 있음 | 무라벨(CSV 없음) | 모델행만(미검수) |")
    rep.append("|---|---|---|---|---|---|")
    for pkg in PACKAGES:
        rs = [m for m in merged if m["package"] == pkg]
        hum = [m for m in rs if is_human(m)]
        rep.append(f"| `{pkg}` | {len(rs)} | {len(hum)} | {sum(1 for m in hum if m['label'])} | {sum(1 for m in rs if m['source'].startswith('무라벨'))} | {sum(1 for m in rs if m['labeler'].startswith('모델'))} |")
    rep.append("\n## 담당자별\n\n| 담당자 | 패키지 | 행 | 라벨 분포 |\n|---|---|---|---|")
    by = defaultdict(list)
    for m in merged:
        if is_human(m): by[(m["labeler"], m["package"])].append(m)
    for (lab, pkg), rs in sorted(by.items()):
        rep.append(f"| {lab} | `{pkg}` | {len(rs)} | {dict(Counter(m['label'] or '(빈칸)' for m in rs).most_common())} |")
    rep.append(f"\n## 자동 정리\n\n- {dict(rule_log) or '없음'}")
    rep.append("\n## 확인 필요\n")
    if unmatched:
        rep.append(f"### CSV 행이 어느 패키지와도 (id, file) 로 맞지 않음 — {len(unmatched)}건 (옛 갤럭시 zip(751장) 으로 작업했을 가능성)")
        for u in unmatched[:30]: rep.append(f"- {u[0]} #{u[1]} {u[2]}")
    if conflicts:
        rep.append(f"\n### 같은 사진에 서로 다른 사람 라벨 — {len(conflicts)}건 (나중 파일 임시 채택)")
        for c in conflicts:
            rep.append("- " + " vs ".join(f"{x['labeler']}:{x['label']}{('/'+x['label2']) if x['label2'] else ''}({x['source']})" for x in c) + f" — {c[0]['package']} #{c[0]['id']} {c[0]['file']}")
    blanks = [m for m in merged if is_human(m) and not m["label"]]
    rep.append(f"\n### 사람이 손댔는데 라벨이 빈칸 — {len(blanks)}건")
    for m in blanks: rep.append(f"- {m['package']} #{m['id']} {m['file']} ({m['labeler']}, 박스 {len(json.loads(m['boxes']))}개)")
    nolab = [m for m in merged if m["source"].startswith("무라벨")]
    rep.append(f"\n### 어느 CSV 에도 없는 사진(무라벨) — {len(nolab)}건 (프리필 무검출 등으로 내보내기에서 빠진 행)")
    for m in nolab: rep.append(f"- {m['package']} #{m['id']} {m['file']}")
    bad = [m for m in merged if m["label"] and m["label"] not in ALLOWED]
    rep.append(f"\n### 허용 목록 밖 라벨 — {len(bad)}건")
    for m in bad: rep.append(f"- {m['package']} #{m['id']} {m['label']} ({m['labeler']})")
    nobox = [m for m in merged if m["label"] in (DEFECTS | {"정상"}) and json.loads(m["boxes"]) == []]
    rep.append(f"\n### 정상·결함 라벨인데 박스가 없음 — {len(nobox)}건 (크롭 불가 → 데이터셋 제외 대상)")
    for m in nobox[:40]: rep.append(f"- {m['package']} #{m['id']} {m['file']} {m['label']} ({m['labeler']})")
    ovl = [m for m in merged if m["label"] == "오버랩" or m["label2"] == "오버랩"]
    rep.append(f"\n### 오버랩 라벨 — {len(ovl)}건 (5차는 10/30 재검토로 전부 정상·크랙으로 바꿨음 — 6차도 같은 기준인지 결정 필요)")
    for m in ovl[:40]: rep.append(f"- {m['package']} #{m['id']} {m['file']} {m['label']}{('/'+m['label2']) if m['label2'] else ''} ({m['labeler']})")
    memo = [m for m in merged if m["memo"]]
    rep.append(f"\n### 메모가 있는 행 — {len(memo)}건")
    for m in memo[:40]: rep.append(f"- {m['package']} #{m['id']} {m['label']}: {m['memo']} ({m['labeler']})")
    multi = Counter(len(json.loads(m["boxes"])) for m in merged if is_human(m))
    rep.append(f"\n### 사람 행의 박스 개수 분포: {dict(sorted(multi.items()))}")
    rep_path = os.path.join(ROOT, "merge_report_1029.md")
    open(rep_path, "w", encoding="utf-8").write("\n".join(rep) + "\n")
    print("\n".join(rep))
    print("\n산출:", out, "·", rep_path)


if __name__ == "__main__":
    main()
