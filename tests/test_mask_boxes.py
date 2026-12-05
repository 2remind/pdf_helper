"""비식별화 상자 상태: 모든 쪽 공통, 쪽별 예외, 쪽 전용."""
from pdf_helper_v3_2_0 import MaskBoxes

A, B, C = (0.1, 0.1, 0.3, 0.3), (0.5, 0.5, 0.9, 0.9), (0.6, 0.1, 0.8, 0.2)


def test_common_box_applies_to_every_page():
    m = MaskBoxes()
    m.add(A)
    assert m.active_rects(0) == [A] and m.active_rects(7) == [A]


def test_page_toggle_affects_only_that_page():
    m = MaskBoxes()
    a = m.add(A)
    m.toggle(a, 2)
    assert m.active_rects(2) == [] and m.active_rects(1) == [A]
    assert m.is_on(a, None) and m.edited_pages() == [2]


def test_toggle_back_removes_exception():
    m = MaskBoxes()
    a = m.add(A)
    m.toggle(a, 2)
    m.toggle(a, 2)
    assert m.edited_pages() == []


def test_common_changes_keep_exceptions_and_own_boxes():
    m = MaskBoxes()
    a = m.add(A)
    m.toggle(a, 2)
    m.add(C, 2)
    m.add(B)
    assert m.active_rects(2) == [B, C]
    m.toggle(a, None)
    m.toggle(a, None)
    assert m.active_rects(2) == [B, C] and m.active_rects(0) == [A, B]


def test_exception_survives_common_off_and_can_turn_page_on():
    m = MaskBoxes()
    a = m.add(A)
    m.toggle(a, 1)          # 1만 끔
    m.toggle(a, None)       # 공통도 끔
    m.toggle(a, 1)          # 1만 켬
    assert m.active_rects(1) == [A] and m.active_rects(0) == []


def test_delete_common_removes_exceptions():
    m = MaskBoxes()
    a = m.add(A)
    m.toggle(a, 3)
    m.delete(a)
    assert m.common == [] and m.edited_pages() == []


def test_delete_own_box():
    m = MaskBoxes()
    c = m.add(C, 4)
    m.delete(c)
    assert m.active_rects(4) == [] and m.edited_pages() == []


def test_hit_prefers_smallest_on_box_then_smallest():
    m = MaskBoxes()
    big, small = m.add((0, 0, 1, 1)), m.add((0.4, 0.4, 0.6, 0.6), 0)
    assert m.hit(0.5, 0.5, 0) is small
    assert m.hit(0.5, 0.5, None) is big          # 공통 화면에서는 전용 상자가 안 잡힘
    m.toggle(small, 0)
    assert m.hit(0.5, 0.5, 0) is big
    m.toggle(big, 0)
    assert m.hit(0.5, 0.5, 0) is small
    assert MaskBoxes().hit(0.5, 0.5, 0) is None


def test_undo_last_and_reset_page():
    m = MaskBoxes()
    a = m.add(A)
    b = m.add(B)
    c = m.add(C, 1)
    m.toggle(a, 1)
    assert m.undo_last(1) is c and m.undo_last(1) is None
    m.add(C, 1)
    m.reset_page(1)
    assert m.active_rects(1) == [A, B]
    assert m.undo_last(None) is b
    m.clear()
    assert m.common == [] and m.edited_pages() == []
