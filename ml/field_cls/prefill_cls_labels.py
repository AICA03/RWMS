# -*- coding: utf-8 -*-
"""라벨링 패키지의 박스 프리필 CSV 에 분류 모델(트랙 B · 멀티라벨) 라벨 제안을 얹는다 — 주 라벨 + 보조 라벨 + 메모.

11/12 팀장 지시: 11차 라벨링을 v8c B 시드 2026 모델 출력 라벨을 기반으로 작업한다(보조 라벨 포함).
박스·자르기는 기존 박스 프리필 CSV(prefill_boxes.py 산출) 값을 글자 그대로 옮기고, 자르기 영역을 분류기에 넣는다.

- 입력 체인 = 학습·평가와 같다: 원본 사진 → EXIF 회전 → RGB → 자르기(crop, 0~1 비율) → JPEG q95 → 1493×1120 → 시그모이드.
  패키지의 large/ 는 1800px 축소본이라 쓰지 않는다(해상도가 달라지면 확률이 달라진다).
- 라벨 규칙(11/14 팀장 결정 — 다음 차수부터): 예측 결함 집합 = {결함 헤드 ≥ k}. 하나도 없으면 '정상'. 집합 안에서는
  라벨링 지침대로 희귀한 것이 주 라벨(과볼록 → 용락 → 크레이터 크랙 → 기공), 나머지가 보조 1·2.
  11차까지의 규칙은 "5헤드 argmax 가 정상이면 '정상'만, 아니면 {결함 헤드 1등} ∪ {결함 헤드 ≥ k}" 였다 — 정상 점수가 1등이면
  결함 점수가 30~50% 여도 '정상'으로 채워져 숨은 결함이 됐다. 기준 모델(811 · 과볼록 ×6 · B · 시드 2026)의 2~10차 검증 1,085장:
  결함을 정상으로 채움 61 → 48장 · 정상을 결함으로 채움 8 → 16장 · 손댈 필요 없는 사진 수는 같다(시드 3 평균 952.3 → 952.7).
  (val 820 실측: 희귀 순이 모델 1순위 순보다 주+보조 완전 일치가 많다 — k 0.3 에서 711 대 704장)
- 메모 = "[모델] 기공 87% · 크레이터 크랙 34%" (10% 이상인 헤드, 높은 순). 병합 때 접두어로 걸러낼 수 있다.
- 헤드 확률은 probs CSV 로 남긴다(다시 돌릴 때 있는 행은 건너뜀 — k 만 바꿔 재생성할 때 모델을 다시 돌리지 않는다).
- 종류별 임계값(11/27 팀장 임시 결정 — 14차 프리필부터): `--k-by-class "용락=0.1,크랙=0.3,기공=0.3,과볼록=0.2"` 로
  종류마다 하한을 달리 둔다. 적지 않은 종류는 --k 를 쓴다. 규칙은 그대로(그 종류 점수 ≥ 그 종류 하한이면 집합에 든다).

  python ml/field_cls/prefill_cls_labels.py --package C:/data/field_20261111/labeling_iphone13_RH_dh_1111 \
      --orig C:/data/field_20261111/iphone13_RH_dh --weights C:/data/weights_v8cab/v8cB_s2026.pt --name v8cB_s2026 \
      --out C:/data/field_20261111/prefill_cls_v8cB_s2026/iphone13_RH_dh
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from field_labels import CLASS_TO_LABEL, GOOD, LABEL_TO_CLASS  # noqa: E402

RARE_FIRST = ["overconvex", "burnthrough", "crack", "porosity"]  # 라벨링 지침의 주 라벨 우선순위
RECT = (1493, 1120)  # 모델 입력 (W, H) — v8c 학습·평가와 동일
MEMO_MIN = 0.10
OUT_COLS = ["id", "file", "label", "label2", "label3", "memo", "boxes", "crop", "labeler", "cropAuto"]  # 도구 내보내기 순서


def parse_k_by_class(spec, k_default):
    """'용락=0.1,크랙=0.3,…' → {결함 클래스: 하한}. 이름은 한글 라벨 · '크랙' · 클래스명 모두 받고, 적지 않은 종류는 k_default."""
    ks = {c: k_default for c in RARE_FIRST}
    alias = dict(LABEL_TO_CLASS)
    alias["크랙"] = "crack"
    for item in filter(None, (s.strip() for s in spec.split(","))):
        name, _, val = item.partition("=")
        c = alias.get(name.strip(), name.strip())
        if c not in ks:
            raise SystemExit("--k-by-class: 모르는 종류 %r (가능: %s)"
                             % (name, " · ".join(CLASS_TO_LABEL[c] for c in RARE_FIRST)))
        ks[c] = float(val)
    return ks


def suggest(p, ks):
    """헤드 확률 dict → (주 라벨, 보조1, 보조2, 메모) — 한글 라벨명. ks = {결함 클래스: 하한}."""
    picked = [c for c in RARE_FIRST if p[c] >= ks[c]]  # 그 종류 하한 이상인 결함 전부 — 희귀 순. 없으면 정상
    labels = [CLASS_TO_LABEL[c] for c in picked[:3]] or [CLASS_TO_LABEL[GOOD]]
    labels += [""] * (3 - len(labels))
    memo = "[모델] " + " · ".join("%s %d%%" % (CLASS_TO_LABEL[c], round(v * 100))
                                  for c, v in sorted(p.items(), key=lambda kv: -kv[1]) if v >= MEMO_MIN)
    return labels[0], labels[1], labels[2], memo


def run_model(weights, todo, orig_dir, batch, hflip=False):
    """todo: [(id, file, crop[x,y,w,h])] → {id: {클래스: 시그모이드}}. 평가 하네스(eval_field_cls --rect --multilabel)와 같은 경로.

    weights 가 여러 개면 시드 앙상블(모델별 확률의 평균), hflip 이면 원본 · 좌우 반전 두 뷰의 종류별 최댓값을 모델마다 먼저 취한다
    (11/23 TTA · 11/24 비교표의 "앙상블 + 반전 TTA" 정의와 같다 — 12차 프리필부터).
    """
    import cv2
    import numpy as np
    import torch
    import torchvision.transforms as T
    from PIL import Image, ImageOps
    from ultralytics import YOLO

    models = [YOLO(w) for w in weights]
    nets = [m.model.eval() for m in models]
    names = [models[0].names[i] for i in range(len(models[0].names))]
    assert all([m.names[i] for i in range(len(m.names))] == names for m in models), "모델들의 클래스 이름이 다르다"
    tf = T.Compose([T.Resize((RECT[1], RECT[0])), T.ToTensor()])

    def load(file, c):
        im = ImageOps.exif_transpose(Image.open(os.path.join(orig_dir, file)))
        if im.mode != "RGB":
            im = im.convert("RGB")
        w0, h0 = im.size
        im = im.crop((round(c[0] * w0), round(c[1] * h0), round((c[0] + c[2]) * w0), round((c[1] + c[3]) * h0)))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=95)  # 추출본(make_dataset_vN)과 같은 저장 → 하네스와 같은 cv2 디코드
        bgr = cv2.imdecode(np.frombuffer(buf.getvalue(), np.uint8), cv2.IMREAD_COLOR)
        return tf(Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))

    def probs(net, x):
        raw = net(x)
        assert isinstance(raw, (list, tuple)) and len(raw) >= 2, "(probs, logits) 튜플 출력 전제"
        return torch.sigmoid(raw[1])

    with torch.no_grad():
        for i in range(0, len(todo), batch):
            chunk = todo[i:i + batch]
            x = torch.stack([load(f, c) for _, f, c in chunk])
            per_model = []
            for net in nets:
                p = probs(net, x)
                if hflip:
                    p = torch.maximum(p, probs(net, torch.flip(x, dims=[3])))  # 두 뷰의 종류별 최댓값
                per_model.append(p)
            p_all = torch.stack(per_model).mean(dim=0).tolist()  # 모델 평균(하나면 그대로)
            for (id_, _, _), p in zip(chunk, p_all):
                yield id_, {names[j]: p[j] for j in range(len(p))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", required=True, help="라벨링 패키지 폴더(items.js·박스 프리필 CSV)")
    ap.add_argument("--orig", required=True, help="원본 사진 폴더")
    ap.add_argument("--prefill", default="", help="박스 프리필 CSV 이름 (미지정 = 패키지 안의 labels_model_*.csv 하나)")
    ap.add_argument("--weights", required=True, nargs="+", help="트랙 B(--multilabel 학습) last.pt — 여러 개면 시드 앙상블(확률 평균)")
    ap.add_argument("--hflip", action="store_true", help="원본 · 좌우 반전 두 뷰의 종류별 최댓값(반전 TTA · 모델마다)")
    ap.add_argument("--name", required=True, help="분류 모델 표기 (예: v8cB_s2026) — labeler·파일명에 들어간다")
    ap.add_argument("--k", type=float, default=0.3, help="결함으로 올릴 시그모이드 하한 (주·보조 공통)")
    ap.add_argument("--k-by-class", default="",
                    help="종류별 하한 '용락=0.1,크랙=0.3,기공=0.3,과볼록=0.2' (11/27 팀장 임시 결정 · 적지 않은 종류는 --k)")
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="이번 실행에서 새로 추론할 최대 장수 (0 = 전부)")
    ap.add_argument("--out", required=True, help="산출 폴더 (probs CSV · 라벨 프리필 CSV)")
    args = ap.parse_args()
    ks = parse_k_by_class(args.k_by_class, args.k)

    cands = [args.prefill] if args.prefill else [f for f in os.listdir(args.package)
                                                 if f.startswith("labels_model_") and f.endswith(".csv")]
    assert len(cands) == 1, "박스 프리필 CSV 가 하나가 아니다: %s" % cands
    name = cands[0]
    with open(os.path.join(args.package, name), encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    box_model = rows[0]["labeler"]
    assert all(r["crop"].strip() and r["labeler"] == box_model for r in rows), "자르기 없는 행 또는 labeler 혼재"
    print("%s: %d행 (%s)" % (name, len(rows), box_model))

    os.makedirs(args.out, exist_ok=True)
    probs_path = os.path.join(args.out, "cls_probs_%s.csv" % args.name)
    probs = {}
    if os.path.isfile(probs_path):
        with open(probs_path, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                probs[r["id"]] = {c: float(v) for c, v in r.items() if c not in ("id", "file")}
    todo = [(r["id"], r["file"], json.loads(r["crop"])) for r in rows if r["id"] not in probs]
    if args.limit:
        todo = todo[:args.limit]
    if todo:
        exists = os.path.isfile(probs_path)
        with open(probs_path, "a", encoding="utf-8" if exists else "utf-8-sig", newline="") as f:
            w = None
            files = {i: fn for i, fn, _ in todo}
            for n, (id_, p) in enumerate(run_model(args.weights, todo, args.orig, args.batch, args.hflip), 1):
                if w is None:
                    w = csv.DictWriter(f, fieldnames=["id", "file"] + sorted(p))
                    if not exists:
                        w.writeheader()
                p = {c: round(v, 4) for c, v in p.items()}  # 저장값과 같은 자릿수로 판정(이어 돌려도 결과 동일)
                w.writerow({"id": id_, "file": files[id_], **{c: "%.4f" % v for c, v in p.items()}})
                probs[id_] = p
                if n % 50 == 0 or n == len(todo):
                    f.flush()
                    print("  추론 %d/%d" % (n, len(todo)), flush=True)
    left = sum(1 for r in rows if r["id"] not in probs)
    if left:
        print("남은 장수 %d — 같은 명령을 다시 실행하면 이어서 한다(프리필 CSV 는 전부 끝난 뒤 생성)" % left)
        return

    labeler = "%s+%s)" % (box_model.rstrip(")"), args.name)
    out_csv = os.path.join(args.out, "labels_model_%s.csv" % labeler[labeler.index("(") + 1:-1].replace("+", "_cls_"))
    dist = {}
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLS, quoting=csv.QUOTE_ALL, lineterminator="\n")
        w.writeheader()
        for r in rows:
            l1, l2, l3, memo = suggest(probs[r["id"]], ks)
            dist[l1] = dist.get(l1, 0) + 1
            dist["(보조 있음)"] = dist.get("(보조 있음)", 0) + bool(l2)
            w.writerow({"id": r["id"], "file": r["file"], "label": l1, "label2": l2, "label3": l3, "memo": memo,
                        "boxes": r["boxes"], "crop": r["crop"], "labeler": labeler, "cropAuto": r["cropAuto"]})
    print("라벨 프리필: %s (%d행, 하한 %s)"
          % (out_csv, len(rows), " · ".join("%s %.2f" % (CLASS_TO_LABEL[c], ks[c]) for c in RARE_FIRST)))
    print("주 라벨 분포:", json.dumps(dist, ensure_ascii=False))


if __name__ == "__main__":
    main()
