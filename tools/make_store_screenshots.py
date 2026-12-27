"""스토어용 화면 사진(images/store/)과 README 화면 사진(images/screenshot.png)을 만든다.

    python tools/make_store_screenshots.py

화면 밝기는 PC 설정과 상관없이 '밝게'로 찍는다. 설정 파일은 임시 폴더를 쓴다.
창을 화면에 잠깐 띄워 PrintWindow 로 찍으므로 마우스·키보드를 쓰지 않는다. 화면의 문서는 지어낸 것이다.
"""
import ctypes
import os
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pdfh import settings  # noqa: E402
from pdfh.ui.app import App  # noqa: E402

user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
for func, result, args in (
        (user32.GetAncestor, wintypes.HWND, (wintypes.HWND, wintypes.UINT)),
        (user32.GetWindowDC, wintypes.HDC, (wintypes.HWND,)),
        (user32.ReleaseDC, ctypes.c_int, (wintypes.HWND, wintypes.HDC)),
        (user32.PrintWindow, wintypes.BOOL, (wintypes.HWND, wintypes.HDC, wintypes.UINT)),
        (gdi32.CreateCompatibleDC, wintypes.HDC, (wintypes.HDC,)),
        (gdi32.CreateCompatibleBitmap, wintypes.HBITMAP, (wintypes.HDC, ctypes.c_int, ctypes.c_int)),
        (gdi32.SelectObject, wintypes.HGDIOBJ, (wintypes.HDC, wintypes.HGDIOBJ)),
        (gdi32.GetDIBits, ctypes.c_int, (wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                                          ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT)),
        (gdi32.DeleteObject, wintypes.BOOL, (wintypes.HGDIOBJ,)),
        (gdi32.DeleteDC, wintypes.BOOL, (wintypes.HDC,))):
    func.restype, func.argtypes = result, args


class BitmapInfo(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG),
                ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("compression", wintypes.DWORD),
                ("rest", wintypes.DWORD * 8)]


def capture(app):
    hwnd = user32.GetAncestor(app.winfo_id(), 2)      # 제목 줄까지 있는 최상위 창
    rect = wintypes.RECT()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect))
    outer = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(outer))
    w, h = outer.right - outer.left, outer.bottom - outer.top
    window_dc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(window_dc)
    bitmap = gdi32.CreateCompatibleBitmap(window_dc, w, h)
    gdi32.SelectObject(mem, bitmap)
    assert user32.PrintWindow(hwnd, mem, 2), "창을 찍지 못했습니다."
    info = BitmapInfo(size=40, width=w, height=-h, planes=1, bits=32)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bitmap, 0, h, buf, ctypes.byref(info), 0)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(hwnd, window_dc)
    image = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1).copy()
    # 창 바깥의 보이지 않는 테두리를 잘라 낸다.
    image = image.crop((rect.left - outer.left, rect.top - outer.top,
                        rect.right - outer.left, rect.bottom - outer.top))
    # 창 가장자리 1px 은 검게 찍히므로 선 색으로 칠한다.
    ImageDraw.Draw(image).rectangle((0, 0, image.width - 1, image.height - 1), outline=(180, 185, 191))
    return image


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.005)


def sample_pdf(path, title, pages):
    with pymupdf.open() as doc:
        for n in range(pages):
            page = doc.new_page()
            page.insert_text((60, 90), title, fontsize=30, fontname="korea")
            page.insert_text((60, 130), f"{n + 1}쪽 (예시 문서)", fontsize=16, fontname="korea")
            page.insert_text((60, 180), "담당자: 홍길동   연락처: 000-0000-0000", fontsize=14, fontname="korea")
            for i in range(18):
                page.insert_text((60, 230 + i * 30), "이 글은 화면 사진을 위해 지어낸 예시 문장입니다.",
                                 fontsize=14, fontname="korea")
        doc.save(path)
    return str(path)


def place(shot):
    size = (1366, 768) if shot.width <= 1366 and shot.height <= 768 else (1920, 1080)
    if shot.width > size[0] or shot.height > size[1]:
        shot.thumbnail(size, Image.LANCZOS)
    canvas = Image.new("RGB", size, (31, 42, 68))
    canvas.paste(shot, ((size[0] - shot.width) // 2, (size[1] - shot.height) // 2))
    return canvas


def main():
    out = ROOT / "images" / "store"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        files = [sample_pdf(Path(tmp) / "회의 자료.pdf", "회의 자료", 4),
                 sample_pdf(Path(tmp) / "사업 계획.pdf", "사업 계획", 3)]
        os.environ["APPDATA"] = tmp      # 사용자의 설정을 읽거나 쓰지 않는다.
        settings.save_appearance(settings.settings_file(), "light")
        app = App()
        app.geometry("1240x760+40+40")
        pump(app, 0.8)

        def save(name):
            pump(app, 1.5)
            shot = capture(app)
            if name == "1-organize":
                shot.save(ROOT / "images" / "screenshot.png")
            place(shot).save(out / f"{name}.png")
            print("wrote", out / f"{name}.png", shot.size)

        page = app.pages["extract"]
        page.fl.add_paths(files)
        while page.loading():
            pump(app, 0.1)
        save("1-organize")

        app.show("mask")
        pump(app, 0.5)
        mask = app.pages["mask"]
        mask.load(files[0])
        pump(app, 0.8)
        mask.boxes.add((0.08, 0.19, 0.80, 0.225))
        mask._draw_boxes()
        mask._update_info()
        save("2-mask")

        app.show("merge")
        app.pages["merge"].fl.add_paths(files)
        save("3-convert")
        app.destroy()


if __name__ == "__main__":
    main()
