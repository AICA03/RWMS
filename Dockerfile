# syntax=docker/dockerfile:1
# RWMS 서비스 이미지 — React 빌드 결과와 FastAPI(모델이 프로세스 안에서 돈다)를 한 컨테이너에 담는다.
# 저장소 루트에서 빌드한다:  docker build -t rwms-app .
# 띄우는 법은 deploy/README.md (docker compose). 데이터·비밀은 이미지에 넣지 않는다 (.dockerignore, BR-01·BR-04).

# ── 1. 프론트 빌드 ─────────────────────────────────────────────────
FROM node:22-slim AS web
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ── 2. 서버 ───────────────────────────────────────────────────────
FROM python:3.13-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/var/cache/huggingface \
    YOLO_CONFIG_DIR=/tmp/ultralytics
# ultralytics 가 불러오는 OpenCV 의 시스템 라이브러리
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && apt-get clean
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
# torch 는 CPU 휠을 먼저 깐다 — 기본 휠은 CUDA 묶음이라 수 GB 다. 서버는 CPU 추론이다 (MODEL_DEVICE=cpu)
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision \
    && pip install -r backend/requirements.txt
COPY backend/ backend/
# 깃에 있는 가중치 — 분류 3종(10-30 시연 · 11-03 직사각 1120 · 11-27 데이터셋 811 변형본 ×2 자르기 끔 멀티라벨)과 비드 박스 v9.
# 무엇을 쓸지는 .env 가 정한다(MODEL_WEIGHTS · FIELD_INPUT · FIELD_OUTPUT · DISPLAY_THRESHOLD 를 한 묶음으로).
# 깃에 없는 가중치는 /data/weights 볼륨에 두고 .env 로 가리킨다
COPY model/field_cls_demo_1030/ model/field_cls_demo_1030/
COPY model/field_cls_rectS1120_1103/ model/field_cls_rectS1120_1103/
COPY model/field_cls_v11_811_Bocaug2nocrop_1127/ model/field_cls_v11_811_Bocaug2nocrop_1127/
COPY model/field_bbox_v9_1110/ model/field_bbox_v9_1110/
COPY frontend/prototype/ frontend/prototype/
COPY --from=web /src/frontend/dist/ frontend/dist/
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
