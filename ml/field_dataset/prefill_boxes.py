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
- 크롭 폭 = **박스 폭 + 편측 50px(원본 기준) 더하기** — 11/4 팀장 결정(종전 곱하기 α=1.047 폐지).
  곱하기는 긴 비드에서 여백이 비례해 커지는 문제(7차 실측 p90 편측 72px, 도구 자동제안은 229px).
  50px 근거: 현행 중앙값(48px)과 동일 수준이면서 BB 가장자리 오차 실측 p90(45px)을 덮는다.
  세로 오프셋 β는 **BETA_PHONE 고정** — 5차에서 라벨러가 자르기를 고친 927행 전원이 β를 0 근처로
  되돌렸다(전체 중앙값 -0.022, 10-28 실측).
- 예측은 패키지의 large/ 이미지(EXIF 회전이 구워진 프레임)에 돌린다 — 라벨러가 보는
  화면과 좌표계가 같아 휴대폰 회전 문제가 없다. 좌표는 0~1 비율 [x,y,w,h].
- 사람이 손대지 않은 행은 CSV 내보내기에서 labeler 가 모델 이름으로 남는다
  → 병합 후 미검수 사진을 기계적으로 골라낼 수 있다.
- cropAuto=1 을 함께 기록한다(v3.5 도구와 짝) — 프리필 자르기는 박스에서 기계 유도한 것이라
  라벨러가 프리필 박스를 수정하면 자르기가 자동으로 따라간다. 자르기를 직접 만지면 해제된다.
"""
from __future__ import annotations
import argparse
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# 프리필 모델 = BB v9(2~9차 재학습 · yolo11n · 480) — 팀장 결정 11/11. 10차 패키지까지는 v4 로 만들었다.
DEFAULT_WEIGHTS = os.path.join(HERE, "..", "field_bbox", "weights", "v9_11n_s480_e30_seed2026_last.pt")
# 자르기 세로 오프셋(박스 높이 배수). 측정 근거는 모듈 docstring — 바꾸려면 같은 방식으로
# (사람이 프리필과 다르게 고친 자르기만, 수용행 제외) 다시 재서 갱신한다.
BETA_PHONE = -0.02
MARGIN_PX = 50   # 자르기 편측 여백(회전 반영 원본 px) — 11/4 팀장 결정, 근거는 docstring


def derive_crop_n(box_xyxyn, W, H, beta=BETA_PHONE):
    """예측 박스(정규화 xyxy) → 라벨러식 4:3 크롭, 도구 형식 [x,y,w,h] 0~1."""
    bx, by = box_xyxyn[0], box_xyxyn[1]
    bw, bh = box_xyxyn[2] - box_xyxyn[0], box_xyxyn[3] - box_xyxyn[1]
    cw = min(bw + 2 * MARGIN_PX / W, 1.0)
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

    print("크롭 파생 규칙: 폭 = 박스 폭 + 편측 %dpx(원본 기준, 더하기 — 11/4 결정) · "
          "세로 오프셋 %+.3fbh(BETA_PHONE 고정)" % (MARGIN_PX, BETA_PHONE))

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
        crop = derive_crop_n(pool[k][0], it["w"], it["h"])
        dist[len(boxes)] = dist.get(len(boxes), 0) + 1
        n_box += len(boxes)
        rows.append([it["id"], it["file"], "", "", "", json.dumps(boxes), json.dumps(crop), labeler, 1])

    out = os.path.join(pkg, "labels_model_%s.csv" % tag)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(["id", "file", "label", "label2", "memo", "boxes", "crop", "labeler", "cropAuto"])
        w.writerows(rows)
    print("%d장 중 %d장에 박스 %d개 (이미지당 분포 %s)" % (
        len(items), len(rows), n_box, dict(sorted(dist.items()))))
    print("산출:", out)
    print("※ 패키지를 zip 으로 다시 묶어 공유할 것 — 라벨러는 label.html 에서")
    print("  「CSV 불러오기」로 이 파일을 적용한 뒤 작업을 시작한다.")


if __name__ == "__main__":
    main()
