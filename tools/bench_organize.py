"""합치기 화면에 300쪽 PDF를 넣었을 때 가장 긴 멈춤과 다 불러올 때까지의 시간을 잽니다.

    python tools/bench_organize.py            새 화면
    python tools/bench_organize.py --legacy   기존 v3.2.0 화면
"""
import os
import sys
import tempfile
import time

import pymupdf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "legacy")]

from ui_helpers import OFFSCREEN, max_gap, pump  # noqa: E402

PAGES = 300


def make_pdf(path):
    """글자가 빽빽한 A4 300쪽."""
    with pymupdf.open() as doc:
        for n in range(PAGES):
            page = doc.new_page(width=595, height=842)
            for line in range(50):
                page.insert_text((40, 40 + line * 15), f"{n + 1}쪽 {line}줄 가나다라마바사 아자차카타파하 " * 2,
                                 fontname="korea", fontsize=9)
        doc.save(path, deflate=True)


def main(legacy):
    path = os.path.join(tempfile.mkdtemp(), "큰 문서.pdf")
    make_pdf(path)
    if legacy:
        import pdf_helper_v3_2_0 as old
        old.check_for_update_async = lambda root: None
        app = old.App()
        page = app.pages["extract"]
        done = lambda: len(page.pages) == PAGES and page._img_job is None
    else:
        from pdfh.ui.app import App
        app = App(check_update=False)
        page = app.pages["extract"]
        done = lambda: len(page.plist.items) == PAGES and not page.loading()
    app.geometry(OFFSCREEN)
    pump(app, 0.5)
    started = time.perf_counter()
    gap = max_gap(app, lambda: page.fl.add_paths([path]), done, timeout=300)
    total = time.perf_counter() - started
    print(f"{'기존 v3.2.0' if legacy else '새 화면'}: {PAGES}쪽, 가장 긴 멈춤 {gap:.3f}초, 다 불러오기 {total:.2f}초")
    app.destroy()


if __name__ == "__main__":
    main("--legacy" in sys.argv[1:])
