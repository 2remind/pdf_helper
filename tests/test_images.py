from PIL import Image

from pdfh.common import NullReporter
from pdfh.images import export_images


def test_export_names_and_count(make_pdf, tmp_path):
    n = export_images(str(make_pdf("보고서.pdf", 2)), str(tmp_path), "png", 72, NullReporter())
    assert n == 2 and (tmp_path / "보고서_002.png").exists()


def test_export_jpg_and_bmp_at_dpi(make_pdf, tmp_path):
    src = str(make_pdf("크기.pdf", 1))
    for fmt in ("jpg", "bmp"):
        export_images(src, str(tmp_path), fmt, 144, NullReporter())
        with Image.open(tmp_path / f"크기_001.{fmt}") as img:
            assert img.size == (1190, 1684)
