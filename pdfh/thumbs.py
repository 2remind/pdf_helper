"""미리보기 그림을 뒤에서 만드는 일꾼. 화면은 모릅니다.

스레드 하나가 우선순위 대기열을 처리합니다. PyMuPDF 문서는 이 스레드 안에서만 열고 닫습니다.
화면은 poll() 로 결과를 가져갑니다."""
import itertools
import queue
import threading
from contextlib import contextmanager
from dataclasses import dataclass

import pymupdf
from PIL import Image

from pdfh.common import open_pdf, render_page

THUMB_BOX = (180, 252)   # 작은 그림이 들어가는 상자
IDLE_CLOSE_SEC = 0.5     # 일이 없으면 이만큼 뒤에 문서를 닫아 원본 파일을 놓아줍니다.
MAX_HOLD_SEC = 1.0       # 화면이 쉬어 달라고 해도 이보다 오래 기다리지는 않습니다.

# 우선순위 (작을수록 먼저)
_STOP, _CONTROL, _SOON, _LATER = -1, 0, 1, 2

# 그림을 '시계 방향으로 90/180/270도' 돌리는 방법
_ROTATE_OPS = {90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_90}


@dataclass
class FileInfo:
    path: str
    count: int
    dims: list[tuple[int, int]]   # 쪽마다 작은 그림 크기


@dataclass
class FileError:
    path: str
    message: str


@dataclass
class Thumb:
    path: str
    no: int
    image: Image.Image
    sharp: bool                          # True 면 size 크기로 원본에서 새로 만든 그림
    size: tuple[int, int] | None = None
    rot: int = 0


def rotate_image(img, rot):
    """시계 방향으로 rot도 돌린 그림. (rot: 0/90/180/270)"""
    return img.transpose(_ROTATE_OPS[rot]) if rot else img


def fit_size(width, height, rot):
    """작은 그림 크기가 (width, height) 인 쪽을 rot도 돌려 상자에 맞춘 크기."""
    if rot in (90, 270):
        width, height = height, width
    s = min(THUMB_BOX[0] / width, THUMB_BOX[1] / height, 1.0)
    if rot and s < 1.0:
        return max(1, round(width * s)), max(1, round(height * s))
    return width, height


def _thumb_zoom(page):
    return min(THUMB_BOX[0] / page.rect.width, THUMB_BOX[1] / page.rect.height)


class ThumbWorker:
    def __init__(self):
        self._jobs = queue.PriorityQueue()
        self._results = queue.SimpleQueue()
        self._seq = itertools.count()
        self._lock = threading.Lock()
        self._generation = {}     # 파일 -> 지금 유효한 번호. 빼면 지워집니다.
        self._sharp_token = {}    # (파일, 쪽) -> 가장 최근 선명한 그림 요청
        self._unfinished = 0      # 아직 처리하지 않은 작업 수
        self._docs = {}           # 파일 -> 열어 둔 문서 (일꾼 스레드 전용)
        self._made = set()        # 이미 만든 작은 그림 (일꾼 스레드 전용)
        self._failed = set()      # 오류를 알린 (파일, 번호). 남은 작업은 버립니다.
        self._go = threading.Event()
        self._go.set()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    # ───────── 화면 스레드에서 부르는 것 ─────────
    def add_file(self, path):
        with self._lock:
            generation = self._generation[path] = next(self._seq)
        self._put(_SOON, "open", path, generation)

    def cancel_file(self, path):
        with self._lock:
            if self._generation.pop(path, None) is None:
                return
        self._put(_CONTROL, "close", path, None)

    def want(self, keys):
        """이 쪽들의 작은 그림을 먼저 만듭니다."""
        for path, no in keys:
            generation = self._generation.get(path)
            if generation is not None:
                self._put(_SOON, "small", path, generation, no)

    def sharp(self, path, no, rot, size):
        """size 크기의 선명한 그림을 가장 먼저 만듭니다. 같은 쪽의 이전 요청은 대체됩니다."""
        generation = self._generation.get(path)
        if generation is None:
            return
        with self._lock:
            token = self._sharp_token[(path, no)] = next(self._seq)
        self._put(_CONTROL, "sharp", path, generation, no, rot, tuple(size), token)

    @contextmanager
    def hold(self):
        """화면이 칸을 많이 그리는 동안 일꾼을 잠깐 쉬게 합니다.
        PyMuPDF 는 그림을 만드는 동안 파이썬 잠금(GIL)을 놓지 않아, 함께 돌면 화면이 몇 배 느려집니다."""
        was_going = self._go.is_set()
        self._go.clear()
        try:
            yield
        finally:
            if was_going:
                self._go.set()

    def poll(self):
        """지금까지 나온 결과를 모두 가져갑니다. (기다리지 않음)"""
        results = []
        while not self._results.empty():
            generation, result = self._results.get()
            if self._generation.get(result.path) == generation:
                results.append(result)
        return results

    def pending(self):
        """남은 작업과 아직 가져가지 않은 결과의 수."""
        return self._unfinished + self._results.qsize()

    def close(self):
        with self._lock:
            self._generation.clear()
        self._go.set()
        self._put(_STOP, "stop", None, None)
        self._thread.join(5)

    # ───────── 일꾼 스레드 ─────────
    def _put(self, priority, kind, path, generation, *args):
        with self._lock:
            self._unfinished += 1
        self._jobs.put((priority, next(self._seq), kind, path, generation, args))

    def _run(self):
        while True:
            try:
                job = self._jobs.get(timeout=IDLE_CLOSE_SEC if self._docs else None)
            except queue.Empty:
                self._close_all()
                continue
            self._go.wait(MAX_HOLD_SEC)
            _, _, kind, path, generation, args = job
            try:
                if kind == "stop":
                    self._close_all()
                    return
                if kind == "close":
                    self._close(path)
                    self._made = {key for key in self._made if key[0] != path}
                elif self._generation.get(path) == generation and (path, generation) not in self._failed:
                    getattr(self, "_do_" + kind)(path, generation, *args)
            finally:
                with self._lock:
                    self._unfinished -= 1

    def _doc(self, path):
        if path not in self._docs:
            self._docs[path] = open_pdf(path)
        return self._docs[path]

    def _close(self, path):
        doc = self._docs.pop(path, None)
        if doc is not None:
            doc.close()

    def _close_all(self):
        for path in list(self._docs):
            self._close(path)

    def _fail(self, path, generation, error):
        self._close(path)
        self._failed.add((path, generation))
        self._results.put((generation, FileError(path, str(error))))

    def _do_open(self, path, generation):
        try:
            self._close(path)
            doc = self._doc(path)
            if doc.page_count == 0:
                raise ValueError("페이지가 없는 PDF입니다.")
            dims = []
            for page in doc:
                s = _thumb_zoom(page)
                box = (page.rect * pymupdf.Matrix(s, s)).irect
                dims.append((box.width, box.height))
        except Exception as e:
            return self._fail(path, generation, e)
        self._results.put((generation, FileInfo(path, len(dims), dims)))
        for no in range(len(dims)):
            self._put(_LATER, "small", path, generation, no)

    def _do_small(self, path, generation, no):
        if (path, generation, no) in self._made:
            return
        try:
            page = self._doc(path)[no]
            image = render_page(page, _thumb_zoom(page))
        except Exception as e:
            return self._fail(path, generation, e)
        self._made.add((path, generation, no))
        self._results.put((generation, Thumb(path, no, image, False)))

    def _do_sharp(self, path, generation, no, rot, size, token):
        if self._sharp_token.get((path, no)) != token:
            return
        try:
            page = self._doc(path)[no]
            w, h = size if rot in (0, 180) else (size[1], size[0])      # 돌리기 전 기준 크기
            image = render_page(page, max(w / page.rect.width, h / page.rect.height))
            image = rotate_image(image, rot).resize(size, Image.LANCZOS)
        except Exception:
            return    # 원본을 옮기거나 지운 경우 등: 화면은 작은 그림을 늘려서 계속 보여줍니다.
        self._results.put((generation, Thumb(path, no, image, True, size, rot)))
