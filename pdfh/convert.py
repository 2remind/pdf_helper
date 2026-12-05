"""이미지·오피스·한글 파일 -> PDF. 화면은 모릅니다.

엑셀·워드·파워포인트·한글은 처음 필요할 때 한 번만 켜서 끝까지 쓰고, 모든 파일을 처리한 뒤 끕니다.
pywin32 는 프로그램을 실제로 켤 때만 불러옵니다."""
import os
import time

import pymupdf

from pdfh.common import open_pdf

OFFICE_EXT = {".doc", ".docx", ".xls", ".xlsx", ".xlsm",
              ".ppt", ".pptx", ".hwp", ".hwpx"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp"}
ALL_EXT = {".pdf"} | OFFICE_EXT | IMG_EXT
FILETYPES = [("지원 파일", "*.pdf *.hwp *.hwpx *.xls *.xlsx *.xlsm *.doc *.docx *.ppt *.pptx *.jpg *.jpeg *.png *.bmp"),
             ("모든 파일", "*.*")]

_KIND_OF = {".xls": "excel", ".xlsx": "excel", ".xlsm": "excel", ".doc": "word", ".docx": "word",
            ".ppt": "ppt", ".pptx": "ppt", ".hwp": "hwp", ".hwpx": "hwp"}
_PROGID = {"excel": "Excel.Application", "word": "Word.Application",
           "ppt": "PowerPoint.Application", "hwp": "HWPFrame.HwpObject"}


def image_to_pdf(src, dst):
    """이미지를 A4 용지에 맞춰 넣습니다. 가로 그림이면 가로 용지."""
    pix = pymupdf.Pixmap(src)
    a4 = (842, 595) if pix.width > pix.height else (595, 842)
    with pymupdf.open() as doc:
        page = doc.new_page(width=a4[0], height=a4[1])
        page.insert_image(page.rect, filename=src, keep_proportion=True)
        doc.save(dst)
    return dst


def wait_for_file(path, timeout):
    """파일이 만들어지고 크기가 더 이상 변하지 않을 때까지 기다립니다. 성공하면 True."""
    end = time.time() + timeout
    last = -1
    while time.time() < end:
        if os.path.exists(path):
            size = os.path.getsize(path)
            if size > 0 and size == last:
                return True
            last = size
        time.sleep(0.3)
    return False


def _dispatch(progid):
    import win32com.client as wc
    if progid != _PROGID["hwp"]:
        return wc.DispatchEx(progid)
    import win32com.client.dynamic
    # 한글은 먼저 한 번 켠 뒤, 그 실행에 타입 정보를 붙입니다. (타입 정보를 쓰는 방식이 더 안정적입니다.)
    # 타입 정보 캐시(임시 폴더의 gen_py)가 깨진 PC에서는 타입 정보 없이 그대로 씁니다.
    hwp = win32com.client.dynamic.Dispatch(progid)
    try:
        return wc.gencache.EnsureDispatch(hwp._oleobj_)
    except Exception:
        return hwp


def _has_open_slides(app):
    """파워포인트는 PC에서 하나만 실행됩니다. 우리가 연 자료를 닫은 뒤에도 남은 자료가 있으면 사용자의 것입니다."""
    try:
        return app.Presentations.Count > 0
    except Exception:      # 대답이 없는 프로그램은 끄기를 시도합니다.
        return False


class AppPool:
    """변환에 쓰는 프로그램을 종류마다 하나씩 들고 있습니다. with 를 벗어나면 모두 끕니다."""

    def __init__(self, dispatch=None):
        self._dispatch = dispatch or _dispatch
        self._apps = {}
        self._com = None

    def __enter__(self):
        try:
            import pythoncom
        except ImportError:      # pywin32 가 없어도 PDF·이미지는 합칠 수 있습니다.
            return self
        pythoncom.CoInitialize()
        self._com = pythoncom
        return self

    def __exit__(self, *exc):
        for kind in list(self._apps):
            self._discard(kind)
        if self._com:
            self._com.CoUninitialize()
            self._com = None
        return False

    def _get(self, kind):
        """처음 필요할 때 켭니다."""
        app = self._apps.get(kind)
        if app is None:
            app = self._apps[kind] = self._dispatch(_PROGID[kind])
            if kind in ("excel", "word"):
                app.Visible = False
            if kind == "excel":
                app.DisplayAlerts = False
            if kind == "hwp":
                try:
                    app.RegisterModule("FilePathCheckDLL", "FilePathCheckerModule")
                except Exception:
                    pass
        return app

    def _discard(self, kind):
        """프로그램을 끄고 잊습니다. 다음에 필요하면 새로 켭니다."""
        app = self._apps.pop(kind, None)
        if app is None:
            return
        if kind == "ppt" and _has_open_slides(app):
            return                # 사용자가 쓰고 있는 파워포인트는 끄지 않습니다.
        if kind == "hwp":
            try:
                app.Clear(1)      # 문서를 저장하지 않고 닫기
            except Exception:
                pass
        try:
            app.Quit()            # 여기서 오류가 나도 무시 (진짜 원인을 가리지 않도록)
        except Exception:
            pass

    def export(self, src, dst, ext):
        """오피스·한글 파일 src 를 PDF dst 로 저장합니다. 실패하면 그 프로그램은 끕니다."""
        kind = _KIND_OF[ext]
        if kind == "hwp":
            return self._export_hwp(src, dst, ext)
        try:
            app = self._get(kind)
            if kind == "excel":
                book = app.Workbooks.Open(src, ReadOnly=True)
                book.ExportAsFixedFormat(0, dst)
                book.Close(False)
            elif kind == "word":
                document = app.Documents.Open(src, ReadOnly=True)
                document.ExportAsFixedFormat(dst, 17)
                document.Close(False)
            else:
                slides = app.Presentations.Open(src, True, False, False)
                try:
                    slides.SaveAs(dst, 32)
                finally:
                    slides.Close()
            book = document = slides = None
            if not os.path.exists(dst):
                raise RuntimeError("PDF 변환 결과 파일이 만들어지지 않았습니다.")
        except Exception:
            self._discard(kind)   # 멈추거나 문서가 열린 채인 프로그램은 계속 쓰지 않습니다.
            raise

    def _export_hwp(self, src, dst, ext):
        """- 저장이 실패(False)하거나 늦어져도 확인 후 대체 방법을 시도합니다.
        - 한글이 중간에 멈춘 경우를 대비해 끄고 새로 켜서 한 번 더 시도합니다."""
        last = None
        for _ in range(2):
            try:
                hwp = self._get("hwp")
                self._save_hwp(hwp, src, dst, ext)
                hwp.Clear(1)      # 문서만 닫고 한글은 계속 씁니다.
                return
            except Exception as e:
                last = e
                hwp = None
                self._discard("hwp")
                time.sleep(1)
        raise RuntimeError(f"한글 변환 실패: {last}")

    @staticmethod
    def _save_hwp(hwp, src, dst, ext):
        last = None
        # 1) 파일 열기: 확장자에 맞는 형식 -> 안 되면 한글이 알아서 판단하도록 ""
        for fmt in ("HWPX" if ext == ".hwpx" else "HWP", ""):
            try:
                if hwp.Open(src, fmt, "forceopen:true") is not False:
                    break
            except Exception as e:
                last = e
        else:
            raise RuntimeError(f"한글에서 파일을 열지 못했습니다.{f' ({last})' if last else ''}")

        # 2) PDF로 저장 (SaveAs는 실패해도 오류를 내지 않고 False만 돌려줄 수 있음)
        if os.path.exists(dst):
            os.remove(dst)
        ok = None
        try:
            ok = hwp.SaveAs(dst, "PDF", "")
        except Exception:
            pass
        if wait_for_file(dst, 1.5 if ok is False else 20):
            return

        # 3) 대체 방법
        try:
            action = hwp.HAction
            pset = hwp.HParameterSet.HFileOpenSave
            action.GetDefault("FileSaveAs_S", pset.HSet)
            pset.filename = dst
            pset.Format = "PDF"
            pset.Attributes = 0
            action.Execute("FileSaveAs_S", pset.HSet)
        except Exception:
            pass
        if not wait_for_file(dst, 20):
            raise RuntimeError("한글이 PDF 파일을 만들지 못했습니다.")


def _convert_one(path, tmpdir, index, pool):
    """어떤 파일이든 PDF 경로로 바꿔서 돌려줍니다 (PDF는 그대로)."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return path
    out = os.path.abspath(os.path.join(tmpdir, f"{index:03d}.pdf"))
    if ext in IMG_EXT:
        return image_to_pdf(path, out)
    if ext not in _KIND_OF:
        raise ValueError("지원하지 않는 형식입니다.")
    pool.export(os.path.abspath(path), out, ext)
    return out


def convert_all(paths, tmpdir, rep, pool_factory=AppPool):
    """목록 순서대로 PDF로 바꿉니다. (성공한 PDF 경로 목록, '이름 (오류)' 실패 목록)을 돌려줍니다."""
    pdfs, failed = [], []
    with pool_factory() as pool:
        for i, path in enumerate(paths):
            name = os.path.basename(path)
            rep.step(i, len(paths), f"{name} 처리 중", "개")
            try:
                pdf = _convert_one(path, tmpdir, i, pool)
                open_pdf(pdf).close()      # 암호가 걸렸거나 깨진 PDF는 여기서 걸러냅니다.
                pdfs.append(pdf)
            except Exception as e:
                failed.append(f"{name} ({e})")
    return pdfs, failed
