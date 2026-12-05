"""비식별화: 가릴 상자의 상태와, 그 자리를 '지우고' 저장하는 처리. 화면은 모릅니다."""
from dataclasses import dataclass

import pymupdf

from pdfh.common import file_digest, open_pdf


@dataclass(eq=False)          # 객체 자체를 dict 키로 씁니다.
class MaskBox:
    """가릴 영역 하나."""
    rect: tuple[float, float, float, float]   # (왼쪽, 위, 오른쪽, 아래), 보이는 쪽 크기 대비 비율(0~1)
    page: int | None = None                   # None 이면 모든 쪽 공통, 숫자(0부터)면 그 쪽 전용
    on: bool = True


class MaskBoxes:
    """비식별화 상자 상태. 화면은 모릅니다.

    page 인자: None 은 '모든 쪽 공통', 숫자(0부터)는 '쪽별 편집'의 그 쪽입니다.
    쪽별 예외는 공통 상자를 어느 한 쪽에서만 끄거나 켠 것이며, 공통 상태를 바꿔도 남습니다."""

    def __init__(self):
        self.common = []      # 공통 상자
        self.own = {}         # 쪽 -> 전용 상자 목록
        self.overrides = {}   # 쪽 -> {공통 상자: 그 쪽에서의 켜짐}

    def add(self, rect, page=None):
        box = MaskBox(tuple(rect), page)
        (self.common if page is None else self.own.setdefault(page, [])).append(box)
        return box

    def boxes_on(self, page):
        return self.common + self.own.get(page, [])

    def is_on(self, box, page):
        if box.page is None:
            return self.overrides.get(page, {}).get(box, box.on)
        return box.on

    def toggle(self, box, page):
        if page is None or box.page is not None:
            box.on = not box.on
            return
        on = not self.is_on(box, page)
        changed = self.overrides.setdefault(page, {})
        if on == box.on:      # 공통 상태와 같아지면 예외가 아닙니다.
            changed.pop(box, None)
            if not changed:
                del self.overrides[page]
        else:
            changed[box] = on

    def delete(self, box):
        if box.page is None:
            self.common.remove(box)
            for page in list(self.overrides):
                self.overrides[page].pop(box, None)
                if not self.overrides[page]:
                    del self.overrides[page]
            return
        self.own[box.page].remove(box)
        if not self.own[box.page]:
            del self.own[box.page]

    def hit(self, x, y, page):
        """(x, y) 비율 위치의 상자. 겹치면 켜진 것 중 가장 작은 것, 모두 꺼졌으면 가장 작은 것."""
        here = sorted((b for b in self.boxes_on(page)
                       if b.rect[0] <= x <= b.rect[2] and b.rect[1] <= y <= b.rect[3]),
                      key=lambda b: (b.rect[2] - b.rect[0]) * (b.rect[3] - b.rect[1]))
        return next((b for b in here if self.is_on(b, page)), here[0] if here else None)

    def undo_last(self, page):
        boxes = self.common if page is None else self.own.get(page)
        if not boxes:
            return None
        box = boxes[-1]
        self.delete(box)
        return box

    def reset_page(self, page):
        self.own.pop(page, None)
        self.overrides.pop(page, None)

    def clear(self):
        self.common.clear()
        self.own.clear()
        self.overrides.clear()

    def edited_pages(self):
        return sorted(set(self.own) | set(self.overrides))

    def active_rects(self, page):
        """그 쪽에서 실제로 가릴 사각형."""
        return [b.rect for b in self.boxes_on(page) if self.is_on(b, page)]


def remove_xfa(doc):
    """XFA 서식은 입력 값을 따로 한 벌 더 갖고 있어, 입력 칸을 지워도 남으므로 통째로 없앱니다."""
    catalog = doc.pdf_catalog()
    kind, value = doc.xref_get_key(catalog, "AcroForm")
    if kind == "null":
        return
    target, key = (int(value.split()[0]), "XFA") if kind == "xref" else (catalog, "AcroForm/XFA")
    if doc.xref_get_key(target, key)[0] != "null":
        doc.xref_set_key(target, key, "null")


def mask_pdf(src, dst, boxes, rep, expected_pages=None, expected_digest=None):
    """쪽마다 켜진 상자 자리를 '지우고' 검은색으로 채워 dst 에 저장합니다. (별도 스레드에서 실행)

    돌려주는 값: (전체 쪽수, 가린 곳이 없는 쪽 번호 목록(1부터))"""
    img_mode = getattr(pymupdf, "PDF_REDACT_IMAGE_PIXELS", 2)                  # 그림은 겹친 부분의 픽셀만 지움
    gfx_mode = getattr(pymupdf, "PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED", 2)    # 선·도형도 닿으면 지움
    if expected_digest is not None and file_digest(src) != expected_digest:
        raise ValueError("파일을 불러온 뒤 내용이 바뀌었습니다. PDF를 다시 불러와 주세요.")
    doc = open_pdf(src)
    try:
        n = doc.page_count
        if expected_pages is not None and n != expected_pages:
            raise ValueError("파일을 불러온 뒤 쪽수가 달라졌습니다. PDF를 다시 불러와 주세요.")
        unmasked = []
        for i in range(n):
            rep.step(i, n, "비식별화 중")
            rects = boxes.active_rects(i)
            if not rects:
                unmasked.append(i + 1)
                continue
            page = doc[i]
            r = page.rect  # 화면에 보이는 쪽 크기 (회전 반영)
            targets = []
            for a, b, c, d in rects:
                visible = pymupdf.Rect(r.x0 + a * r.width, r.y0 + b * r.height,
                                       r.x0 + c * r.width, r.y0 + d * r.height)
                # 회전된 쪽은 PDF 내부 좌표가 다르므로 원래 좌표로 되돌려서 적용
                targets.append(visible * page.derotation_matrix)

            # 입력 양식 칸은 주석 목록에 나오지 않으므로 따로 삭제 (값까지 없어짐).
            # 실패하면 값이 남은 채 저장되지 않도록 오류를 그대로 올립니다.
            for widget in list(page.widgets()):
                if any(widget.rect.intersects(t) for t in targets):
                    page.delete_widget(widget)

            # 가릴 곳에 걸친 메모·스탬프 같은 주석에도 내용이 숨어 있을 수 있으니 함께 삭제
            try:
                annot = page.first_annot
                while annot:
                    if any(annot.rect.intersects(t) for t in targets):
                        annot = page.delete_annot(annot)
                    else:
                        annot = annot.next
            except Exception:
                pass

            for t in targets:
                page.add_redact_annot(t, fill=(0, 0, 0))  # fill=(0,0,0) 이 검은색
            try:
                page.apply_redactions(images=img_mode, graphics=gfx_mode, text=0)
            except TypeError:  # 옛 PyMuPDF 버전은 graphics/text 옵션이 없음
                page.apply_redactions(images=img_mode)
        rep.step(n, n, "비식별화 중")
        remove_xfa(doc)
        rep.busy("저장 중...")
        # garbage=4: 지워진 내용이 파일 안에 찌꺼기로 남지 않도록 쓰지 않는 데이터를 모두 정리
        doc.save(dst, garbage=4, deflate=True, clean=True)
        return n, unmasked
    finally:
        doc.close()
