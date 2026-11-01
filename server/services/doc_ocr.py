"""서류 사진 처리 — 읽기 · 방향 · OCR · 가리기 · 학교/이름 일치 (BE-12 · C34). DB 없음, 메모리에서만.

얼굴(여백 60%)과 학번 · 생년월일 · 주민번호를 검게 칠한 JPEG만 돌려준다. 원본 사진과 OCR 글자는 돌려주지도,
저장하지도, 로그에 남기지도 않는다. OCR은 RapidOCR(PP-OCRv5 한국어), 얼굴은 OpenCV YuNet.

Pi 4 측정(10-27, 가짜 학생증): OCR 장당 4.2초(스레드 2개) · 얼굴 68ms · 최대 메모리 315MB.
"""

import os
import re
import threading
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO

import cv2
import numpy as np
from PIL import Image

Rect = tuple[int, int, int, int]                  # (x0, y0, x1, y1)

MAX_SIDE = 1600                                   # 긴 변 — 더 크면 줄인다(Pi 속도 · 메모리)
MAX_PIXELS = 50_000_000                           # 풀기 전 거르는 화소 수(48MP 휴대폰 사진까지)
FACE_SIDE = 640                                   # YuNet은 10~300px 얼굴용 — 줄인 사본에서 찾는다
FACE_PAD = 0.6                                    # YuNet 상자는 눈썹~턱만 잡는다 — 머리 · 귀까지 덮게
TEXT_PAD = 0.15                                   # 글자 상자 높이의 15% — 획 끝이 삐져나오지 않게
JPEG_QUALITY = 85
MIN_CHARS = 4                                     # 공백 뺀 OCR 글자 합이 이보다 적으면 못 읽은 것
OCR_THREADS = 2                                   # Pi CPU 4개 중 절반은 다른 요청용
RETRY_DET_SIDES = (960,)                          # 학교 · 이름이 안 나오면 검출만 이 긴 변으로 다시 — 검출기는 크기에 따라
                                                  # 줄을 놓친다(11-01 실제 학생증: 맨 아래 학교 이름이 1600에선 없고 960에선 있음)
YUNET_MODEL = os.environ.get("YUNET_MODEL", "/opt/models/face_detection_yunet_2026may.onnx")

_JPEG, _PNG = b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"
_TYPE_MSG = "JPEG·PNG 사진으로 올려 주세요."

_RRN = re.compile(r"\d{6}-?[1-8]\d{6}")
_DATES = (re.compile(r"(19|20)\d{2}[.\-/년]\d{1,2}[.\-/월]\d{1,2}"), re.compile(r"(?<!\d)\d{6}(?!\d)"))
_LONG = re.compile(r"\d{7,}")
_LABELS = ("학번", "생년월일", "주민등록번호", "주민번호", "생일")


class DocError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(code)
        self.code, self.message = code, message


@dataclass
class TextBox:
    points: list[tuple[int, int]]
    text: str

    @property
    def rect(self) -> Rect:
        xs, ys = [p[0] for p in self.points], [p[1] for p in self.points]
        return min(xs), min(ys), max(xs), max(ys)


@dataclass
class OcrResult:
    masked_jpeg: bytes
    school_match: bool
    name_match: bool


def norm(s: str) -> str:
    """NFKC(전각 → 반각) + 모든 공백 제거 — 서류의 띄어쓰기 · 입력 공백 차이를 없앤다."""
    return "".join(unicodedata.normalize("NFKC", s).split())


def pad(rect: Rect, ratio: float, w: int, h: int) -> Rect:
    x0, y0, x1, y1 = rect
    px, py = round((x1 - x0) * ratio), round((y1 - y0) * ratio)
    return max(0, x0 - px), max(0, y0 - py), min(w, x1 + px), min(h, y1 + py)


# ── 읽기 ─────────────────────────────────────────────────

def read_image(data: bytes) -> np.ndarray:
    """JPEG · PNG만(매직 바이트). EXIF 회전 적용(cv2 IMREAD_COLOR), 긴 변 1600px로 줄인다."""
    if not (data.startswith(_JPEG) or data.startswith(_PNG)):
        raise DocError("FILE_TYPE", _TYPE_MSG)
    try:
        w, h = Image.open(BytesIO(data)).size                  # 머리만 읽는다 — 풀기 전에 화소 수 확인
    except Exception:
        raise DocError("FILE_TYPE", _TYPE_MSG) from None
    if w * h > MAX_PIXELS:
        raise DocError("FILE_TYPE", "사진이 너무 커요. 휴대폰 기본 카메라로 찍은 사진으로 올려 주세요.")
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise DocError("FILE_TYPE", _TYPE_MSG)
    h, w = img.shape[:2]
    if max(h, w) > MAX_SIDE:
        s = MAX_SIDE / max(h, w)
        img = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
    return img


# ── 모델 (프로세스당 1개, 처음 쓸 때 만든다) ────────────

_ocr_lock, _face_lock = threading.Lock(), threading.Lock()
_ocr_engine = None
_face_detector = None


def run_ocr(img: np.ndarray, det_side: int | None = None) -> list[TextBox]:
    """det_side를 주면 글자 찾기(검출)만 긴 변 det_side로 줄여서 한다. 읽기(인식)와 상자 좌표는 원래 사진 기준.
    엔진을 하나 더 만들지 않고(메모리) 잠근 채 검출 크기만 바꿨다가 되돌린다 — rapidocr 3.10 TextDetector는
    부를 때마다 limit_type · limit_side_len으로 전처리를 새로 만든다."""
    global _ocr_engine
    with _ocr_lock:
        if _ocr_engine is None:
            from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
            _ocr_engine = RapidOCR(params={
                "Rec.lang_type": LangRec.KOREAN, "Rec.ocr_version": OCRVersion.PPOCRV5,
                "Rec.model_type": ModelType.MOBILE, "Global.log_level": "warning",
                "EngineConfig.onnxruntime.intra_op_num_threads": OCR_THREADS,
                "EngineConfig.onnxruntime.inter_op_num_threads": OCR_THREADS})
        if det_side is None:
            r = _ocr_engine(img)
        else:
            det = _ocr_engine._load_det_model()
            saved = det.limit_type, det.limit_side_len
            det.limit_type, det.limit_side_len = "max", det_side
            try:
                r = _ocr_engine(img)
            finally:
                det.limit_type, det.limit_side_len = saved
    if r.txts is None or r.boxes is None:
        return []
    return [TextBox(points=[(int(x), int(y)) for x, y in b], text=t) for b, t in zip(r.boxes, r.txts)]


def find_faces(img: np.ndarray) -> list[Rect]:
    global _face_detector
    h, w = img.shape[:2]
    s = min(1.0, FACE_SIDE / max(h, w))
    small = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else img
    with _face_lock:
        if _face_detector is None:
            _face_detector = cv2.FaceDetectorYN.create(YUNET_MODEL, "", (320, 320), 0.6, 0.3, 5000)
        _face_detector.setInputSize((small.shape[1], small.shape[0]))
        _, found = _face_detector.detect(small)
    if found is None:
        return []
    out = []
    for row in found:
        x, y, fw, fh = (float(v) / s for v in row[:4])
        out.append((max(0, int(x)), max(0, int(y)), min(w, int(x + fw)), min(h, int(y + fh))))
    return out


def upright(img: np.ndarray, faces: Callable[[np.ndarray], list[Rect]]) -> tuple[np.ndarray, list[Rect]]:
    """얼굴로 방향을 잡는다 — EXIF 없이 옆으로 찍은 학생증 대비. 어느 방향에도 없으면 원본 그대로."""
    found = faces(img)
    if found:
        return img, found
    for turn in (cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_180, cv2.ROTATE_90_COUNTERCLOCKWISE):
        turned = cv2.rotate(img, turn)
        found = faces(turned)
        if found:
            return turned, found
    return img, []


# ── 가리기 ───────────────────────────────────────────────

def _sensitive(text: str) -> bool:
    return bool(_RRN.search(text) or any(p.search(text) for p in _DATES) or _LONG.search(text))


def _right_neighbor(label: Rect, rects: list[Rect]) -> Rect | None:
    """같은 줄(세로 겹침 ≥ 작은 쪽 높이의 50%)에서 라벨 오른쪽에 있는 가장 가까운 상자."""
    _, y0, x1, y1 = label
    best = None
    for r in rects:
        overlap = min(y1, r[3]) - max(y0, r[1])
        if r != label and r[0] >= x1 and overlap >= 0.5 * min(y1 - y0, r[3] - r[1]):
            if best is None or r[0] < best[0]:
                best = r
    return best


def sensitive_rects(boxes: list[TextBox]) -> list[Rect]:
    """학번 · 생년월일 · 주민번호 · 긴 숫자가 든 상자 + 라벨 오른쪽 값 상자. 순서 유지, 중복 없음."""
    rects = [b.rect for b in boxes]
    out: list[Rect] = []

    def add(r: Rect | None) -> None:
        if r is not None and r not in out:
            out.append(r)

    for b, r in zip(boxes, rects):
        t = norm(b.text)
        is_label = any(label in t for label in _LABELS)
        if is_label or _sensitive(t):
            add(r)
        if is_label:
            add(_right_neighbor(r, rects))
    return out


def process(data: bytes, doc_type: str, school_name: str, name: str, *,
            ocr: Callable[..., list[TextBox]] = run_ocr,
            faces: Callable[[np.ndarray], list[Rect]] = find_faces) -> OcrResult:
    img, face_rects = upright(read_image(data), faces)
    boxes = ocr(img)
    text = norm("".join(b.text for b in boxes))
    if len(text) < MIN_CHARS:
        raise DocError("DOC_UNREADABLE", "글자를 읽지 못했어요. 밝은 곳에서 서류 전체가 나오게 다시 찍어 주세요.")
    if doc_type == "student_card" and not face_rects:
        raise DocError("DOC_FACE_NOT_FOUND", "학생증 사진 속 얼굴을 찾지 못했어요. 정면에서 다시 찍어 주세요.")
    school, person = norm(school_name), norm(name)
    texts = [text]                                         # 번마다 따로 — 이어 붙이면 경계에서 없는 글자가 생긴다
    for side in RETRY_DET_SIDES:
        if any(school in t for t in texts) and any(person in t for t in texts):
            break
        more = ocr(img, det_side=side)
        boxes = boxes + more                               # 다시 찾은 학번 등도 가린다
        texts.append(norm("".join(b.text for b in more)))
    h, w = img.shape[:2]
    masked = img.copy()
    for r in [pad(f, FACE_PAD, w, h) for f in face_rects]:
        cv2.rectangle(masked, r[:2], (r[2], r[3]), (0, 0, 0), thickness=-1)
    for x0, y0, x1, y1 in sensitive_rects(boxes):
        m = round((y1 - y0) * TEXT_PAD)
        cv2.rectangle(masked, (max(0, x0 - m), max(0, y0 - m)), (min(w, x1 + m), min(h, y1 + m)), (0, 0, 0),
                      thickness=-1)
    ok, jpeg = cv2.imencode(".jpg", masked, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])   # EXIF(위치 등) 없음
    if not ok:
        raise DocError("DOC_UNREADABLE", "사진을 처리하지 못했어요. 다시 찍어 주세요.")
    return OcrResult(masked_jpeg=jpeg.tobytes(), school_match=any(school in t for t in texts),
                     name_match=any(person in t for t in texts))
