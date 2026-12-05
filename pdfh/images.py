"""PDF -> 이미지."""
import os

from pdfh.common import open_pdf, page_to_pil


def export_images(src, folder, fmt, dpi, rep):
    """모든 쪽을 folder 에 '{이름}_001.{fmt}' 형식으로 저장하고 장수를 돌려줍니다. (fmt: jpg/png/bmp)"""
    stem = os.path.splitext(os.path.basename(src))[0]
    with open_pdf(src) as doc:
        n = doc.page_count
        for i, page in enumerate(doc):
            rep.step(i, n, "이미지 변환 중")
            img = page_to_pil(page, dpi)
            path = os.path.join(folder, f"{stem}_{i + 1:03d}.{fmt}")
            if fmt == "jpg":
                img.save(path, "JPEG", quality=95)
            else:
                img.save(path, fmt.upper())
    return n
