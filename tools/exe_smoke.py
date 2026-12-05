"""빌드한 exe 안에서도 모든 기능이 도는지 확인합니다.

build.bat 과 같은 옵션으로 이 파일을 콘솔 exe 로 묶어 실행합니다. (창은 화면 밖에 띄우고 화면 함수를 직접 부름)

    python tools/exe_smoke.py            소스로 실행
    (exe 로 묶는 명령은 docs/progress.md 참고)

한글·엑셀·워드가 설치된 PC에서는 실제 변환까지 확인합니다. 이 프로그램들을 모두 닫고 실행하세요.
"""
import io
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from tkinter import filedialog, messagebox

if not getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pymupdf
from PIL import Image

from pdfh import __version__, convert, updater
from pdfh.ui.app import App

LOG = []
for _name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, _name, lambda title, text, name=_name, **kw: LOG.append((name, text)))
messagebox.askyesno = messagebox.askokcancel = lambda *a, **kw: True
PROGRAMS = ("Hwp.exe", "EXCEL.EXE", "WINWORD.EXE")


def running(image):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/NH", "/FO", "CSV"],
                         capture_output=True, text=True, errors="ignore").stdout
    return {line.split('","')[1] for line in out.splitlines() if line.lower().startswith(f'"{image.lower()}"')}


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.005)


def wait(app, condition, timeout=180):
    end = time.time() + timeout
    while not condition():
        assert time.time() < end, "시간 초과"
        app.update()
        time.sleep(0.005)


def finished(app, kind="showinfo"):
    wait(app, lambda: LOG and not app.jobs)
    assert LOG[-1][0] == kind, LOG
    text = LOG[-1][1]
    LOG.clear()
    return text


def save_to(path):
    filedialog.asksaveasfilename = lambda **kw: str(path)


def text_pdf(path, pages):
    with pymupdf.open() as doc:
        for n in range(pages):
            doc.new_page().insert_text((50, 80), f"SECRET{n + 1} 시험", fontname="korea")
        doc.save(path)
    return str(path)


def office_files(folder):
    """한글 3개, 엑셀 3개, 워드 1개를 실제 프로그램으로 만듭니다."""
    import pythoncom
    import win32com.client as wc
    files = []
    pythoncom.CoInitialize()
    try:
        excel = wc.DispatchEx("Excel.Application")
        excel.DisplayAlerts = False
        for n in range(1, 4):
            book = excel.Workbooks.Add()
            book.Worksheets(1).Range("A1").Value = f"엑셀 시험 {n}"
            path = str(folder / f"표 {n}.xlsx")
            book.SaveAs(path, 51)
            book.Close(False)
            book = None
            files.append(path)
        excel.Quit()
        excel = None
        word = wc.DispatchEx("Word.Application")
        document = word.Documents.Add()
        document.Content.InsertAfter("워드 시험")
        path = str(folder / "글.docx")
        document.SaveAs2(path, 16)
        document.Close(False)
        document = None
        word.Quit()
        word = None
        files.append(path)
        hwp = convert._dispatch("HWPFrame.HwpObject")
        try:
            hwp.RegisterModule("FilePathCheckDLL", "FilePathCheckerModule")
        except Exception:
            pass
        for n in range(1, 4):
            action = hwp.HAction
            pset = hwp.HParameterSet.HInsertText
            action.GetDefault("InsertText", pset.HSet)
            pset.Text = f"한글 시험 {n}"
            action.Execute("InsertText", pset.HSet)
            path = str(folder / f"문서 {n}.hwp")
            hwp.SaveAs(path, "HWP", "")
            hwp.Clear(1)
            files.append(path)
        hwp.Quit()
        hwp = action = pset = None
    finally:
        pythoncom.CoUninitialize()
    return files


def main():
    base = Path(tempfile.mkdtemp()) / "점검 자료 (1)"
    base.mkdir()
    app = App(check_update=False)
    app.geometry("1240x760-4000+50")
    pump(app, 0.5)
    print("창과 끌어다 놓기: 정상, 버전", __version__)

    # 합치기·분리하기·회전하기
    page = app.pages["extract"]
    page.fl.add_paths([text_pdf(base / "큰 문서.pdf", 300)])
    wait(app, lambda: not page.loading())
    pump(app, 0.5)
    assert len(page.plist.items) == 300 and page.has_picture(page.plist.items[0])
    page.plist.items[0].checked = True
    page.rotate_checked(90)
    page.set_thumb_percent(200)
    wait(app, lambda: page.is_sharp(page.plist.items[0]), 20)
    save_to(base / "편집.pdf")
    page.save_pages(False)
    finished(app)
    (base / "낱장").mkdir()
    filedialog.askdirectory = lambda **kw: str(base / "낱장")
    page.num_var.set(True)
    page.split_checked()
    finished(app)
    with pymupdf.open(base / "편집.pdf") as doc:
        assert doc.page_count == 300 and doc[0].rotation == 90
    page.fl.clear()
    print("합치기·회전·낱장 분리·선명한 미리보기: 정상")

    # PDF로 변환하기
    src = base / "변환 원본"
    src.mkdir()
    picture = str(src / "그림.jpg")
    Image.new("RGB", (640, 400), (200, 60, 40)).save(picture)
    office = all(not running(p) for p in PROGRAMS)
    files = office_files(src) if office else []
    if office:
        end = time.time() + 30
        while any(running(p) for p in PROGRAMS) and time.time() < end:
            time.sleep(0.5)
    else:
        print("!! 한글·엑셀·워드가 켜져 있어 오피스 변환은 건너뜀")
    seen = {p: set() for p in PROGRAMS}
    stop = threading.Event()

    def watch():
        while not stop.is_set():
            for p in PROGRAMS:
                seen[p] |= running(p)

    page = app.pages["merge"]
    app.show("merge")
    page.fl.add_paths(files + [picture])
    save_to(base / "합친문서.pdf")
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    started = time.time()
    page.save()
    text = finished(app)
    elapsed = time.time() - started
    stop.set()
    watcher.join()
    assert "처리하지 못한" not in text, text
    with pymupdf.open(base / "합친문서.pdf") as doc:
        content = "".join(p.get_text() for p in doc)
        assert doc.page_count == len(files) + 1, doc.page_count
    if office:
        for word in ("엑셀 시험 3", "워드 시험", "한글 시험 3"):
            assert word in content, word
        end = time.time() + 30
        while any(running(p) for p in PROGRAMS) and time.time() < end:
            time.sleep(0.5)
        left = {p: running(p) for p in PROGRAMS}
        print(f"변환 {len(files) + 1}개 {elapsed:.1f}초, 켜진 횟수 "
              + ", ".join(f"{p} {len(seen[p])}" for p in PROGRAMS) + f", 남은 프로세스 {sum(map(len, left.values()))}")
        assert all(len(seen[p]) == 1 for p in PROGRAMS) and not any(left.values())
    print("PDF로 변환하기: 정상")

    # 비식별화
    app.show("mask")
    pump(app, 0.5)
    page = app.pages["mask"]
    page.load(text_pdf(base / "개인정보.pdf", 3))
    pump(app, 0.3)
    assert page.view is not None
    page.boxes.add((0.0, 0.0, 1.0, 0.2))
    save_to(base / "비식별화.pdf")
    page.run()
    finished(app)
    with pymupdf.open(base / "비식별화.pdf") as doc:
        assert not any("SECRET" in p.get_text() for p in doc)
    print("비식별화: 정상")

    # 용량 줄이기 (JPEG·JPEG2000·PNG 그림)
    noise = Image.effect_noise((600, 850), 60).resize((1800, 2550)).convert("RGB")
    with pymupdf.open() as doc:
        for kind in ("JPEG", "PNG", "JPEG2000"):
            buf = io.BytesIO()
            noise.save(buf, kind)
            doc.new_page().insert_image(pymupdf.Rect(0, 0, 595, 842), stream=buf.getvalue())
        doc.save(base / "사진.pdf", deflate=True)
    app.show("compress")
    page = app.pages["compress"]
    page.load(str(base / "사진.pdf"))
    for level in ("normal", "high", "max"):
        page.level.set(level)
        save_to(base / f"압축 {level}.pdf")
        page.run()
        text = finished(app)
        assert "감소" in text, text
        print(f"용량 줄이기 {level}: " + text.replace("\n", " "))

    # 이미지 변환
    app.show("image")
    page = app.pages["image"]
    page.load(str(base / "개인정보.pdf"))
    for fmt in ("jpg", "png", "bmp"):
        (base / fmt).mkdir()
        filedialog.askdirectory = lambda f=fmt, **kw: str(base / f)
        page.fmt.set(fmt)
        page.convert()
        finished(app)
        with Image.open(base / fmt / f"개인정보_003.{fmt}") as img:
            img.load()
    print("이미지 변환: 정상")

    info = updater.fetch_version_info()
    print("새 버전 확인 (GitHub):", "정상, 게시된 버전 " + info["version"] if info else "실패")
    assert info
    app.destroy()
    print("모두 정상")


if __name__ == "__main__":
    main()
