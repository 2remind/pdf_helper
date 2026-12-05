import pytest

from pdfh.common import (RecordingReporter, file_digest, fmt_size, format_pages, natural_key, open_pdf,
                         page_to_pil, parse_pages, render_page, same_path)


def test_parse_pages():
    assert parse_pages("1-3, 5,8", 10) == {0, 1, 2, 4, 7}
    assert parse_pages("3-1", 5) == {0, 1, 2}
    with pytest.raises(ValueError, match="1~5"):
        parse_pages("4-6", 5)


def test_natural_key_orders_numbers():
    names = ["10번.pdf", "2번.pdf", "1번.pdf"]
    assert sorted(names, key=natural_key) == ["1번.pdf", "2번.pdf", "10번.pdf"]


def test_same_path_ignores_case_and_slashes(tmp_path):
    assert same_path(str(tmp_path / "A.pdf"), str(tmp_path).upper() + "/a.PDF")
    assert not same_path(str(tmp_path / "A.pdf"), str(tmp_path / "B.pdf"))


def test_format_pages():
    assert format_pages([1, 2, 3, 5]) == "1-3, 5"
    assert format_pages(list(range(1, 50, 2)), limit=3) == "1, 3, 5 외"


def test_fmt_size():
    assert fmt_size(500) == "500 B" and fmt_size(1536) == "1.5 KB"


def test_open_pdf_rejects_password(make_pdf):
    with pytest.raises(ValueError, match="암호"):
        open_pdf(str(make_pdf(password="1234")))


def test_korean_path_and_render(make_pdf):
    path = make_pdf(pages=1)
    assert "한글 폴더 (1)" in str(path)
    with open_pdf(str(path)) as doc:
        assert "문서 1쪽" in doc[0].get_text()
        assert render_page(doc[0], 0.5).size == (298, 421)
        assert page_to_pil(doc[0], 72).size == (595, 842)


def test_file_digest_changes_with_content(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"1")
    first = file_digest(str(f))
    f.write_bytes(b"2")
    assert len(first) == 64 and file_digest(str(f)) != first


def test_recording_reporter():
    rep = RecordingReporter()
    rep.step(1, 2, "저장 중")
    rep.busy("끝")
    assert rep.calls == [("step", 1, 2, "저장 중", "쪽"), ("busy", "끝")]
