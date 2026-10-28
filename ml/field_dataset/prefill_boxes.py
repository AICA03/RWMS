# -*- coding: utf-8 -*-
"""라벨링 패키지에 모델 예측 박스·크롭을 미리 채운 CSV 를 만든다 (3차 수집 자동 박싱).

사용법:
    python prefill_boxes.py <라벨링_패키지_폴더> [--weights ...] [--show-conf 0.25] [--imgsz 480]

흐름 (10-19 팀장 확정):
    make_labeling_package.py 로 패키지 생성 → 이 스크립트 실행 → 패키지 안에
    labels_model_<가중치>.csv 생성 → 라벨러가 label.html 에서 「CSV 불러오기」로 적용
    → 박스·크롭이 미리 그려진 상태에서 확인·수정하며 라벨링.

규칙:
- 검출은 conf 0.01 전체 풀로 돌리고, **중앙 우선 선택(크롭의 근원)은 전체 풀에서** 한다
  — 확정 측정(10-19)이 검증한 조건과 동일. 대상 비드의 conf 가 낮은 사진이 실재해서
  (val 실측 0.025~0.239 사례 3장) 풀을 먼저 자르면 선택이 깨진다.
- 화면에 담는 박스는 show-conf 이상 + 선택된 박스(conf 무관 항상 포함). 사람이 지우는 게
  그리는 것보다 빠르고, 확인된 박스 전부가 재학습 라벨이 된다.
- 크롭 폭 α는 학습셋 실측(merged_labels + train_manifest 중앙값, 실행 시점 재측정).
  세로 오프셋 β는 **BETA_PHONE 고정** — margin_rule() 의 β는 2차 학습분(DSLR 88%)에서
  나온 -0.368 인데, 5차에서 라벨러가 자르기를 고친 927행 전원이 β를 0 근처로 되돌렸다
  (전체 중앙값 -0.022 · 아이폰 -0.014 · 갤럭시 -0.081 · 폐기장 -0.069, 10-28 실측.
  2차 순수 사람 값 아이폰 -0.083/+0.046 과도 일치). α는 아무도 안 고쳐 실측 유지.
- 예측은 패키지의 large/ 이미지(EXIF 회전이 구워진 프레임)에 돌린다 — 라벨러가 보는
  화면과 좌표계가 같아 휴대폰 회전 문제가 없다. 좌표는 0~1 비율 [x,y,w,h].
- 사람이 손대지 않은 행은 CSV 내보내기에서 labeler 가 모델 이름으로 남는다
  → 병합 후 미검수 사진을 기계적으로 골라낼 수 있다.
"""
from __future__ import annotations
import argparse
import csv
import json
import os
import re
import sys

ROOT = r"C:\data\field_20261015"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_WEIGHTS = os.path.join(ROOT, "bbox_weights", "s480_seed7_last.pt")
# 자르기 세로 오프셋(박스 높이 배수). 측정 근거는 모듈 docstring — 바꾸려면 같은 방식으로
# (사람이 프리필과 다르게 고친 자르기만, 수용행 제외) 다시 재서 갱신한다.
BETA_PHONE = -0.02


def margin_rule():
    """학습셋에서 라벨러 자르기↔비드 박스 관계의 중앙값 (stage2_consistency.py 와 동일)."""
    import numpy as np
    info = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "merged_labels.csv"), encoding="utf-8-sig")):
        if r["boxes"] and r["boxes"] != "[]" and r["crop"]:
            info[(r["package"], int(r["id"]))] = (json.loads(r["boxes"])[0], json.loads(r["crop"]))
    alphas, betas = [], []
    for r in csv.DictReader(open(os.path.join(HERE, "train_manifest.csv"), encoding="utf-8-sig")):
        k = (r["package"], int(r["id"]))
        if k not in info:
            continue
        (bx, by, bw, bh), (cx, cy, cw, ch) = info[k]
        alphas.append(cw / bw)
        betas.append(((cy + ch / 2) - (by + bh / 2)) / bh)
    return float(np.median(alphas)), float(np.median(betas))


def derive_crop_n(box_xyxyn, W, H, alpha, beta):
    """예측 박스(정규화 xyxy) → 라벨러식 4:3 크롭, 도구 형식 [x,y,w,h] 0~1."""
    bx, by = box_xyxyn[0], box_xyxyn[1]
    bw, bh = box_xyxyn[2] - box_xyxyn[0], box_xyxyn[3] - box_xyxyn[1]
    cw = min(alpha * bw, 1.0)
    ch = min((cw * W) * 3 / 4 / H, 1.0)
    ccx = bx + bw / 2
    ccy = by + bh / 2 + beta * bh
    x0 = min(max(ccx - cw / 2, 0.0), 1.0 - cw)
    y0 = min(max(ccy - ch / 2, 0.0), 1.0 - ch)
    return [round(x0, 4), round(y0, 4), round(cw, 4), round(ch, 4)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("package", help="labeling_* 패키지 폴더 (large/·items.js 포함)")
    ap.add_argument("--weights", default=DEFAULT_WEIGHTS)
    ap.add_argument("--show-conf", type=float, default=0.25,
                    help="화면에 미리 담을 박스의 최소 conf (선택 박스는 conf 무관 포함)")
    ap.add_argument("--imgsz", type=int, default=480)
    args = ap.parse_args()

    pkg = os.path.abspath(args.package)
    with open(os.path.join(pkg, "items.js"), encoding="utf-8") as f:
        items = json.loads(re.search(r"const ITEMS = (\[.*?\]);", f.read(), re.S).group(1))

    alpha, _beta_dslr = margin_rule()
    beta = BETA_PHONE
    print("크롭 파생 규칙: 폭 x%.3f(학습셋 중앙값) · 세로 오프셋 %+.3fbh(BETA_PHONE 고정, "
          "DSLR 유래 %+.3f 대체)" % (alpha, beta, _beta_dslr))

    from ultralytics import YOLO
    model = YOLO(args.weights)
    tag = os.path.splitext(os.path.basename(args.weights))[0].replace("_last", "")
    labeler = "모델(%s)" % tag

    rows, n_box, dist = [], 0, {}
    for it in items:
        large = os.path.join(pkg, "large", "%04d.jpg" % it["id"])
        r = model.predict(large, imgsz=args.imgsz, conf=0.01, verbose=False)[0]
        pool = list(zip(r.boxes.xyxyn.tolist(), r.boxes.conf.tolist()))
        if not pool:
            dist[0] = dist.get(0, 0) + 1
            continue
        k = min(range(len(pool)),
                key=lambda i: ((pool[i][0][0] + pool[i][0][2]) / 2 - 0.5) ** 2
                + ((pool[i][0][1] + pool[i][0][3]) / 2 - 0.5) ** 2)
        shown = [b for i, (b, c) in enumerate(pool) if c >= args.show_conf or i == k]
        boxes = [[round(b[0], 4), round(b[1], 4), round(b[2] - b[0], 4), round(b[3] - b[1], 4)]
                 for b in shown]
        crop = derive_crop_n(pool[k][0], it["w"], it["h"], alpha, beta)
        dist[len(boxes)] = dist.get(len(boxes), 0) + 1
        n_box += len(boxes)
        rows.append([it["id"], it["file"], "", "", "", json.dumps(boxes), json.dumps(crop), labeler])

    out = os.path.join(pkg, "labels_model_%s.csv" % tag)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(["id", "file", "label", "label2", "memo", "boxes", "crop", "labeler"])
        w.writerows(rows)
    print("%d장 중 %d장에 박스 %d개 (이미지당 분포 %s)" % (
        len(items), len(rows), n_box, dict(sorted(dist.items()))))
    print("산출:", out)
    print("※ 패키지를 zip 으로 다시 묶어 공유할 것 — 라벨러는 label.html 에서")
    print("  「CSV 불러오기」로 이 파일을 적용한 뒤 작업을 시작한다.")


if __name__ == "__main__":
    main()
