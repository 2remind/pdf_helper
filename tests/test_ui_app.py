import threading

import pytest

from pdfh.ui import widgets
from pdfh.ui.app import App, show_update_popup
from pdfh.ui.widgets import BasePage, FileList, ask_save_pdf
from ui_helpers import OFFSCREEN, pump, wait_until


class Blank(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app, "제목", "설명")


def test_menu_switch():
    win = App(menu=[("a", "가", Blank), ("b", "나", Blank)], check_update=False)
    win.geometry(OFFSCREEN)
    pump(win, 0.2)
    assert win.title() == "PDF 편집 도우미" and win.pages["a"].winfo_ismapped()
    win.show("b")
    pump(win, 0.1)
    assert win.pages["b"].winfo_ismapped() and not win.pages["a"].winfo_ismapped()
    win.destroy()


def test_run_bg_reports_result_and_error(app):
    box = {}
    app.run_bg(lambda: 1 / 0, lambda r, e: box.update(e=e))
    wait_until(app, lambda: "e" in box, 5)
    assert isinstance(box["e"], ZeroDivisionError)
    assert app.status.cget("text") == "준비됨" and not app.progress.winfo_ismapped()
    app.run_bg(lambda: 7, lambda r, e: box.update(r=r, e=e))
    wait_until(app, lambda: "r" in box, 5)
    assert box == {"r": 7, "e": None}


def test_step_from_thread_updates_status(app):
    threading.Thread(target=lambda: app.step(3, 12, "저장 중")).start()
    wait_until(app, lambda: app.status.cget("text") == "저장 중  3/12쪽 (25%)", 5)
    threading.Thread(target=lambda: app.busy("PDF 저장 중...")).start()
    wait_until(app, lambda: app.status.cget("text") == "PDF 저장 중...", 5)
    app.say("준비됨")
    pump(app, 0.1)


def test_ask_save_pdf(monkeypatch, messages, tmp_path):
    src = tmp_path / "A.pdf"
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename", lambda **kw: str(tmp_path / "a.PDF"))
    assert ask_save_pdf("x.pdf", [str(src)]) is None
    assert messages.shown[-1] == ("showwarning", "원본 파일과 다른 이름으로 저장해 주세요.")
    asked = {}
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename",
                        lambda **kw: asked.update(kw) or str(tmp_path / "새.pdf"))
    assert ask_save_pdf("x.pdf", [str(src)]) == str(tmp_path / "새.pdf") and asked["initialfile"] == "x.pdf"
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename", lambda **kw: "")
    assert ask_save_pdf("x.pdf", [str(src)]) is None


def test_file_list_skips_duplicates_and_folders(app, make_pdf, tmp_path):
    fl = FileList(app, [("PDF", "*.pdf")], exts={".pdf"}, unique=True)
    p = str(make_pdf())
    assert fl.add_paths([p, p, str(tmp_path)]) == (1, 2)
    fl.destroy()


def test_file_list_reorder_can_be_refused(app, make_pdf):
    seen = []
    fl = FileList(app, [("PDF", "*.pdf")], on_change=lambda kind, old: seen.append(kind) or kind != "reorder")
    a, b = str(make_pdf("1.pdf")), str(make_pdf("2.pdf"))
    fl.add_paths([a, b])
    fl.sort_by_name(reverse=True)
    assert seen == ["add", "reorder"] and fl.paths == [a, b]
    fl.destroy()


def test_drop_loads_first_pdf(app, make_pdf, messages, tmp_path):
    page = Blank(app, app)
    loaded = []
    page.load = loaded.append
    p = str(make_pdf())
    page.handle_drop([str(tmp_path), p])
    page.handle_drop(["없음.txt"])
    assert loaded == [p] and "PDF 파일을 끌어다" in messages.shown[-1][1]
    page.destroy()


@pytest.mark.parametrize("answer", [True, False])
def test_update_popup(monkeypatch, messages, answer):
    from pdfh.ui import app as app_module
    opened = []
    monkeypatch.setattr(app_module.webbrowser, "open", opened.append)
    messages.answer = answer
    show_update_popup({"version": "9.0.0", "download_url": "u", "notes": "- 가\\n- 나"}, "3.3.0", None)
    assert "현재 버전: 3.3.0\n최신 버전: 9.0.0\n\n[변경 내용]\n- 가\n- 나" in messages.asked[-1]
    assert opened == (["u"] if answer else [])


def test_about_window_shows_license_and_source(app):
    from pdfh import __version__
    from pdfh.ui.about import show_about
    win = show_about(app)
    pump(win, 0.3)
    box = next(w for w in win.winfo_children() if w.__class__.__name__ == "CTkTextbox")
    text = box.get("1.0", "end")
    assert f"releases/tag/v{__version__}" in text and "보증" in text
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in text and "MuPDF" in text
    win.destroy()
