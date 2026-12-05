import io

import pymupdf
import pytest
from PIL import Image

from pdfh.common import NullReporter, RecordingReporter
from pdfh.compress import CFG, LEVELS, compress_file


def big_image_pdf(tmp_path, dpi=300):
    """A4 한 쪽을 가득 채우는 고해상도 사진(잡음 섞인 그림)이 든 PDF."""
    size = (int(595 / 72 * dpi), int(842 / 72 * dpi))
    noise = Image.effect_noise((size[0] // 4, size[1] // 4), 60).resize(size).convert("RGB")
    buf = io.BytesIO()
    noise.save(buf, "JPEG", quality=95)
    path = tmp_path / "사진 문서.pdf"
    with pymupdf.open() as doc:
        doc.new_page(width=595, height=842).insert_image(pymupdf.Rect(0, 0, 595, 842), stream=buf.getvalue())
        doc.save(path)
    return path


def test_levels_and_settings_unchanged():
    assert [k for k, _, _ in LEVELS] == ["max", "high", "normal"]
    assert CFG["max"] == dict(thr=90, tgt=72, q=30, always=True, raster=(90, 35))


def test_never_larger_than_source(make_pdf, tmp_path):
    src = make_pdf(pages=2)                       # 글자만 있어 더 줄지 않음
    out = tmp_path / "o.pdf"
    r = compress_file(str(src), str(out), "high", NullReporter())
    if r.same:
        assert r.after == r.before == src.stat().st_size and out.read_bytes() == src.read_bytes()
    else:
        assert r.after < r.before


@pytest.mark.parametrize("level", ["normal", "high", "max"])
def test_big_image_shrinks(tmp_path, level):
    src = big_image_pdf(tmp_path)
    rep = RecordingReporter()
    r = compress_file(str(src), str(tmp_path / f"{level}.pdf"), level, rep)
    assert not r.same and r.after < r.before and r.shrunk + r.rasterized >= 1
    assert ("step", 1, 1, "압축 중", "쪽") in rep.calls and rep.calls[-1][0] == "busy"


def test_larger_result_is_replaced_by_source(tmp_path, monkeypatch):
    from pdfh import compress
    src = big_image_pdf(tmp_path, dpi=40)
    monkeypatch.setattr(compress, "_save", lambda doc, dst: open(dst, "wb").write(b"x" * 10_000_000))
    out = tmp_path / "o.pdf"
    r = compress_file(str(src), str(out), "normal", NullReporter())
    assert r.same and out.read_bytes() == src.read_bytes()
