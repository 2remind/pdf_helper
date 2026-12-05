import os
import subprocess
import time
import winreg
from types import SimpleNamespace

import pymupdf
import pytest
from PIL import Image

from pdfh import convert
from pdfh.common import NullReporter, RecordingReporter
from pdfh.convert import ALL_EXT, AppPool, convert_all, image_to_pdf


def touch(folder, name):
    path = folder / name
    path.write_bytes(b"x")
    return str(path)


def write_pdf(path):
    with pymupdf.open() as doc:
        doc.new_page()
        doc.save(path)


class FakeDoc:
    def __init__(self, app, src):
        self.app, self.src = app, src

    def ExportAsFixedFormat(self, a, b):
        write_pdf(a if isinstance(a, str) else b)

    def SaveAs(self, dst, fmt):
        if os.path.basename(self.src) in self.app.office.fail_save:
            raise RuntimeError("저장할 수 없음")
        write_pdf(dst)

    def Close(self, *args):
        self.app.opened -= 1


class FakeDocs:
    def __init__(self, app):
        self.app = app

    @property
    def Count(self):
        return self.app.opened

    def Open(self, src, *args, **kwargs):
        if os.path.basename(src) in self.app.office.fail_on:
            raise RuntimeError("열 수 없음")
        self.app.opened += 1
        return FakeDoc(self.app, src)


class FakeApp:
    def __init__(self, office, progid):
        self.office, self.progid = office, progid
        self.Workbooks = self.Documents = self.Presentations = FakeDocs(self)
        # 파워포인트는 하나만 실행되므로, 사용자가 열어 둔 발표 자료가 함께 보입니다.
        self.opened = office.user_slides if progid.startswith("PowerPoint") else 0

    # 한글
    def RegisterModule(self, *args):
        pass

    def Open(self, src, fmt, option):
        if os.path.basename(src) in self.office.fail_on:
            return False
        return True

    def SaveAs(self, dst, fmt, option):
        write_pdf(dst)
        return True

    def Clear(self, option):
        self.office.cleared += 1

    def Quit(self):
        self.office.quit_count += 1
        self.office.alive -= 1


class FakeOffice:
    def __init__(self, fail_on=(), fail_save=(), user_slides=0):
        self.fail_on, self.fail_save = set(fail_on), set(fail_save)
        self.user_slides = user_slides
        self.launched, self.quit_count, self.alive, self.cleared = {}, 0, 0, 0

    def dispatch(self, progid):
        self.launched[progid] = self.launched.get(progid, 0) + 1
        self.alive += 1
        return FakeApp(self, progid)


def test_same_kind_launches_once(tmp_path):
    fake = FakeOffice()
    files = [touch(tmp_path, f"{i}.xlsx") for i in range(3)] + [touch(tmp_path, "a.docx")]
    pdfs, failed = convert_all(files, str(tmp_path), NullReporter(), lambda: AppPool(fake.dispatch))
    assert len(pdfs) == 4 and not failed
    assert fake.launched == {"Excel.Application": 1, "Word.Application": 1}
    assert fake.quit_count == 2


def test_failure_relaunches_and_quits_all(tmp_path):
    fake = FakeOffice(fail_on={"2.xlsx"})
    files = [touch(tmp_path, f"{i}.xlsx") for i in range(4)]
    pdfs, failed = convert_all(files, str(tmp_path), NullReporter(), lambda: AppPool(fake.dispatch))
    assert len(pdfs) == 3 and failed[0].startswith("2.xlsx")
    assert fake.launched["Excel.Application"] == 2 and fake.alive == 0


def test_hwp_kept_open_and_retried_once(tmp_path):
    fake = FakeOffice(fail_on={"b.hwp"})
    files = [touch(tmp_path, n) for n in ("a.hwp", "b.hwp", "c.hwpx", "d.hwp", "e.pptx")]
    pdfs, failed = convert_all(files, str(tmp_path), NullReporter(), lambda: AppPool(fake.dispatch))
    assert len(pdfs) == 4 and len(failed) == 1 and "한글 변환 실패" in failed[0]
    # 처음 한 번, b.hwp 의 두 번째 시도, b.hwp 뒤의 새 실행
    assert fake.launched == {"HWPFrame.HwpObject": 3, "PowerPoint.Application": 1}
    assert fake.alive == 0


def test_powerpoint_in_use_by_user_is_not_quit(tmp_path):
    fake = FakeOffice(user_slides=1)
    pdfs, failed = convert_all([touch(tmp_path, "a.pptx")], str(tmp_path), NullReporter(),
                               lambda: AppPool(fake.dispatch))
    assert len(pdfs) == 1 and not failed
    assert fake.quit_count == 0


def test_powerpoint_quits_after_failed_save(tmp_path):
    fake = FakeOffice(fail_save={"a.pptx"})
    pdfs, failed = convert_all([touch(tmp_path, "a.pptx")], str(tmp_path), NullReporter(),
                               lambda: AppPool(fake.dispatch))
    assert not pdfs and len(failed) == 1
    assert fake.alive == 0      # 열었던 자료를 닫아야 끌 수 있습니다.


def test_pdf_passes_through_and_bad_ones_are_reported(make_pdf, tmp_path):
    good, locked = str(make_pdf("좋음.pdf")), str(make_pdf("암호.pdf", password="1"))
    other = touch(tmp_path, "메모.txt")
    rep = RecordingReporter()
    fake = FakeOffice()
    pdfs, failed = convert_all([locked, good, other], str(tmp_path), rep, lambda: AppPool(fake.dispatch))
    assert pdfs == [good]
    assert failed[0].startswith("암호.pdf (암호") and "지원하지 않는 형식" in failed[1]
    assert rep.calls[0] == ("step", 0, 3, "암호.pdf 처리 중", "개")
    assert fake.launched == {}


def test_image_to_pdf_landscape(tmp_path):
    img = tmp_path / "가로.png"
    Image.new("RGB", (400, 200), "red").save(img)
    with pymupdf.open(image_to_pdf(str(img), str(tmp_path / "o.pdf"))) as d:
        assert (d[0].rect.width, d[0].rect.height) == (842, 595)
    assert ".hwpx" in ALL_EXT and ".pdf" in ALL_EXT


# ───────── 실제 프로그램 (설치된 PC에서만) ─────────
def office_installed(progid):
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid + r"\CLSID"))
        return True
    except OSError:
        return False


def running(image):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/NH", "/FO", "CSV"],
                         capture_output=True, text=True, errors="ignore").stdout
    return {line.split('","')[1] for line in out.splitlines() if line.lower().startswith(f'"{image.lower()}"')}


def assert_closed(image, before):
    end = time.time() + 20
    while running(image) - before and time.time() < end:
        time.sleep(0.5)
    assert not running(image) - before, f"{image} 가 남아 있음"


@pytest.mark.skipif(not office_installed("Excel.Application"), reason="엑셀 없음")
def test_real_excel_two_files(tmp_path):
    import pythoncom
    import win32com.client as wc
    before = running("EXCEL.EXE")
    files = []
    pythoncom.CoInitialize()
    try:
        app = wc.DispatchEx("Excel.Application")
        app.DisplayAlerts = False
        try:
            for name in ("첫 표.xlsx", "둘째 표.xlsx"):
                book = app.Workbooks.Add()
                book.Worksheets(1).Range("A1").Value = "시험"
                book.SaveAs(str(tmp_path / name), 51)
                book.Close(False)
                book = None
                files.append(str(tmp_path / name))
        finally:
            app.Quit()
            app = None
    finally:
        pythoncom.CoUninitialize()
    pdfs, failed = convert_all(files, str(tmp_path), NullReporter())
    assert not failed and len(pdfs) == 2
    for pdf in pdfs:
        with pymupdf.open(pdf) as d:
            assert "시험" in d[0].get_text()
    assert_closed("EXCEL.EXE", before)


@pytest.mark.skipif(not office_installed("HWPFrame.HwpObject"), reason="한글 없음")
def test_real_hwp(tmp_path):
    import pythoncom
    before = running("Hwp.exe")
    if before:
        pytest.skip("한글이 켜져 있어 건너뜀 (열어 둔 문서를 건드리지 않도록)")
    src = str(tmp_path / "시험 문서.hwp")
    pythoncom.CoInitialize()
    try:
        hwp = convert._dispatch("HWPFrame.HwpObject")
        try:
            try:
                hwp.RegisterModule("FilePathCheckDLL", "FilePathCheckerModule")
            except Exception:
                pass
            action = hwp.HAction
            text = hwp.HParameterSet.HInsertText
            action.GetDefault("InsertText", text.HSet)
            text.Text = "시험"
            action.Execute("InsertText", text.HSet)
            hwp.SaveAs(src, "HWP", "")
            hwp.Clear(1)
        finally:
            hwp.Quit()
            hwp = action = text = None
    finally:
        pythoncom.CoUninitialize()
    assert os.path.exists(src)
    pdfs, failed = convert_all([src], str(tmp_path), NullReporter())
    assert not failed, failed
    with pymupdf.open(pdfs[0]) as d:
        assert d.page_count == 1 and "시험" in d[0].get_text()
    assert_closed("Hwp.exe", before)


@pytest.mark.parametrize("cache_ok", [True, False])
def test_hwp_launched_once_even_with_broken_type_cache(monkeypatch, cache_ok):
    """pywin32 의 타입 정보 캐시가 깨진 PC에서도 한글을 '한 번만' 켜서 써야 합니다.
    (연결에 실패할 때마다 새로 켜면 끝난 뒤에도 한글이 남습니다.)"""
    import win32com.client as wc
    import win32com.client.dynamic

    launched = []
    late = SimpleNamespace(_oleobj_=object())

    def launch(progid):
        launched.append(progid)
        return late

    def upgrade(target):
        assert target is late._oleobj_      # 이미 켠 것에 연결해야 하며 이름으로 새로 켜면 안 됨
        if not cache_ok:
            raise AttributeError("no attribute 'CLSIDToClassMap'")
        return "early"

    monkeypatch.setattr(win32com.client.dynamic, "Dispatch", launch)
    monkeypatch.setattr(wc.gencache, "EnsureDispatch", upgrade)
    assert convert._dispatch("HWPFrame.HwpObject") == ("early" if cache_ok else late)
    assert launched == ["HWPFrame.HwpObject"]
