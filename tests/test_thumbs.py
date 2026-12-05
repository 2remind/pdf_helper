import os
import time

import pymupdf

from pdfh import thumbs as thumbs_module
from pdfh.thumbs import FileError, FileInfo, Thumb, ThumbWorker


def drain(worker, until, timeout=2.0):
    """조건을 만족할 때까지 결과를 모읍니다."""
    got, end = [], time.time() + timeout
    while time.time() < end:
        got += worker.poll()
        if until(got):
            return got
        time.sleep(0.01)
    raise AssertionError(f"시간 안에 끝나지 않음: {got[:5]}")


def thumbs(results, sharp=False):
    return [r for r in results if isinstance(r, Thumb) and r.sharp == sharp]


def test_file_info_first_then_all_thumbs(make_pdf):
    w = ThumbWorker()
    p = str(make_pdf(pages=5))
    w.add_file(p)
    got = drain(w, lambda rs: len(thumbs(rs)) == 5)
    assert isinstance(got[0], FileInfo) and got[0].count == 5
    assert [t.no for t in thumbs(got)] == [0, 1, 2, 3, 4]
    assert [t.image.size for t in thumbs(got)] == got[0].dims
    assert all(t.image.width <= 180 and t.image.height <= 252 for t in thumbs(got))
    drain(w, lambda rs: w.pending() == 0)
    w.close()


def test_want_moves_pages_to_front(make_pdf):
    w = ThumbWorker()
    p = str(make_pdf(pages=200))
    w.add_file(p)
    got = drain(w, lambda rs: any(isinstance(r, FileInfo) for r in rs))
    w.want([(p, 199)])
    got += drain(w, lambda rs: any(t.no == 199 for t in thumbs(rs)), timeout=5)
    assert len(thumbs(got)) < 200
    got += drain(w, lambda rs: w.pending() == 0, timeout=10)
    assert sorted(t.no for t in thumbs(got)) == list(range(200))      # 같은 쪽을 두 번 만들지 않음
    w.close()


def test_sharp_request_jumps_queue(make_pdf):
    w = ThumbWorker()
    p = str(make_pdf(pages=200))
    w.add_file(p)
    w.sharp(p, 150, 90, (400, 300))
    got = drain(w, lambda rs: any(thumbs(rs, True)))
    assert len(thumbs(got)) < 200
    sharp = thumbs(got, True)[0]
    assert sharp.image.size == (400, 300) and (sharp.no, sharp.rot, sharp.size) == (150, 90, (400, 300))
    w.close()


def test_cancel_file_drops_late_results(make_pdf):
    w = ThumbWorker()
    p = str(make_pdf(pages=300))
    w.add_file(p)
    time.sleep(0.05)
    w.cancel_file(p)
    time.sleep(0.5)
    assert w.poll() == [] and w.pending() == 0
    w.close()


def test_bad_files_report_error(make_pdf, tmp_path):
    broken = tmp_path / "깨짐.pdf"
    broken.write_bytes(b"%PDF-1.4 broken")
    empty = tmp_path / "빈.pdf"
    empty.write_bytes(
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\n"
        b"trailer<</Root 1 0 R>>\n%%EOF\n")
    w = ThumbWorker()
    for p in (make_pdf(password="1"), broken, empty):
        w.add_file(str(p))
    got = drain(w, lambda rs: sum(isinstance(r, FileError) for r in rs) == 3)
    messages = {os.path.basename(e.path): e.message for e in got if isinstance(e, FileError)}
    assert "암호" in messages["문서.pdf"] and messages["빈.pdf"] == "페이지가 없는 PDF입니다."
    w.close()


def test_source_file_released_when_idle(make_pdf, tmp_path):
    w = ThumbWorker()
    p = str(make_pdf(pages=2))
    w.add_file(p)
    drain(w, lambda rs: len(thumbs(rs)) == 2)
    time.sleep(1.0)
    os.rename(p, str(tmp_path / "옮김.pdf"))      # 열어 둔 채라면 Windows 에서 실패
    w.close()


def test_render_failure_reports_file_once(make_pdf, monkeypatch):
    def boom(page, zoom):
        raise RuntimeError("그릴 수 없음")

    monkeypatch.setattr(thumbs_module, "render_page", boom)
    w = ThumbWorker()
    w.add_file(str(make_pdf(pages=20)))
    got = drain(w, lambda rs: w.pending() == 0 and rs)
    assert sum(isinstance(r, FileError) for r in got) == 1
    w.close()


def test_hold_pauses_new_work(make_pdf):
    w = ThumbWorker()
    with w.hold():
        w.add_file(str(make_pdf(pages=3)))
        time.sleep(0.3)
        assert w.poll() == [] and w.pending() > 0
    drain(w, lambda rs: len(thumbs(rs)) == 3)
    w.close()
