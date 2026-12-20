"""여러 모듈이 함께 쓰는 도우미. 화면은 모릅니다."""
import hashlib
import os
import re
import sys
import unicodedata
from typing import Protocol

import pymupdf
from PIL import Image

# exe 로 묶으면 함께 넣은 파일은 sys._MEIPASS 에 풀립니다.
RESOURCE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ICON = os.path.join(RESOURCE_DIR, "pdf_helper.ico")   # 창 제목 표시줄·작업 표시줄 아이콘
FONT = "Malgun Gothic"
BG = "#EEF1F6"
# 합치기 화면에서 '어느 파일의 쪽인지' 구분하는 색깔 띠 (파일마다 하나씩 돌아가며 사용)
FILE_COLORS = ["#3B8ED0", "#2F9E7A", "#E8913A", "#9B59B6",
               "#D9534F", "#17A2B8", "#8E9A3B", "#C0558F"]


class Reporter(Protocol):
    """오래 걸리는 처리가 진행 상황을 알리는 통로. 다른 스레드에서 불립니다."""

    def step(self, done: int, total: int, text: str, unit: str = "쪽") -> None: ...

    def busy(self, text: str) -> None: ...


class NullReporter:
    def step(self, done, total, text, unit="쪽"):
        pass

    def busy(self, text):
        pass


class RecordingReporter:
    """받은 알림을 쌓아 둡니다. (시험용)"""

    def __init__(self):
        self.calls = []

    def step(self, done, total, text, unit="쪽"):
        self.calls.append(("step", done, total, text, unit))

    def busy(self, text):
        self.calls.append(("busy", text))


def fmt_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def parse_pages(text, total):
    """'1-3,5,8' -> {0,1,2,4,7} (0부터 시작하는 쪽 번호)"""
    result = set()
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            a, b = int(a), int(b)
        else:
            a = b = int(part)
        if a > b:
            a, b = b, a
        if a < 1 or b > total:
            raise ValueError(f"페이지 범위는 1~{total} 사이여야 합니다.")
        result.update(range(a - 1, b))
    return result


def natural_key(path):
    """파일 이름 정렬용 키. '2번 문서'가 '10번 문서'보다 앞에 오도록 숫자는 숫자로 비교합니다."""
    name = unicodedata.normalize("NFC", os.path.basename(path)).lower()
    parts = re.split(r"(\d+)", name)  # [글자, 숫자, 글자, 숫자, ...] 순서로 나뉨
    return [int(p) if i % 2 else p for i, p in enumerate(parts)]


def same_path(a, b):
    """두 경로가 같은 파일을 가리키는지 비교합니다 (대소문자·슬래시 차이 무시)."""
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def format_pages(numbers, limit=20):
    """1부터 센 오름차순 쪽 번호를 '2, 4-7' 처럼 묶습니다. 묶음이 limit 개를 넘으면 '외'로 줄입니다."""
    runs = []
    for n in numbers:
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    text = ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in runs[:limit])
    return text + " 외" if len(runs) > limit else text


def open_pdf(path, data=None):
    """PDF를 엽니다. data(파일 내용)를 주면 그것으로 열어 파일을 붙잡지 않습니다."""
    doc = pymupdf.open(path) if data is None else pymupdf.open(stream=data, filetype="pdf")
    if doc.needs_pass:
        doc.close()
        raise ValueError("암호가 걸린 PDF는 처리할 수 없습니다.")
    return doc


def file_digest(path):
    """파일 내용의 지문. 불러온 뒤 바뀌었는지 확인할 때 씁니다."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _to_pil(pix):
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def render_page(page, zoom):
    """쪽을 zoom 배(1.0 = 72dpi)로 그린 그림."""
    return _to_pil(page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False))


def page_to_pil(page, dpi=100):
    return _to_pil(page.get_pixmap(dpi=dpi, alpha=False))
