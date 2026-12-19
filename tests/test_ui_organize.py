import time

import customtkinter as ctk
import pymupdf
import pytest

from pdfh import thumbs
from pdfh.ui import organize as organize_module
from pdfh.ui import widgets
from ui_helpers import click, drag, max_gap, pump, wait_loaded, wait_until


@pytest.fixture
def organize(app, messages):
    app.show("extract")
    page = app.pages["extract"]

    def clear():
        page.fl.clear()
        page.num_var.set(False)
        page.set_thumb_percent(100)
        page.set_files_visible(True)
        pump(app, 0.2)

    clear()
    yield page
    clear()


def test_300_pages_never_block(app, organize, make_pdf):
    big = str(make_pdf("큰문서.pdf", pages=300))
    gap = max_gap(app, lambda: organize.fl.add_paths([big]),
                  until=lambda: not organize.loading(), timeout=60)
    print(f"가장 긴 멈춤 {gap:.3f}초")
    assert gap < 0.2 and len(organize.plist.items) == 300
    assert len(organize.cv.find_withtag("cell")) > 300


def test_only_nearby_pages_hold_pictures(app, organize, make_pdf):
    organize.fl.add_paths([str(make_pdf(pages=120))])
    wait_loaded(app, organize)
    first, last = organize.plist.items[0], organize.plist.items[-1]
    assert organize.has_picture(first) and not organize.has_picture(last)
    organize.cv.yview_moveto(1.0)
    wait_until(app, lambda: organize.has_picture(last) and not organize.has_picture(first), 10)


def test_big_view_asks_for_sharp_pictures(app, organize, make_pdf):
    organize.fl.add_paths([str(make_pdf(pages=2))])
    wait_loaded(app, organize)
    organize.set_thumb_percent(200)
    first = organize.plist.items[0]
    wait_until(app, lambda: organize.is_sharp(first), 10)
    first.checked = True
    organize.rotate_checked(90)
    wait_until(app, lambda: organize.is_sharp(first), 10)
    width, height = organize.picture_size(first)
    assert width > height


def test_columns_follow_size(organize, make_pdf, app):
    organize.fl.add_paths([str(make_pdf(pages=12))])
    wait_loaded(app, organize)
    c100 = organize.columns()
    organize.set_thumb_percent(50)
    pump(app, 0.3)
    assert organize.columns() > c100
    c50 = organize.columns()
    organize.set_files_visible(False)
    pump(app, 0.5)
    assert organize.columns() > c50


def test_click_checkbox_and_drag(organize, make_pdf, app):
    organize.set_thumb_percent(50)
    organize.fl.add_paths([str(make_pdf(pages=4))])
    wait_loaded(app, organize)
    first, *_, last = organize.plist.items
    click(organize.cv, *organize.checkbox_at(first))
    assert first.checked and "선택 1쪽" in organize.info.cget("text")
    click(organize.cv, *organize.checkbox_at(first))
    assert not first.checked
    click(organize.cv, *organize.center_of(first))                  # 누르기만 하면 그대로
    assert organize.plist.items[0] is first
    drag(organize.cv, organize.center_of(first), organize.center_of(last))
    assert organize.plist.items[-1] is first
    assert organize.item_at(*organize.center_of(first)) is first


def test_remove_file_while_loading(organize, make_pdf, app):
    p = str(make_pdf("빼기.pdf", pages=300))
    organize.fl.add_paths([p])
    pump(app, 0.05)
    organize.fl.clear()
    pump(app, 1.0)
    assert organize.plist.items == [] and not organize.cv.find_withtag("cell")
    assert not organize.loading() and app.status.cget("text") == "준비됨"


def test_save_while_loading_uses_all_pages(organize, make_pdf, app, monkeypatch, tmp_path, messages):
    p = str(make_pdf("저장.pdf", pages=200))
    out = tmp_path / "결과.pdf"
    asked = {}
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename", lambda **kw: asked.update(kw) or str(out))
    render = thumbs.render_page
    monkeypatch.setattr(thumbs, "render_page", lambda *a: time.sleep(0.02) or render(*a))   # 그림이 느린 문서
    organize.fl.add_paths([p])
    organize.save_pages(False)                       # 아직 쪽수를 모를 때
    assert not asked and "읽는 중" in messages.shown[-1][1]
    wait_until(app, lambda: len(organize.plist.items) == 200)
    assert organize.loading()
    organize.save_pages(False)
    wait_until(app, lambda: messages.shown[-1][0] == "showinfo" and "200쪽" in messages.shown[-1][1])
    assert asked["initialfile"] == "저장_편집.pdf"
    with pymupdf.open(out) as d:
        assert d.page_count == 200


def test_split_checked_uses_preview_numbers(organize, make_pdf, app, monkeypatch, tmp_path, messages):
    organize.fl.add_paths([str(make_pdf("분리.pdf", 3))])
    wait_loaded(app, organize)
    organize.num_var.set(True)
    organize.plist.items[2].checked = True
    monkeypatch.setattr(organize_module.filedialog, "askdirectory", lambda **kw: str(tmp_path))
    organize.split_checked()
    wait_until(app, lambda: messages.shown and "낱장" in messages.shown[-1][1])
    with pymupdf.open(tmp_path / "분리_003.pdf") as d:
        assert "3/3" in d[0].get_text()


def test_bad_file_skipped_others_loaded(organize, make_pdf, app, messages):
    good, bad = make_pdf("좋음.pdf", 2), make_pdf("암호.pdf", password="1")
    organize.fl.add_paths([str(bad), str(good)])
    wait_loaded(app, organize)
    assert organize.fl.paths == [str(good)] and len(organize.plist.items) == 2
    warnings = [t for kind, t in messages.shown if kind == "showwarning"]
    assert len(warnings) == 1 and "암호.pdf" in warnings[0] and "불러오지 못한 파일" in warnings[0]


def test_reorder_files_asks_when_edited(organize, make_pdf, app, messages):
    a, b = str(make_pdf("가.pdf", 2)), str(make_pdf("나.pdf", 2))
    organize.fl.add_paths([a, b])
    wait_loaded(app, organize)
    organize.plist.items[0].checked = True
    organize.rotate_checked(90)
    messages.answer = False                     # 취소
    organize.fl.sort_by_name(reverse=True)
    assert "초기화" in messages.asked[-1] and organize.fl.paths == [a, b]
    assert organize.plist.items[0].rot == 90
    messages.answer = True
    organize.ask_reset()
    assert all(i.rot == 0 for i in organize.plist.items)
    organize.fl.sort_by_name(reverse=True)
    assert [i.path for i in organize.plist.items] == [b, b, a, a]


def test_reorder_while_loading_keeps_list_order(organize, make_pdf, app):
    a, b = str(make_pdf("가.pdf", 2)), str(make_pdf("나.pdf", 2))
    organize.fl.add_paths([a, b])
    organize.fl.sort_by_name(reverse=True)
    wait_loaded(app, organize)
    assert [i.path for i in organize.plist.items] == [b, b, a, a]


def test_delete_and_range(organize, make_pdf, app, messages):
    organize.fl.add_paths([str(make_pdf(pages=5))])
    wait_loaded(app, organize)
    organize.entry.delete(0, "end")
    organize.entry.insert(0, "2-3")
    organize.apply_range()
    organize.delete_checked()
    assert [i.no for i in organize.plist.items] == [0, 3, 4]
    assert "전체 3쪽  ·  선택 0쪽" in organize.info.cget("text")
    organize.entry.delete(0, "end")
    organize.entry.insert(0, "가")
    organize.apply_range()
    assert "숫자와 - , 만" in messages.shown[-1][1]


def test_300_dense_pages_never_block(app, organize, tmp_path):
    """글자가 빽빽한 쪽은 그림 만들기가 오래 걸려, 일꾼이 화면 스레드와 다투기 쉽습니다."""
    path = tmp_path / "빽빽한 문서.pdf"
    with pymupdf.open() as doc:
        for n in range(300):
            page = doc.new_page(width=595, height=842)
            for line in range(50):
                page.insert_text((40, 40 + line * 15), f"{n + 1}쪽 {line}줄 가나다라마바사 아자차카타파하 " * 2,
                                 fontname="korea", fontsize=9)
        doc.save(path, deflate=True)
    gap = max_gap(app, lambda: organize.fl.add_paths([str(path)]),
                  until=lambda: not organize.loading(), timeout=60)
    print(f"가장 긴 멈춤 {gap:.3f}초")
    assert gap < 0.2 and len(organize.plist.items) == 300


def test_display_scaling_change_redraws_cells(organize, make_pdf, app):
    organize.fl.add_paths([str(make_pdf(pages=2))])
    wait_loaded(app, organize)
    first = organize.plist.items[0]
    width, height = organize.picture_size(first)
    columns = organize.columns()
    try:
        ctk.set_widget_scaling(1.05)      # 배율이 다른 모니터로 옮겼을 때와 같은 알림이 옵니다.
        pump(app, 0.5)
        assert organize.picture_size(first)[0] > width * 1.03 and organize.columns() == columns
    finally:
        ctk.set_widget_scaling(1.0)
        pump(app, 0.5)
    assert organize.picture_size(first) == (width, height)
