"""BE-12 서류 처리 — 읽기 · 방향 · 가리기 · 일치 확인 (C34). DB 없음.

가짜 ocr · faces를 넘겨 결정적으로 보고, 진짜 OCR · YuNet은 가짜 학생증(tests/fixtures/verification)으로 한 번씩 본다.

    docker compose run --rm app pytest -q tests/test_doc_ocr.py
"""

import io
import os
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from server.services import doc_ocr as d
from server.services.doc_ocr import DocError, TextBox

CARD = Path(__file__).parent / "fixtures/verification/fake_student_card.png"
PHOTO = (720, 150, 940, 430)                     # 가짜 학생증의 사진 자리 (x0, y0, x1, y1)


def box(x0, y0, x1, y1, text):
    return TextBox(points=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], text=text)


def png(img) -> bytes:
    return cv2.imencode(".png", img)[1].tobytes()


def white(w=400, h=200):
    return np.full((h, w, 3), 255, np.uint8)


def decode(jpeg: bytes):
    return cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)


def no_faces(img):
    return []


def code_of(excinfo) -> str:
    return excinfo.value.code


# ── 가리기 규칙 ──────────────────────────────────────────

def test_sensitive_rects_rules():
    hit = ["학번2026123456", "2007.03.01", "2007년 3월 1일", "070301", "070301-3123456", "생년월일", "주민등록번호"]
    miss = ["명지전문대학", "정보통신공학과", "2026학년도", "성명 홍길동"]
    boxes = [box(0, i * 100, 200, i * 100 + 30, t) for i, t in enumerate(hit + miss)]
    rects = d.sensitive_rects(boxes)
    assert sorted(r[1] for r in rects) == [i * 100 for i in range(len(hit))]


def test_label_masks_right_neighbor_same_line():
    boxes = [box(0, 0, 60, 30, "학번"), box(80, 0, 200, 30, "2026-12"), box(0, 100, 120, 130, "정보통신"),
             box(300, 0, 400, 30, "멀리")]
    assert d.sensitive_rects(boxes) == [(0, 0, 60, 30), (80, 0, 200, 30)]


def test_norm_removes_spaces_and_width():
    assert d.norm(" 홍 길\t동\n") == "홍길동"
    assert d.norm("ＡＢＣ１２３") == "ABC123"


def test_pad_clamps_to_image():
    assert d.pad((10, 10, 30, 50), 0.5, 100, 100) == (0, 0, 40, 70)
    assert d.pad((80, 80, 100, 100), 0.6, 100, 100) == (68, 68, 100, 100)


# ── 읽기 ─────────────────────────────────────────────────

@pytest.mark.parametrize("data", [b"GIF89a" + b"\0" * 40, b"\0\0\0\x18ftypheic" + b"\0" * 40, b"", b"%PDF-1.7"])
def test_read_image_rejects_gif_heic_pdf(data):
    with pytest.raises(DocError) as e:
        d.read_image(data)
    assert code_of(e) == "FILE_TYPE"


def test_read_image_rejects_broken_png():
    with pytest.raises(DocError) as e:
        d.read_image(b"\x89PNG\r\n\x1a\n" + b"broken" * 10)
    assert code_of(e) == "FILE_TYPE"


def test_read_image_applies_exif_rotation():
    """휴대폰 세로 사진 — 픽셀은 가로(400×200)로 저장되고 EXIF Orientation=6(시계 90°)이 붙는다."""
    buf = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new("RGB", (400, 200), "white").save(buf, "JPEG", exif=exif)
    assert d.read_image(buf.getvalue()).shape == (400, 200, 3)


def test_read_image_downscales_long_side_1600():
    img = d.read_image(png(white(4000, 3000)))
    assert max(img.shape[:2]) == 1600 and img.shape[:2] == (1200, 1600)


def test_read_image_rejects_huge_pixel_count():
    """압축이 잘 되는 거대한 PNG(10MB 안)를 풀면 Pi 메모리가 터진다 — 풀기 전에 크기로 거른다."""
    with pytest.raises(DocError) as e:
        d.read_image(png(np.zeros((8000, 8000, 3), np.uint8)))
    assert code_of(e) == "FILE_TYPE"


# ── 방향 ─────────────────────────────────────────────────

def test_upright_rotates_until_face_found():
    def only_landscape(img):
        return [(10, 10, 50, 50)] if img.shape[1] > img.shape[0] else []
    img, faces = d.upright(white(200, 400), only_landscape)
    assert img.shape[1] > img.shape[0] and faces == [(10, 10, 50, 50)]


def test_upright_keeps_original_when_no_face_anywhere():
    src = white(200, 400)
    img, faces = d.upright(src, no_faces)
    assert img is src and faces == []


# ── process ──────────────────────────────────────────────

def test_process_unreadable():
    with pytest.raises(DocError) as e:
        d.process(png(white()), "enrollment_cert", "명지전문대학", "홍길동", ocr=lambda img, det_side=None: [box(0, 0, 9, 9, "가 나")],
                  faces=no_faces)
    assert code_of(e) == "DOC_UNREADABLE"


def test_process_student_card_needs_face():
    words = lambda img, det_side=None: [box(0, 0, 100, 20, "명지전문대학 재학증명서")]
    with pytest.raises(DocError) as e:
        d.process(png(white()), "student_card", "명지전문대학", "홍길동", ocr=words, faces=no_faces)
    assert code_of(e) == "DOC_FACE_NOT_FOUND"
    assert d.process(png(white()), "enrollment_cert", "명지전문대학", "홍길동", ocr=words, faces=no_faces)


def test_process_masks_pixels_black():
    words = lambda img, det_side=None: [box(100, 100, 300, 140, "학번2026123456"), box(10, 160, 200, 190, "명지전문대학")]
    out = d.process(png(white()), "enrollment_cert", "명지전문대학", "홍길동", ocr=words, faces=no_faces)
    img = decode(out.masked_jpeg)
    assert img[100:140, 100:300].mean() < 10
    assert img[0:60, 0:60].mean() > 245 and img[165:185, 20:190].mean() > 245      # 학교 이름은 남긴다


def test_process_masks_face_with_padding():
    faces = lambda img: [(150, 50, 200, 100)]
    words = lambda img, det_side=None: [box(10, 160, 200, 190, "명지전문대학")]
    img = decode(d.process(png(white()), "student_card", "명지전문대학", "홍길동", ocr=words, faces=faces).masked_jpeg)
    assert img[25:125, 125:225].mean() < 10            # 여백 60% → 가로 · 세로 30px씩 넓게


def test_process_output_is_jpeg_without_original():
    data = png(white())
    out = d.process(data, "enrollment_cert", "명지전문대학", "홍길동",
                    ocr=lambda img, det_side=None: [box(10, 10, 200, 40, "명지전문대학")], faces=no_faces)
    assert out.masked_jpeg[:3] == b"\xff\xd8\xff" and out.masked_jpeg != data
    assert set(vars(out)) == {"masked_jpeg", "school_match", "name_match"}         # OCR 글자는 돌려주지 않는다


def test_match_ignores_spaces_and_width():
    words = lambda img, det_side=None: [box(0, 0, 100, 20, "명지 전문대학"), box(0, 40, 100, 60, "성명 홍 길 동")]
    out = d.process(png(white()), "enrollment_cert", "명지전문대학", " 홍길동 ", ocr=words, faces=no_faces)
    assert (out.school_match, out.name_match) == (True, True)
    out = d.process(png(white()), "enrollment_cert", "명지전문대학", "김철수", ocr=words, faces=no_faces)
    assert (out.school_match, out.name_match) == (True, False)


# 검출기는 크기에 따라 줄을 놓친다 — 실제 학생증에서 맨 아래 "명지전문대학 총장"이 원래 크기에선 안 잡히고 긴 변 960에선 잡혔다 (11-01)
class by_side:
    """det_side별로 다른 상자를 돌려주는 가짜 OCR. 부른 순서는 .calls에."""
    def __init__(self, **passes: list[TextBox]):
        self.passes, self.calls = passes, []

    def __call__(self, img, det_side=None):
        self.calls.append(det_side)
        return self.passes.get(f"s{det_side}", [])


def test_process_retries_smaller_detection_when_school_missing():
    ocr = by_side(sNone=[box(0, 0, 100, 20, "성명 홍길동")], s960=[box(0, 170, 200, 190, "명지전문대학 총장")])
    out = d.process(png(white()), "enrollment_cert", "명지전문대학", "홍길동", ocr=ocr, faces=no_faces)
    assert (out.school_match, out.name_match) == (True, True)
    assert ocr.calls == [None, 960]


def test_process_no_retry_when_both_match():
    ocr = by_side(sNone=[box(0, 0, 100, 20, "명지전문대학 홍길동")])
    d.process(png(white()), "enrollment_cert", "명지전문대학", "홍길동", ocr=ocr, faces=no_faces)
    assert ocr.calls == [None]


def test_process_match_does_not_join_passes():
    ocr = by_side(sNone=[box(0, 0, 100, 20, "재학증명서 명지")], s960=[box(0, 40, 100, 60, "전문대학 홍길동")])
    out = d.process(png(white()), "enrollment_cert", "명지전문대학", "홍길동", ocr=ocr, faces=no_faces)
    assert (out.school_match, out.name_match) == (False, True)       # 두 번의 결과를 이어 붙여 만든 "명지전문대학"은 아니다


def test_process_masks_sensitive_boxes_found_only_in_retry():
    ocr = by_side(sNone=[box(10, 10, 200, 40, "명지전문대학 재학증명서")], s960=[box(100, 100, 300, 140, "학번2026123456")])
    img = decode(d.process(png(white()), "enrollment_cert", "명지전문대학", "홍길동", ocr=ocr, faces=no_faces).masked_jpeg)
    assert img[100:140, 100:300].mean() < 10


# ── 진짜 모델 (가짜 학생증) ───────────────────────────────

def card():
    return cv2.imread(str(CARD))


def test_real_ocr_on_synthetic_card():
    text = d.norm("".join(b.text for b in d.run_ocr(card())))
    assert "명지전문대학" in text and "홍길동" in text and "2026123456" in text


def test_real_ocr_retry_side_reads_and_restores_detector():
    text = d.norm("".join(b.text for b in d.run_ocr(card(), det_side=960)))
    assert "명지전문대학" in text and "홍길동" in text and "2026123456" in text
    det = d._ocr_engine._load_det_model()
    assert (det.limit_type, det.limit_side_len) == ("min", 736)      # 다음 요청은 원래 크기로


yunet = pytest.mark.skipif(not os.path.exists(d.YUNET_MODEL), reason="YuNet 모델 없음 — Docker 이미지에서 돈다")


@yunet
def test_real_yunet_finds_face_and_none_without_photo():
    img = card()
    [(x0, y0, x1, y1)] = d.find_faces(img)
    assert PHOTO[0] <= x0 < x1 <= PHOTO[2] and PHOTO[1] <= y0 < y1 <= PHOTO[3]
    assert len(d.find_faces(cv2.resize(img, None, fx=2.5, fy=2.5))) == 1                 # 640px 사본에서 찾는다
    blank = img.copy()
    blank[PHOTO[1]:PHOTO[3], PHOTO[0]:PHOTO[2]] = 255
    assert d.find_faces(blank) == []


@yunet
def test_real_process_masks_face_and_numbers():
    out = d.process(CARD.read_bytes(), "student_card", "명지전문대학", "홍길동")
    assert (out.school_match, out.name_match) == (True, True)
    masked = decode(out.masked_jpeg)
    assert "2026123456" not in d.norm("".join(b.text for b in d.run_ocr(masked)))
    assert d.find_faces(masked) == []


@yunet
def test_real_process_sideways_card():
    side = cv2.rotate(card(), cv2.ROTATE_90_CLOCKWISE)
    out = d.process(png(side), "student_card", "명지전문대학", "홍길동")
    assert out.name_match and decode(out.masked_jpeg).shape[1] > decode(out.masked_jpeg).shape[0]
