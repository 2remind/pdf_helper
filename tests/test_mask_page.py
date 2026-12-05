"""비식별화 화면 조작. 화면을 실제로 만들어 확인합니다."""
import os
from types import SimpleNamespace

import pymupdf
import pytest

from pdfh.ui import mask_page, widgets


def make(path, pages=3):
    doc = pymupdf.open()
    for n in range(pages):
        doc.new_page(width=600, height=800).insert_text((40, 60), f"SECRET{n + 1}")
    doc.save(path)
    doc.close()
    return str(path)


@pytest.fixture
def page(app, messages, tmp_path):
    app.show("mask")
    app.update()
    mask = app.pages["mask"]
    mask.load(make(tmp_path / "a.pdf"))
    app.update()
    return mask


def at(page, point):
    """비율 좌표를 화면 좌표로."""
    ox, oy, width, height = page.view
    return SimpleNamespace(x=round(ox + point[0] * width), y=round(oy + point[1] * height))


def drag(page, a, b):
    start, end = at(page, a), at(page, b)
    page._press(start)
    page._motion(end)
    page._release(end)


def click(page, point):
    event = at(page, point)
    page._press(event)
    page._release(event)


def near(rect, expected):
    return all(abs(a - b) < 0.01 for a, b in zip(rect, expected))


def test_load_starts_in_common_mode_page_one(page):
    assert page.per_page is False and page.index == 0 and page.page_count == 3
    assert page.boxes.common == [] and page.boxes.edited_pages() == []
    assert page.target is None and page.view is not None
    assert page.mode_switch.get() == "모든 쪽 공통"
    assert page.page_entry.cget("state") == "disabled"


def test_drag_adds_common_box_and_click_toggles(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    assert len(page.boxes.common) == 1
    box = page.boxes.common[0]
    assert near(box.rect, (0.1, 0.1, 0.4, 0.3)) and page.selected is box
    click(page, (0.2, 0.2))
    assert box.on is False and page.selected is box
    click(page, (0.2, 0.2))
    assert box.on is True


def test_small_drag_ignored_and_empty_click_deselects(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    start = at(page, (0.5, 0.5))
    end = SimpleNamespace(x=start.x + 40, y=start.y + 3)      # 세로가 6px 미만
    page._press(start)
    page._release(end)
    assert len(page.boxes.common) == 1
    click(page, (0.8, 0.8))
    assert page.selected is None and page.boxes.common[0].on is True


def test_click_outside_picture_does_not_toggle_edge_box(page):
    drag(page, (0.0, 0.1), (0.3, 0.3))
    ox, oy, width, height = page.view
    margin = SimpleNamespace(x=ox - 10, y=round(oy + 0.2 * height))
    page._press(margin)
    page._release(margin)
    assert page.boxes.common[0].on is True and page.selected is None


def test_drag_starting_on_box_makes_new_box(page):
    drag(page, (0.1, 0.1), (0.5, 0.5))
    drag(page, (0.2, 0.2), (0.7, 0.7))
    assert len(page.boxes.common) == 2 and page.boxes.common[0].on is True


def test_per_page_click_and_own_box(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.set_mode(True)
    page.go(1)
    assert page.target == 1
    click(page, (0.2, 0.2))
    assert page.boxes.active_rects(1) == [] and len(page.boxes.active_rects(0)) == 1
    drag(page, (0.5, 0.5), (0.8, 0.7))
    assert len(page.boxes.own[1]) == 1 and len(page.boxes.common) == 1


def test_delete_in_per_page_mode_keeps_common(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.set_mode(True)
    click(page, (0.2, 0.2))
    page.delete_selected()
    assert len(page.boxes.common) == 1
    assert "모든 쪽 공통" in page.info.cget("text")
    drag(page, (0.5, 0.5), (0.8, 0.7))
    page.delete_selected()
    assert page.boxes.own == {} and page.selected is None


def test_delete_in_common_mode_removes_box(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.delete_selected()
    assert page.boxes.common == [] and page.selected is None


def test_mode_switch_keeps_edits_and_returns_to_page_one_view(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.set_mode(True)
    page.go(2)
    drag(page, (0.5, 0.5), (0.8, 0.7))
    page.set_mode(False)
    assert page.target is None and page.selected is None and page.page_entry.get() == "1"
    assert len(page.boxes.own[2]) == 1
    assert len(page.cv.find_withtag("box")) == 1           # 공통 상자만 보임
    page.set_mode(True)
    assert page.index == 2 and page.page_entry.get() == "3"
    assert len(page.cv.find_withtag("box")) == 2


def test_box_styles(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.set_mode(True)
    drag(page, (0.5, 0.5), (0.8, 0.7))
    click(page, (0.2, 0.2))                                 # 공통 상자를 이 쪽에서 끔
    off, own = page.cv.find_withtag("box")
    assert page.cv.itemcget(off, "outline") == "#667085" and page.cv.itemcget(off, "dash")
    assert page.cv.itemcget(off, "fill") == ""
    assert page.cv.itemcget(own, "outline") == "#175CD3"
    assert page.cv.itemcget(own, "stipple") == "gray50"
    click(page, (0.2, 0.2))
    page.solid.set(True)
    page._show_preview()
    common, own = page.cv.find_withtag("box")
    assert page.cv.itemcget(common, "outline") == "#D92D20"
    assert page.cv.itemcget(common, "fill") == "black" and page.cv.itemcget(common, "stipple") == ""
    assert float(page.cv.itemcget(common, "width")) > float(page.cv.itemcget(own, "width"))


def test_second_button_by_mode(page, messages):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.set_mode(True)
    assert page.clear_button.cget("text") == "이 쪽 수정 되돌리기"
    page.go(1)
    drag(page, (0.5, 0.5), (0.8, 0.7))
    page.go(2)
    drag(page, (0.5, 0.5), (0.8, 0.7))
    page.clear_rects()
    assert page.boxes.edited_pages() == [1] and len(page.boxes.common) == 1
    page.set_mode(False)
    assert page.clear_button.cget("text") == "영역 모두 지우기"
    messages.answer = False
    page.clear_rects()
    assert len(messages.asked) == 1
    assert len(page.boxes.common) == 1 and page.boxes.edited_pages() == [1]
    messages.answer = True
    page.clear_rects()
    assert page.boxes.common == [] and page.boxes.edited_pages() == []


def test_clear_without_page_edits_does_not_ask(page, messages):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.clear_rects()
    assert messages.asked == [] and page.boxes.common == []


def test_undo_by_mode(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.set_mode(True)
    drag(page, (0.5, 0.5), (0.8, 0.7))
    page.undo_rect()
    assert page.boxes.own == {} and page.selected is None
    page.undo_rect()                                        # 전용 상자가 없으면 공통은 그대로
    assert len(page.boxes.common) == 1
    page.set_mode(False)
    page.undo_rect()
    assert page.boxes.common == []


@pytest.mark.parametrize("text, expected", [("3", 2), ("0", 0), ("99", 2), ("", 1), ("abc", 1)])
def test_page_jump_clamps(page, text, expected):
    page.set_mode(True)
    page.go(1)
    page.page_entry.delete(0, "end")
    page.page_entry.insert(0, text)
    page.jump()
    assert page.index == expected and page.page_entry.get() == str(expected + 1)


def test_go_outside_range_is_ignored(page):
    page.set_mode(True)
    page.go(-1)
    page.go(3)
    assert page.index == 0


@pytest.mark.parametrize("change", [lambda p: p.go(2), lambda p: p.set_mode(False)])
def test_page_change_cancels_drag(page, change):
    page.set_mode(True)
    page._press(at(page, (0.1, 0.1)))
    change(page)
    page._release(at(page, (0.5, 0.5)))
    assert page.boxes.common == [] and page.boxes.own == {}


def test_delete_key_ignored_when_hidden_or_in_entry(app, page, monkeypatch):
    page.set_mode(True)
    drag(page, (0.5, 0.5), (0.8, 0.7))
    app.show("merge")
    app.update()
    page._on_delete_key(None)
    assert len(page.boxes.own[0]) == 1
    app.show("mask")
    app.update()
    monkeypatch.setattr(page, "focus_get", lambda: page.page_entry._entry)
    page._on_delete_key(None)
    assert len(page.boxes.own[0]) == 1
    monkeypatch.setattr(page, "focus_get", lambda: page.cv)
    page._on_delete_key(None)
    assert page.boxes.own == {}


def test_keyboard_events_are_connected(app, page):
    page.set_mode(True)
    drag(page, (0.5, 0.5), (0.8, 0.7))
    page.cv.focus_force()
    app.update()
    page.cv.event_generate("<Delete>", when="now")
    app.update()
    assert page.boxes.own == {}
    page.cv.event_generate("<Next>", when="now")
    app.update()
    assert page.index == 1
    page.cv.event_generate("<Prior>", when="now")
    app.update()
    assert page.index == 0


def test_new_file_resets(page, tmp_path):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.set_mode(True)
    page.go(2)
    page.solid.set(True)
    page.load(make(tmp_path / "b.pdf", pages=2))
    assert page.per_page is False and page.index == 0 and page.page_count == 2
    assert page.boxes.common == [] and page.selected is None and page.solid.get() is False


def test_run_with_nothing_on_shows_message_without_dialog(page, messages, monkeypatch):
    asked = []
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename",
                        lambda **kw: asked.append(kw) or "")
    drag(page, (0.1, 0.1), (0.4, 0.3))
    click(page, (0.2, 0.2))
    page.run()
    assert asked == [] and "가릴 영역이 없습니다" in messages.shown[-1][1]


def test_run_saves_and_reports_unmasked_pages(app, page, messages, monkeypatch, tmp_path):
    out = str(tmp_path / "out.pdf")
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename", lambda **kw: out)
    # 시험에는 mainloop 가 없어 다른 스레드에서 화면을 부를 수 없으므로 바로 실행합니다.
    monkeypatch.setattr(app, "run_bg", lambda work, done, msg="": done(work(), None))
    drag(page, (0.0, 0.0), (1.0, 0.2))
    page.set_mode(True)
    page.go(1)
    click(page, (0.5, 0.1))
    page.run()                                              # 3쪽은 열어 보지 않고 저장
    assert messages.shown[-1] == ("showinfo", "3쪽 중 2쪽에 비식별화를 적용했습니다.\n"
                                  "가려진 부분의 내용은 파일에서 삭제되었습니다."
                                  "\n\n가린 곳이 없는 쪽: 2")
    assert os.path.exists(out)
    with pymupdf.open(out) as doc:
        assert ["SECRET" in p.get_text() for p in doc] == [False, True, False]


def test_info_lists_edited_pages(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    assert page.info.cget("text") == "공통 1개"
    page.set_mode(True)
    page.go(1)
    click(page, (0.2, 0.2))
    assert page.info.cget("text") == "공통 1개 · 쪽별 수정: 2쪽"


def test_preview_failure_blocks_editing(page):
    page.set_mode(True)
    os.remove(page.src)
    page.go(2)
    assert page.view is None
    page._press(SimpleNamespace(x=10, y=10))
    page._release(SimpleNamespace(x=200, y=200))
    assert page.boxes.common == [] and page.boxes.own == {}


def test_page_navigation_shown_only_in_per_page_mode(app, page):
    app.update()
    assert not page.prev_button.winfo_ismapped() and not page.page_entry.winfo_ismapped()
    page.set_mode(True)
    app.update()
    assert page.prev_button.winfo_ismapped() and page.page_entry.winfo_ismapped()


def test_run_refuses_file_changed_after_load(app, page, messages, monkeypatch, tmp_path):
    out = str(tmp_path / "out.pdf")
    monkeypatch.setattr(widgets.filedialog, "asksaveasfilename", lambda **kw: out)

    def run_now(work, done, msg=""):
        try:
            result = work()
        except Exception as error:
            return done(None, error)
        done(result, None)

    monkeypatch.setattr(app, "run_bg", run_now)
    drag(page, (0.0, 0.0), (1.0, 0.2))
    doc = pymupdf.open()                       # 같은 이름, 같은 3쪽, 다른 내용
    for _ in range(3):
        doc.new_page(width=600, height=800).insert_text((40, 600), "SECRET")
    doc.save(page.src)
    doc.close()
    page.run()
    assert messages.shown[-1][0] == "showerror" and "다시 불러와" in messages.shown[-1][1]
    assert not os.path.exists(out)


def test_result_view_warns_when_page_one_differs(page):
    drag(page, (0.1, 0.1), (0.4, 0.3))
    page.set_mode(True)
    click(page, (0.2, 0.2))                                 # 1쪽에서만 끔
    page.set_mode(False)
    assert "실제 결과" not in page.info.cget("text")
    page.solid.set(True)
    page._show_preview()
    assert "1쪽의 실제 결과는 '쪽별 편집'에서 확인" in page.info.cget("text")
    page.set_mode(True)
    assert "실제 결과" not in page.info.cget("text")


def test_page_flip_reuses_open_document(page, tmp_path, monkeypatch):
    page.load(make(tmp_path / "many.pdf", pages=25))
    opened = []
    real = mask_page.open_pdf
    monkeypatch.setattr(mask_page, "open_pdf", lambda *a: opened.append(a) or real(*a))
    monkeypatch.setattr(pymupdf, "open", lambda *a, **kw: pytest.fail("쪽을 넘길 때 다시 열었습니다."))
    page.set_mode(True)
    for n in range(1, 21):
        page.go(n)
        assert page.view is not None
    assert opened == []


def test_loaded_source_is_not_locked(page, tmp_path):
    """열어 둔 채여도 원본의 이름 바꾸기·삭제가 막히지 않아야 합니다."""
    os.rename(page.src, tmp_path / "옮김.pdf")


def test_failed_load_keeps_previous_file(page, tmp_path, messages):
    before = page.src
    broken = tmp_path / "깨짐.pdf"
    broken.write_bytes(b"%PDF-1.4 broken")
    page.load(str(broken))
    assert messages.shown[-1][0] == "showerror" and page.src == before
    page.set_mode(True)
    page.go(2)
    assert page.view is not None
