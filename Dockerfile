FROM python:3.14-slim

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir uv==0.10.9

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

# 학생 인증(BE-12) 모델은 이미지에 미리 받아 둔다 — 코드(/app)는 바인드 마운트라 그 밖(/opt/models · /opt/venv)에.
# 얼굴: YuNet(opencv_zoo, MIT). 커밋 고정 주소 + sha256이 다르면 빌드 실패
ENV YUNET_MODEL=/opt/models/face_detection_yunet_2026may.onnx
RUN mkdir -p /opt/models && python -c "import hashlib, os, urllib.request; \
p = os.environ['YUNET_MODEL']; \
urllib.request.urlretrieve('https://media.githubusercontent.com/media/opencv/opencv_zoo/eb9f4f2d4b79b58e5513b5d25d5f0243a8357bf4/models/face_detection_yunet/face_detection_yunet_2026may.onnx', p); \
h = hashlib.sha256(open(p, 'rb').read()).hexdigest(); \
assert h == 'ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0', h"
# 글자: RapidOCR(PP-OCRv5 한국어). 모델은 처음 글자를 읽을 때 받으므로 글자를 그린 그림으로 한 번 돌린다
# (빈 그림은 인식기를 안 불러 모델을 안 받는다). 설정은 server/services/doc_ocr.py와 같게
RUN python -c "import cv2, numpy as np; \
from rapidocr import RapidOCR, LangRec, OCRVersion, ModelType; \
img = np.full((80, 400, 3), 255, np.uint8); \
cv2.putText(img, 'FDE 2026', (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 3); \
r = RapidOCR(params={'Rec.lang_type': LangRec.KOREAN, 'Rec.ocr_version': OCRVersion.PPOCRV5, \
'Rec.model_type': ModelType.MOBILE, 'Global.log_level': 'warning'})(img); \
assert r.txts, 'OCR warmup read nothing'"

# 포트폴리오 PDF(BE-10, C9): Debian 패키지 Chromium(화면 없는 판)으로 HTML → PDF, 한글은 Noto Sans CJK.
# Playwright가 브라우저를 받는 대신 배포판 패키지 — 이미지 · Pi가 모두 Debian 13(trixie) arm64라 지원 목록에 묶이지 않는다(R8).
# 맨 뒤 단계 — 이미 빌드한 Pi · 로컬은 앞 단계(의존성 · OCR 모델)를 재사용하고 이것만 새로 설치한다.
# chromium-headless-shell은 전체 chromium과 같은 PDF를 만들고 디스크는 약 +610MB(전체판 +780MB), 11-03 비교
RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium-headless-shell fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*
ENV CHROMIUM_BIN=/usr/bin/chromium-headless-shell

CMD ["bash"]
