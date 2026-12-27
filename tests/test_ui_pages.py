import pymupdf
import pytest
from PIL import Image

from pdfh.ui import image_page, widgets
from ui_helpers import wait_until


def done(app, messages):
    wait_until(app, lambda: messages.shown and messages.shown[-1][0] != "showwarning" and not app.jobs)


def test_menu_order(app):
    assert list(app.pages) == ["extract", "merge", "mask", "image", "compress"]
    assert app.buttons["mask"].cget("text") == "PDF 비식별화"
    assert app.buttons["merge"].cget("text") == "PDF로 변환하기"


def test_convert_page_merges_pdf_and_image(app, make_pdf, tmp_path, monkeypatch, messages):
    img = tmp_path / "사진.png"
    Image.new("RGB", (100, 200)).save(img)
    locked = make_pdf("암호.pdf", password="1")
    page = app.pages["merge"]
    page.fl.clear()
    page.fl.add_paths([str(make_pdf(pages=2)), str(locked), str(img)])
    out = tmp_path / "합친문서.pdf"
    asked = {}
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename", lambda **kw: asked.update(kw) or str(out))
    page.num_var.set(True)
    page.save()
    done(app, messages)
    kind, text = messages.shown[-1]
    assert kind == "showinfo" and "처리하지 못한 파일:\n암호.pdf" in text
    assert asked["initialfile"] == "합친문서.pdf"
    with pymupdf.open(out) as d:
        assert d.page_count == 3 and "3/3" in d[2].get_text()
    page.fl.clear()
    page.num_var.set(False)


def test_convert_page_needs_files(app, messages):
    page = app.pages["merge"]
    page.fl.clear()
    page.save()
    assert messages.shown[-1] == ("showinfo", "먼저 파일을 추가해 주세요.")


def test_compress_page_rejects_same_name_case_insensitive(app, make_pdf, monkeypatch, messages):
    src = make_pdf("원본.pdf")
    page = app.pages["compress"]
    page.load(str(src))
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename", lambda **kw: str(src).upper())
    page.run()
    assert messages.shown[-1] == ("showwarning", "원본 파일과 다른 이름으로 저장해 주세요.")


def test_compress_page_saves_and_reports(app, make_pdf, tmp_path, monkeypatch, messages):
    src = make_pdf("압축.pdf")
    page = app.pages["compress"]
    page.load(str(src))
    assert "압축.pdf  (" in page.name.cget("text")
    out = tmp_path / "압축_압축.pdf"
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename", lambda **kw: str(out))
    page.run()
    done(app, messages)
    assert messages.shown[-1][0] == "showinfo" and "→" in messages.shown[-1][1] and out.exists()


def test_image_page_exports(app, make_pdf, tmp_path, monkeypatch, messages):
    page = app.pages["image"]
    page.load(str(make_pdf("이미지.pdf", 2)))
    monkeypatch.setattr(image_page.filedialog, "askdirectory", lambda **kw: str(tmp_path))
    page.convert()
    done(app, messages)
    assert messages.shown[-1] == ("showinfo", "2장의 이미지를 저장했습니다.")
    assert (tmp_path / "이미지_002.jpg").exists()


@pytest.mark.parametrize("dpi", ["0", "-10"])
def test_image_page_rejects_dpi_below_one(app, make_pdf, tmp_path, monkeypatch, messages, dpi):
    page = app.pages["image"]
    page.load(str(make_pdf("이미지.pdf", 1)))
    monkeypatch.setattr(image_page.filedialog, "askdirectory", lambda **kw: str(tmp_path))
    page.dpi.set(dpi)
    page.convert()
    page.dpi.set("150")
    wait_until(app, lambda: not app.jobs)
    assert messages.shown == [("showwarning", "DPI는 1 이상의 숫자로 입력해 주세요.")]
    assert not list(tmp_path.glob("*.jpg"))


def test_convert_page_reports_when_nothing_converted(app, tmp_path, monkeypatch, messages):
    broken = tmp_path / "깨진.pdf"
    broken.write_bytes(b"not a pdf")
    out = tmp_path / "결과.pdf"
    app.show("merge")
    page = app.pages["merge"]
    page.fl.clear()
    page.fl.add_paths([str(broken)])
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename", lambda **kw: str(out))
    page.save()
    wait_until(app, lambda: messages.shown)
    page.fl.clear()
    kind, text = messages.shown[-1]
    assert kind == "showwarning" and "저장하지 못했습니다" in text and "깨진.pdf" in text
    assert "완료" not in text and not out.exists()
