from pathlib import Path

import pymupdf

from pdfh.common import NullReporter, RecordingReporter
from pdfh.compose import PageRef, build_pdf, merge_files, split_pages


def page_texts(path):  # 쪽마다 첫 줄 글자
    with pymupdf.open(path) as d:
        return [p.get_text().split("\n")[0] for p in d]


def test_build_pdf_order_rotation_and_runs(make_pdf, tmp_path):
    a, b = make_pdf("가.pdf", 3), make_pdf("나.pdf", 2)
    refs = [PageRef(str(b), 1), PageRef(str(a), 0), PageRef(str(a), 1, 90), PageRef(str(a), 2, 90)]
    rep = RecordingReporter()
    out = tmp_path / "결과.pdf"
    assert build_pdf(refs, str(out), False, rep) == 4
    assert page_texts(out) == ["나 2쪽", "가 1쪽", "가 2쪽", "가 3쪽"]
    with pymupdf.open(out) as d:
        assert [p.rotation for p in d] == [0, 0, 90, 90]
    assert [c for c in rep.calls if c[0] == "step"][-1][1:3] == (4, 4)


def test_numbering_reads_upright_on_rotated_page(make_pdf, tmp_path):
    src = make_pdf(pages=2, rotation=90)
    out = tmp_path / "번호.pdf"
    build_pdf([PageRef(str(src), 0), PageRef(str(src), 1)], str(out), True, NullReporter())
    with pymupdf.open(out) as d:
        page = d[1]
        # 글자 좌표는 돌리기 전 기준이므로 보이는 방향으로 바꿔서 확인합니다.
        stamp = [pymupdf.Rect(w[:4]) * page.rotation_matrix for w in page.get_text("words") if w[4] == "2/2"]
        assert stamp and stamp[0].y1 > page.rect.height * 0.9 and stamp[0].width > stamp[0].height


def test_split_names_collide_and_numbers(make_pdf, tmp_path):
    a = make_pdf("문서.pdf", 3)
    refs = [PageRef(str(a), 1), PageRef(str(a), 1, 180)]
    files = split_pages(refs, [2, 5], str(tmp_path), True, 7, NullReporter())
    assert [Path(f).name for f in files] == ["문서_002.pdf", "문서_002_2.pdf"]
    with pymupdf.open(files[1]) as d:
        assert "5/7" in d[0].get_text() and d[0].rotation == 180


def test_merge_files_in_order(make_pdf, tmp_path):
    a, b = make_pdf("가.pdf", 1), make_pdf("나.pdf", 2)
    out = tmp_path / "합.pdf"
    assert merge_files([str(b), str(a)], str(out), True) == 3
    assert page_texts(out) == ["나 1쪽", "나 2쪽", "가 1쪽"]
    with pymupdf.open(out) as d:
        assert "3/3" in d[2].get_text()


def test_merge_files_empty_list_saves_nothing(tmp_path):
    assert merge_files([], str(tmp_path / "x.pdf"), False) == 0
    assert not (tmp_path / "x.pdf").exists()


def test_split_does_not_overwrite_listed_originals(make_pdf, tmp_path):
    a = make_pdf("문서.pdf", 3)
    other = make_pdf("문서_002.PDF", 1, folder=a.parent)
    before = other.read_bytes()
    files = split_pages([PageRef(str(a), 1)], [2], a.parent.as_posix(), False, 3, NullReporter(),
                        keep=[str(a), str(other)])
    assert [Path(f).name for f in files] == ["문서_002_2.pdf"]
    assert other.read_bytes() == before
