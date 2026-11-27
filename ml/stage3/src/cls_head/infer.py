"""YOLO 추론 배관 확인 스크립트.

실행: uv run python infer.py [이미지경로]
인자가 없으면 ultralytics 내장 샘플 이미지로 확인한다.
최초 실행 시 yolo11n.pt(약 5MB)를 내려받는다 (.pt는 git 미추적).
"""
from __future__ import annotations

import sys
from pathlib import Path

from ultralytics import YOLO
from ultralytics.utils import ASSETS

RUNS_DIR = Path(__file__).parent / "runs"


def main() -> None:
    source = sys.argv[1] if len(sys.argv) > 1 else ASSETS / "bus.jpg"
    model = YOLO("yolo11n.pt")
    results = model.predict(source, save=True, project=RUNS_DIR)
    for r in results:
        print(f"{r.path}: {len(r.boxes)}개 객체 검출, 결과 저장 위치: {r.save_dir}")


if __name__ == "__main__":
    main()
