"""화면 모양: 직각·흰 버튼, 화면 밝기 버튼, 어두운 화면, 작은 창에서 주 버튼."""
import customtkinter as ctk
import pytest

from pdfh import settings
from pdfh.ui import theme
from ui_helpers import OFFSCREEN, pump, wait_loaded

PAGES = ("extract", "merge", "mask", "image", "compress")


def widgets_in(widget):
    for child in widget.winfo_children():
        yield child
        yield from widgets_in(child)


def test_appearance_setting_survives_bad_files(tmp_path):
    path = tmp_path / "없는 폴더" / "config.json"
    assert settings.load_appearance(path) == "system"
    settings.save_appearance(path, "dark")
    assert settings.load_appearance(path) == "dark"
    for bad in ("", "[]", "{", '{"appearance": "pink"}', '"dark"', "[" * 200000):
        path.write_text(bad, encoding="utf-8")
        assert settings.load_appearance(path) == "system"


# 시험은 main을 거치지 않고 창을 만들므로, 만들기만 해도 모양값이 적용돼야 한다
@pytest.mark.parametrize("key", PAGES)
def test_square_buttons_and_one_accent_per_page(app, key):
    buttons = [w for w in widgets_in(app.pages[key]) if isinstance(w, ctk.CTkButton)]
    assert all(b.cget("corner_radius") == 0 for b in buttons)
    primary = [b for b in buttons if b.cget("fg_color") == theme.ACCENT]
    assert primary == [app.pages[key].btn_run]


def test_selected_menu_is_bold_head_color(app):
    app.show("mask")
    assert app.buttons["mask"].cget("fg_color") == theme.HEAD_BG
    assert app.buttons["mask"].cget("font").cget("weight") == "bold"
    assert app.buttons["merge"].cget("fg_color") == theme.BG
    assert app.buttons["merge"].cget("font").cget("weight") == "normal"


def test_mode_button_cycles_and_remembers(app):
    ctk.set_appearance_mode("light")
    app.btn_mode.mode = app.appearance = "system"
    try:
        seen = []
        for _ in range(3):
            app.btn_mode.invoke()
            app.update()
            seen.append((app.appearance, settings.load_appearance(settings.settings_file())))
        assert seen == [("light", "light"), ("dark", "dark"), ("system", "system")]
    finally:
        ctk.set_appearance_mode("light")
        app.update()


def test_open_window_follows_mode_switch(app, make_pdf, messages):
    """실행 중에 바꿔도 tk 위젯과 캔버스에 그린 칸까지 색이 따라와야 한다."""
    organize, mask = app.pages["extract"], app.pages["mask"]
    app.show("extract")
    organize.fl.add_paths([str(make_pdf(pages=2))])
    wait_loaded(app, organize)
    first = organize.plist.items[0]
    try:
        for mode, index in (("dark", 1), ("light", 0)):
            ctk.set_appearance_mode(mode)
            pump(app, 0.3)
            assert organize.cv.cget("bg") == theme.BG[index]
            assert organize.fl.lb.cget("bg") == theme.BG[index]
            assert organize.fl.lb.cget("fg") == theme.TEXT[index]
            assert app.pages["merge"].fl.lb.cget("bg") == theme.BG[index]
            assert organize.cv.itemcget(organize.cells[first].background, "fill") == theme.BG[index]
            assert organize.has_picture(first)
            assert mask.cv.cget("bg") == mask.CANVAS_BG[index]
    finally:
        ctk.set_appearance_mode("light")
        organize.fl.clear()
        pump(app, 0.2)


def test_checked_cell_has_accent_border(app, make_pdf, messages):
    page = app.pages["extract"]
    app.show("extract")
    page.fl.add_paths([str(make_pdf(pages=2))])
    wait_loaded(app, page)
    first, second = page.plist.items
    page.plist.items[0].checked = True
    page.relayout()
    look = lambda item: (page.cv.itemcget(page.cells[item].background, "outline"),
                         float(page.cv.itemcget(page.cells[item].background, "width")) >= 2)
    assert look(first) == (theme.ACCENT[0], True) and look(second) == (theme.LINE[0], False)
    page.fl.clear()


def inside(app, widget):
    return (widget.winfo_ismapped()
            and widget.winfo_rootx() >= app.winfo_rootx()
            and widget.winfo_rootx() + widget.winfo_width() <= app.winfo_rootx() + app.winfo_width()
            and widget.winfo_rooty() + widget.winfo_height() <= app.winfo_rooty() + app.winfo_height()
            and widget.winfo_width() >= widget.winfo_reqwidth()
            and widget.winfo_height() >= widget.winfo_reqheight())


def test_primary_and_tool_buttons_fit_smallest_window(app, make_pdf, messages):
    long = str(make_pdf("아주 긴 문서 이름 " * 9 + ".pdf"))
    try:
        app.geometry("1100x680")
        for key in PAGES:
            app.show(key)
            page = app.pages[key]
            if key in ("image", "compress", "mask"):
                page.load(long)
                assert page.name.cget("text").count("\n") <= 1
            if key == "mask":
                page.set_mode(True)
            app.status.configure(text="상태 글 " * 60)
            pump(app, 0.4)
            assert inside(app, page.btn_run), key
            buttons = [w for w in widgets_in(page) if isinstance(w, ctk.CTkButton) and w.winfo_ismapped()]
            assert not [b.cget("text") for b in buttons if not inside(app, b)], key
    finally:
        app.status.configure(text="준비됨")
        app.geometry(OFFSCREEN)
        pump(app, 0.3)
