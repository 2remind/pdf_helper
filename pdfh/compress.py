"""PDF 용량 줄이기. 화면은 모릅니다."""
import io
import os
import shutil
from dataclasses import dataclass

import pymupdf
from PIL import Image

from pdfh.common import open_pdf, page_to_pil

LEVELS = [("max", "가장 많이 줄이기", "용량 최우선. 이미지를 가장 낮은 화질로 줄이고, 그래도 큰 쪽은 통째로 그림으로 바꿀 수 있습니다. "
                                     "(그림이 된 쪽은 글자 선택·검색 불가)"),
          ("high", "많이 줄이기", "이미지 해상도·화질을 눈에 띄게 낮춥니다. 글자는 그대로 유지됩니다."),
          ("normal", "보통으로 줄이기", "시인성 우선. 해상도가 너무 높은 이미지만 줄입니다.")]

# thr: 이 해상도(dpi)보다 높은 이미지를 줄임 / tgt: 줄일 목표 해상도 / q: JPEG 화질(낮을수록 용량↓)
# always: 해상도가 낮아도 화질만 낮춰 다시 저장할지 / raster: (dpi, 화질) 쪽 전체를 그림으로 바꾸는 최후 수단
CFG = {
    "normal": dict(thr=200, tgt=150, q=75, always=False, raster=None),
    "high":   dict(thr=120, tgt=90,  q=45, always=True,  raster=None),
    "max":    dict(thr=90,  tgt=72,  q=30, always=True,  raster=(90, 35)),
}


def _shrink_images(doc, page, cfg, seen, stats):
    """이 쪽에 쓰인 이미지를 줄입니다. 같은 이미지가 여러 쪽에 쓰였어도 한 번만 처리합니다."""
    for img in page.get_images(full=True):
        xref = img[0]
        if xref in seen:
            continue
        seen.add(xref)
        stats["images"] += 1
        try:
            if img[1]:  # 투명 마스크가 있는 이미지는 건드리지 않음
                continue
            info = doc.extract_image(xref)
            if not info or info.get("bpc", 8) == 1:  # 흑백(1비트) 이미지는 이미 작음
                continue
            if info.get("colorspace") not in (1, 3):  # 흑백/컬러만 처리
                continue
            old_len = len(doc.xref_stream_raw(xref))
            if old_len < 8 * 1024:  # 너무 작은 이미지는 건너뜀
                continue
            rects = page.get_image_rects(xref)
            if not rects:
                continue
            w_in = max(r.width for r in rects) / 72.0
            w, h = info["width"], info["height"]
            eff_dpi = w / w_in if w_in > 0 else 0
            scale = 1.0
            if eff_dpi > cfg["thr"]:
                scale = cfg["tgt"] / eff_dpi
            elif not cfg["always"]:
                continue
            im = Image.open(io.BytesIO(info["image"]))
            if im.mode in ("RGBA", "LA", "PA"):
                continue
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            if scale < 1.0:
                im = im.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=cfg["q"], optimize=True)
            data = buf.getvalue()
            if len(data) < old_len * 0.95:  # 5% 이상 줄 때만 교체
                page.replace_image(xref, stream=data)
                stats["shrunk"] += 1
        except Exception:
            continue  # 문제가 있는 이미지는 그대로 두고 다음으로

def _maybe_rasterize(doc, page, raster, stats):
    """이미지 용량이 큰 쪽을 낮은 화질의 그림 한 장으로 바꿔서 더 작아질 때만 교체합니다."""
    if page.rotation != 0:
        return
    img_bytes = 0
    for img in page.get_images(full=True):
        for x in (img[0], img[1]):
            if x:
                try:
                    img_bytes += len(doc.xref_stream_raw(x))
                except Exception:
                    pass
    if img_bytes < 30 * 1024:  # 이미지가 거의 없는 쪽(글자 위주)은 그대로 둠 -> 용량이 늘어나는 것을 방지
        return
    dpi, q = raster
    buf = io.BytesIO()
    page_to_pil(page, dpi).save(buf, "JPEG", quality=q, optimize=True)
    data = buf.getvalue()
    if len(data) < img_bytes * 0.7:  # 확실히 작아질 때만
        for cx in page.get_contents():
            doc.update_stream(cx, b" ")
        page.insert_image(page.rect, stream=data)
        stats["rasterized"] += 1


def _compress(src, dst, level, rep):
    cfg = CFG[level]
    doc = open_pdf(src)
    n = doc.page_count
    stats = {"images": 0, "shrunk": 0, "rasterized": 0}
    seen = set()
    can_replace = hasattr(pymupdf.Page, "replace_image")
    try:
        for i in range(n):
            rep.step(i, n, "압축 중")
            page = doc[i]
            if can_replace:
                _shrink_images(doc, page, cfg, seen, stats)
            if cfg["raster"]:
                _maybe_rasterize(doc, page, cfg["raster"], stats)
        rep.step(n, n, "압축 중")
        if not can_replace:  # 구버전 PyMuPDF 대비
            try:
                doc.rewrite_images(dpi_threshold=cfg["thr"], dpi_target=cfg["tgt"], quality=cfg["q"])
            except Exception:
                pass
        rep.busy("마무리 정리·저장 중... (큰 파일은 시간이 걸릴 수 있습니다)")
        try:
            doc.subset_fonts()
        except Exception:
            pass
        _save(doc, dst)
    finally:
        doc.close()
    return stats


def _save(doc, dst):
    doc.save(dst, garbage=4, deflate=True, deflate_images=True, deflate_fonts=True, clean=True)


@dataclass
class CompressResult:
    before: int        # 원본 크기
    after: int         # 저장한 크기
    images: int        # 살펴본 이미지 수
    shrunk: int        # 줄인 이미지 수
    rasterized: int    # 통째로 그림이 된 쪽 수
    same: bool         # 더 줄지 않아 원본을 그대로 저장했는지


def compress_file(src, dst, level, rep):
    """src 를 level 강도로 줄여 dst 에 저장합니다. 결과가 원본 이상이면 원본을 그대로 복사합니다."""
    stats = _compress(src, dst, level, rep)
    before, after = os.path.getsize(src), os.path.getsize(dst)
    same = after >= before
    if same:
        shutil.copyfile(src, dst)
        after = before
    return CompressResult(before, after, stats["images"], stats["shrunk"], stats["rasterized"], same)
