"""비식별화 저장 결과 (가상 데이터)."""
import os

import pymupdf
import pytest

from pdf_helper_v3_2_0 import MaskBoxes, MaskPage

TOP = (0, 0, 1, 0.5)


def nothing(*args):
    pass


def make(path, pages=3, rotation=0, sizes=None):
    """눈에 보이는 왼쪽 위에 SECRET{n}, 아래쪽에 KEEP{n} 을 넣은 PDF."""
    doc = pymupdf.open()
    for n in range(pages):
        w, h = sizes[n] if sizes else (600, 800)
        page = doc.new_page(width=w, height=h)
        page.set_rotation(rotation)
        for point, text in (((40, 60), f"SECRET{n + 1}"),
                            ((40, page.rect.height - 40), f"KEEP{n + 1}")):
            page.insert_text(pymupdf.Point(point) * page.derotation_matrix, text, rotate=rotation)
    doc.save(path)
    doc.close()
    return str(path)


def save(src, dst, boxes, **kw):
    return MaskPage.mask_pdf(str(src), str(dst), boxes, nothing, nothing, **kw)


def texts_of(path):
    with pymupdf.open(path) as doc:
        return [page.get_text() for page in doc]


def test_common_box_with_page_exception(tmp_path):
    src, dst = make(tmp_path / "a.pdf"), tmp_path / "b.pdf"
    boxes = MaskBoxes()
    top = boxes.add(TOP)
    boxes.toggle(top, 1)
    assert save(src, dst, boxes) == (3, [2])
    texts = texts_of(dst)
    assert ["SECRET" in t for t in texts] == [False, True, False]
    assert all(f"KEEP{i + 1}" in t for i, t in enumerate(texts))


def test_own_box_only_on_its_page(tmp_path):
    src, dst = make(tmp_path / "a.pdf"), tmp_path / "b.pdf"
    boxes = MaskBoxes()
    boxes.add(TOP, 2)
    assert save(src, dst, boxes) == (3, [1, 2])
    assert ["SECRET" in t for t in texts_of(dst)] == [True, True, False]


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_rotated_page_uses_visible_position(tmp_path, rotation):
    src, dst = make(tmp_path / "a.pdf", pages=1, rotation=rotation), tmp_path / "b.pdf"
    boxes = MaskBoxes()
    boxes.add(TOP)
    save(src, dst, boxes)
    text = texts_of(dst)[0]
    assert "SECRET1" not in text and "KEEP1" in text


def test_mixed_page_sizes(tmp_path):
    src = make(tmp_path / "a.pdf", pages=2, sizes=[(600, 800), (800, 400)])
    dst = tmp_path / "b.pdf"
    boxes = MaskBoxes()
    boxes.add(TOP)
    save(src, dst, boxes)
    texts = texts_of(dst)
    assert all("SECRET" not in t for t in texts)
    assert "KEEP1" in texts[0] and "KEEP2" in texts[1]


def test_page_count_changed_is_rejected(tmp_path):
    src, dst = make(tmp_path / "a.pdf"), tmp_path / "b.pdf"
    boxes = MaskBoxes()
    boxes.add(TOP)
    with pytest.raises(ValueError, match="다시 불러와"):
        save(src, dst, boxes, expected_pages=2)
    assert not os.path.exists(dst)


def make_form(path, rotation=0):
    doc = pymupdf.open()
    page = doc.new_page(width=600, height=800)
    widget = pymupdf.Widget()
    widget.field_name, widget.field_type = "name", pymupdf.PDF_WIDGET_TYPE_TEXT
    widget.rect, widget.field_value = pymupdf.Rect(100, 100, 300, 130), "FAKESECRET"
    page.add_widget(widget)
    page.set_rotation(rotation)
    doc.save(path)
    doc.close()
    return str(path)


def raw_contains(path, word):
    """파일 안 어느 객체·스트림에든 글자가 남았는지."""
    plain, encoded = word.encode(), word.encode().hex().upper().encode()
    with pymupdf.open(path) as doc:
        for xref in range(1, doc.xref_length()):
            data = doc.xref_object(xref).encode()
            if doc.xref_is_stream(xref):
                data += doc.xref_stream(xref) or b""
            if plain in data or encoded in data.upper():
                return True
    return False


@pytest.mark.parametrize("rotation", [0, 90])
def test_form_field_value_is_removed(tmp_path, rotation):
    src, dst = make_form(tmp_path / "a.pdf", rotation), tmp_path / "b.pdf"
    boxes = MaskBoxes()
    boxes.add((0, 0, 1, 1))
    save(src, dst, boxes)
    with pymupdf.open(dst) as out:
        assert list(out[0].widgets()) == []
        assert "FAKESECRET" not in out[0].get_text()
    assert not raw_contains(dst, "FAKESECRET")


def test_form_field_outside_box_is_kept(tmp_path):
    src, dst = make_form(tmp_path / "a.pdf"), tmp_path / "b.pdf"
    boxes = MaskBoxes()
    boxes.add((0, 0.5, 1, 1))
    save(src, dst, boxes)
    with pymupdf.open(dst) as out:
        assert [w.field_value for w in out[0].widgets()] == ["FAKESECRET"]


def test_format_pages():
    from pdf_helper_v3_2_0 import format_pages

    assert format_pages([2]) == "2"
    assert format_pages([2, 4, 5, 6, 7, 9]) == "2, 4-7, 9"
    assert format_pages(list(range(1, 100, 2)), limit=3) == "1, 3, 5 외"


def test_several_form_fields_are_all_removed(tmp_path):
    src, dst = tmp_path / "a.pdf", tmp_path / "b.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=600, height=800)
    for n in range(3):
        widget = pymupdf.Widget()
        widget.field_name, widget.field_type = f"name{n}", pymupdf.PDF_WIDGET_TYPE_TEXT
        widget.rect = pymupdf.Rect(100, 100 + n * 50, 300, 130 + n * 50)
        widget.field_value = f"FAKESECRET{n}"
        page.add_widget(widget)
    doc.save(src)
    doc.close()
    boxes = MaskBoxes()
    boxes.add(TOP)
    save(src, dst, boxes)
    with pymupdf.open(dst) as out:
        assert list(out[0].widgets()) == []
    assert not raw_contains(dst, "FAKESECRET")


def test_source_content_changed_is_rejected(tmp_path):
    """쪽수가 같아도 내용이 바뀌면 상자 위치를 믿을 수 없으므로 저장하지 않습니다."""
    from pdf_helper_v3_2_0 import file_digest

    src, dst = make(tmp_path / "a.pdf"), tmp_path / "b.pdf"
    loaded = file_digest(src)
    make(tmp_path / "a.pdf", sizes=[(800, 600)] * 3)          # 같은 3쪽, 다른 배치
    boxes = MaskBoxes()
    boxes.add(TOP)
    with pytest.raises(ValueError, match="다시 불러와"):
        save(src, dst, boxes, expected_pages=3, expected_digest=loaded)
    assert not os.path.exists(dst)


@pytest.mark.parametrize("indirect", [True, False])
def test_xfa_form_data_is_removed(tmp_path, indirect):
    """XFA 서식은 입력 칸과 별도로 값을 한 벌 더 갖고 있습니다."""
    plain, src, dst = make_form(tmp_path / "plain.pdf"), tmp_path / "a.pdf", tmp_path / "b.pdf"
    with pymupdf.open(plain) as doc:
        catalog = doc.pdf_catalog()
        kind, value = doc.xref_get_key(catalog, "AcroForm")
        form = doc.xref_object(int(value.split()[0])) if kind == "xref" else value
        data = doc.get_new_xref()
        doc.update_object(data, "<<>>")
        doc.update_stream(data, b"<datasets><name>XFASECRET</name></datasets>")
        form = form.rstrip()[:-2] + f"/XFA [(datasets) {data} 0 R]>>"
        if indirect:
            target = doc.get_new_xref()
            doc.update_object(target, form)
            doc.xref_set_key(catalog, "AcroForm", f"{target} 0 R")
        else:
            doc.xref_set_key(catalog, "AcroForm", form)
        doc.save(src)
    assert raw_contains(src, "XFASECRET")
    boxes = MaskBoxes()
    boxes.add((0, 0, 1, 1))
    save(src, dst, boxes)
    assert not raw_contains(dst, "XFASECRET")
    assert not raw_contains(dst, "FAKESECRET")
