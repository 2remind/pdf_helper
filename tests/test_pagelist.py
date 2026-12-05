import pytest

from pdfh.compose import PageRef
from pdfh.pagelist import PageList


def labels(pl):
    return [f"{i.path}{i.no + 1}" for i in pl.items]


def test_append_reset_and_edited():
    pl = PageList()
    pl.append_file("a", 3)
    pl.append_file("b", 2)
    counts = {"a": 3, "b": 2}
    assert labels(pl) == ["a1", "a2", "a3", "b1", "b2"] and not pl.is_edited(["a", "b"], counts)
    assert pl.is_edited(["b", "a"], counts)
    pl.items[0].checked = True
    assert pl.rotate_checked(-90) == 1
    assert pl.items[0].rot == 270 and pl.is_edited(["a", "b"], counts)
    pl.reset(["b", "a"], counts)
    assert labels(pl) == ["b1", "b2", "a1", "a2", "a3"] and all(i.rot == 0 and not i.checked for i in pl.items)


def test_select_range_and_set_all():
    pl = PageList()
    pl.append_file("a", 4)
    pl.items[3].checked = True
    pl.select_range("1-2")
    assert [i.no for i in pl.checked()] == [0, 1]
    with pytest.raises(ValueError, match="페이지 범위"):
        pl.select_range("9")
    pl.set_all(True)
    assert len(pl.checked()) == 4


def test_move_checked_stops_at_edges():
    pl = PageList()
    pl.append_file("a", 3)
    assert not pl.move_checked(1)
    pl.select_range("1,3")
    assert not pl.move_checked(-1) and not pl.move_checked(1)
    pl.select_range("2-3")
    assert pl.move_checked(-1)
    assert labels(pl) == ["a2", "a3", "a1"]


def test_delete_checked():
    pl = PageList()
    pl.append_file("a", 3)
    pl.select_range("2")
    assert [i.no for i in pl.delete_checked()] == [1] and labels(pl) == ["a1", "a3"]


def test_drag_group_down_and_up():
    pl = PageList()
    pl.append_file("a", 5)
    pl.select_range("1,2")
    a1, a2, a3, a4, _ = pl.items
    assert pl.drag_group(a3) == [a3]
    assert pl.drop(pl.drag_group(a1), a1, a4)
    assert labels(pl) == ["a3", "a4", "a1", "a2", "a5"]
    assert not pl.drop(pl.drag_group(a1), a1, a2)          # 함께 끄는 칸 위에 놓으면 그대로
    assert pl.drop(pl.drag_group(a2), a2, a3)              # 위로 끌면 놓은 칸 앞
    assert labels(pl) == ["a1", "a2", "a3", "a4", "a5"]


def test_refs_and_remove_files():
    pl = PageList()
    pl.append_file("a", 2)
    pl.append_file("b", 1)
    pl.items[2].checked = True
    pl.items[2].rot = 90
    assert pl.refs(True) == [PageRef("b", 0, 90)]
    assert len(pl.refs(False)) == 3
    assert len(pl.remove_files({"a"})) == 2 and labels(pl) == ["b1"]
