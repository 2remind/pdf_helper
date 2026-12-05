"""같은 입력과 같은 화면 조작으로 기존 v3.2.0 과 새 코드의 결과를 비교합니다.

    python tools/compare_legacy.py

두 프로그램의 창을 화면 밖에 띄우고 화면 함수를 직접 부릅니다. (실제 마우스·키보드는 쓰지 않음)
"""
import hashlib
import io
import os
import sys
import tempfile
import time
from pathlib import Path
from tkinter import filedialog, messagebox

import pymupdf
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "legacy")]

from ui_helpers import OFFSCREEN, pump, wait_until  # noqa: E402

LOG = []
for _name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, _name, lambda title, text, name=_name, **kw: LOG.append((name, text)))
messagebox.askyesno = messagebox.askokcancel = lambda *a, **kw: True


def make_inputs(folder):
    def text_pdf(name, pages, rotation=0, size=(595, 842)):
        with pymupdf.open() as doc:
            for n in range(pages):
                page = doc.new_page(width=size[0], height=size[1])
                page.set_rotation(rotation)
                for y in (80, 400, 700):
                    point = pymupdf.Point(50, y) * page.derotation_matrix
                    page.insert_text(point, f"{name} {n + 1}쪽 {y}", fontname="korea", fontsize=14, rotate=rotation)
            path = folder / f"{name}.pdf"
            doc.save(path)
        return str(path)

    noise = Image.effect_noise((700, 1000), 60).resize((2480, 3508)).convert("RGB")
    buf = io.BytesIO()
    noise.save(buf, "JPEG", quality=95)
    with pymupdf.open() as doc:
        for n in range(2):
            page = doc.new_page(width=595, height=842)
            page.insert_image(page.rect, stream=buf.getvalue())
            page.insert_text((60, 60), f"PHOTO{n + 1}", fontsize=20)
        photo = folder / "사진 문서.pdf"
        doc.save(photo)
    picture = folder / "가로 그림.png"
    Image.new("RGB", (800, 500), (30, 90, 160)).save(picture)
    return dict(a=text_pdf("가 문서", 4), b=text_pdf("나 문서", 3, rotation=90), photo=str(photo),
                picture=str(picture))


def describe(path):
    """쪽마다 (글자, 회전, 크기, 그려 본 그림의 지문)."""
    with pymupdf.open(path) as doc:
        return [(p.get_text(), p.rotation, tuple(round(v) for v in p.rect),
                 hashlib.sha256(p.get_pixmap(dpi=60).samples).hexdigest()[:12]) for p in doc]


def folder_files(folder):
    out = {}
    for path in sorted(Path(folder).iterdir()):
        if path.suffix == ".pdf":
            out[path.name] = describe(path)
        else:
            with Image.open(path) as img:
                out[path.name] = (img.size, hashlib.sha256(img.convert("RGB").tobytes()).hexdigest()[:12])
    return out


class Run:
    """한 프로그램에서 시나리오를 차례로 실행합니다."""

    def __init__(self, legacy, inputs, out):
        self.legacy, self.inputs, self.out = legacy, inputs, out
        if legacy:
            import pdf_helper_v3_2_0 as old
            old.check_for_update_async = lambda root: None
            self.app = old.App()
        else:
            from pdfh.ui.app import App
            self.app = App(check_update=False)
        self.app.geometry(OFFSCREEN)

        def run_now(work, done, msg=""):
            try:
                result = work()
            except Exception as e:
                return done(None, e)
            done(result, None)

        self.app.run_bg = run_now
        pump(self.app, 0.5)

    def save_to(self, name):
        target = self.out / name
        filedialog.asksaveasfilename = lambda **kw: str(target)
        return target

    def folder(self, name):
        target = self.out / name
        target.mkdir()
        filedialog.askdirectory = lambda **kw: str(target)
        return target

    def finished(self):
        assert LOG and LOG[-1][0] == "showinfo", LOG[-3:]
        LOG.clear()

    # ── 합치기 · 분리하기 · 회전하기 ──
    def check(self, page, indexes):
        if self.legacy:
            for i, e in enumerate(page.pages):
                e["var"].set(i in indexes)
        else:
            for i, e in enumerate(page.plist.items):
                e.checked = i in indexes

    def organize(self):
        self.app.show("extract")
        page = self.app.pages["extract"]
        page.fl.add_paths([self.inputs["a"], self.inputs["b"]])
        if not self.legacy:
            wait_until(self.app, lambda: not page.loading())
        pump(self.app, 0.3)
        self.check(page, {1, 5})
        page.rotate_checked(90)
        self.check(page, {0, 1})
        page.move_checked(1)
        self.check(page, {3})
        page.delete_checked()
        page.num_var.set(True)
        self.save_to("합치기_전체.pdf")
        page.save_pages(False)
        self.finished()
        page.num_var.set(False)
        self.check(page, {0, 2, 4})
        self.save_to("합치기_선택.pdf")
        page.save_pages(True)
        self.finished()
        page.num_var.set(True)
        self.check(page, {1, 3, 5})
        self.folder("낱장")
        page.split_checked()
        self.finished()

    def convert(self):
        self.app.show("merge")
        page = self.app.pages["merge"]
        page.fl.add_paths([self.inputs["b"], self.inputs["picture"], self.inputs["a"]])
        page.num_var.set(True)
        self.save_to("변환.pdf")
        page.save()
        self.finished()

    def mask(self):
        self.app.show("mask")
        pump(self.app, 0.3)
        page = self.app.pages["mask"]
        page.load(self.inputs["b"])
        pump(self.app, 0.3)
        page.boxes.add((0.0, 0.0, 0.6, 0.2))
        page.boxes.add((0.0, 0.75, 0.5, 0.95))
        page.boxes.toggle(page.boxes.common[0], 1)
        page.boxes.add((0.0, 0.4, 0.5, 0.6), 2)
        self.save_to("비식별화.pdf")
        page.run()
        self.finished()

    def compress(self):
        self.app.show("compress")
        page = self.app.pages["compress"]
        page.load(self.inputs["photo"])
        for level in ("normal", "high", "max"):
            page.level.set(level)
            self.save_to(f"압축_{level}.pdf")
            page.run()
            self.finished()

    def images(self):
        self.app.show("image")
        page = self.app.pages["image"]
        page.load(self.inputs["a"])
        for fmt in ("jpg", "png", "bmp"):
            page.fmt.set(fmt)
            self.folder(f"이미지_{fmt}")
            page.convert()
            self.finished()

    def all(self):
        for step in (self.organize, self.convert, self.mask, self.compress, self.images):
            step()
        self.app.destroy()


def main():
    base = Path(tempfile.mkdtemp()) / "대조 자료 (1)"
    base.mkdir()
    inputs = make_inputs(base)
    outs = {}
    for legacy in (True, False):
        out = base / ("기존" if legacy else "새")
        out.mkdir()
        Run(legacy, inputs, out).all()
        outs[legacy] = out
        time.sleep(0.5)
    old, new = outs[True], outs[False]
    different = 0

    def report(name, same, detail=""):
        nonlocal different
        different += not same
        print(f"{'같음' if same else '다름'}  {name}  {detail}")

    for name in ("합치기_전체.pdf", "합치기_선택.pdf", "변환.pdf", "비식별화.pdf"):
        a, b = describe(old / name), describe(new / name)
        report(name, a == b, f"{len(a)}쪽/{len(b)}쪽")
    for name in ("낱장", "이미지_jpg", "이미지_png", "이미지_bmp"):
        a, b = folder_files(old / name), folder_files(new / name)
        report(name, a == b, f"{list(a)} / {list(b)}" if a.keys() != b.keys() else f"파일 {len(a)}개")
    source = os.path.getsize(inputs["photo"])
    for level in ("normal", "high", "max"):
        name = f"압축_{level}.pdf"
        sizes = os.path.getsize(old / name), os.path.getsize(new / name)
        texts = [[t for t, *_ in describe(folder / name)] for folder in (old, new)]
        report(name, abs(sizes[0] - sizes[1]) <= sizes[0] * 0.01 and texts[0] == texts[1],
               f"원본 {source:,} → 기존 {sizes[0]:,} / 새 {sizes[1]:,} 바이트")
    print(f"\n다른 항목 {different}개  (자료: {base})")
    return 1 if different else 0


if __name__ == "__main__":
    sys.exit(main())
