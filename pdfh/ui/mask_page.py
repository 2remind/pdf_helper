"""PDF 비식별화 화면."""
import copy
import hashlib
import os
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk
from PIL import Image, ImageTk

from pdfh.common import FONT, format_pages, open_pdf, render_page
from pdfh.mask import MaskBoxes, mask_pdf
from pdfh.ui import theme
from pdfh.ui.widgets import BasePage, ask_save_pdf, clip_name


class MaskPage(BasePage):
    """PDF 비식별화: 미리보기에서 가릴 곳을 끌어 정하고, 그 자리를 검은색으로 '삭제'합니다.

    · 모든 쪽 공통: 1쪽에서 정한 상자가 모든 쪽의 같은 위치에 적용됩니다.
    · 쪽별 편집: 공통 상자를 그 쪽에서만 끄거나 켜고, 그 쪽에만 쓰는 상자를 더합니다.
    상자를 누르면 빼기·다시 넣기가 됩니다. 상자 상태는 MaskBoxes 가 관리합니다.
    저장(실제 삭제)은 pdfh.mask.mask_pdf 가 합니다.

    영역은 '쪽 크기에 대한 비율(0~1)'로 기억합니다. 그래서 쪽마다 크기가 달라도(가로/세로 혼합 등)
    같은 상대 위치가 가려집니다."""
    MIN_DRAG_PX = 6          # 이보다 작게 끌면 실수로 보고 영역으로 만들지 않음
    CLICK_PX = 4             # 이만큼까지 움직인 것은 끌기가 아니라 누르기
    PREVIEW_DPI = 150        # 미리보기 기준 그림 해상도 (화면 크기에 맞춰 줄여서 보여줌)
    PREVIEW_MAX_SIDE = 2200  # 아주 큰 도면도 감당할 수 있게 그림의 긴 변 최대 픽셀 제한
    CACHE_PAGES = 6          # 기억해 두는 쪽 그림 수
    MODES = ("모든 쪽 공통", "쪽별 편집")
    CANVAS_BG = ("#d5dae3", "#34383d")      # 쪽 그림 둘레
    HINT = "상자 누르기: 빼기·다시 넣기 · 빈 곳 끌기: 새 상자 · Delete: 선택한 상자 삭제"

    def __init__(self, master, app):
        super().__init__(master, app,
                         "1쪽에서 가릴 곳을 끌어 그리면 모든 쪽의 같은 위치가 가려집니다. 쪽마다 다른 곳은 '쪽별 편집'에서 고칩니다.\n"
                         "덮어 가리는 것이 아니라 그 자리의 글자·그림 자체를 삭제하므로 복구할 수 없습니다. 원본은 그대로 남습니다.")
        self.src = None
        self.doc = None          # 미리보기에 쓰는, 불러올 때 열어 둔 문서
        self.page_count = 0
        self.digest = None       # 불러올 때의 파일 내용 지문
        self.boxes = MaskBoxes()
        self.per_page = False
        self.index = 0           # 쪽별 편집에서 보고 있는 쪽 (0부터)
        self.selected = None     # 마지막으로 누르거나 만든 상자
        self.view = None         # 화면에 그림이 놓인 위치와 크기: (x, y, 가로, 세로)
        self.tk_img = None       # 화면에 표시 중인 그림 (파이썬이 지워버리지 않게 붙들어 두기)
        self.drag_start = None
        self.drag_id = None
        self._images = {}        # 쪽 번호 -> 미리보기 원본 그림 (최근에 본 것만)
        self._redraw_job = None
        self.solid = tk.BooleanVar(self, False)

        # 아래쪽 버튼 (먼저 배치해 두어야 창이 작아져도 가려지지 않음)
        bottom = ctk.CTkFrame(self)
        bottom.pack(side="bottom", fill="x", padx=16, pady=(8, 14))
        self.btn_run = theme.PrimaryButton(bottom, text="비식별화하여 저장", width=200, command=self.run)
        self.btn_run.pack(side="right")
        ctk.CTkButton(bottom, text="마지막 영역 취소", width=130, height=theme.BUTTON_H,
                      command=self.undo_rect).pack(side="left")
        self.clear_button = ctk.CTkButton(bottom, text="영역 모두 지우기", width=150, height=theme.BUTTON_H,
                                          command=self.clear_rects)
        self.clear_button.pack(side="left", padx=6)

        status = ctk.CTkFrame(self)
        status.pack(side="bottom", fill="x", padx=16, pady=(4, 0))
        ctk.CTkLabel(status, text=self.HINT, text_color=theme.SUB, anchor="w",
                     font=theme.font(12)).pack(side="left")
        self.info = ctk.CTkLabel(status, text="", anchor="e", font=theme.font(12))
        self.info.pack(side="right")

        form = theme.FormTable(self)
        form.pack(fill="x", padx=16)
        cell = form.row("PDF 파일")
        ctk.CTkButton(cell, text="PDF 파일 선택", width=130, height=theme.BUTTON_H,
                      command=self.load).pack(side="left")
        self.name = ctk.CTkLabel(cell, text="선택된 파일 없음", text_color=theme.SUB, justify="left", anchor="w")
        self.name.pack(side="left", padx=10)

        cell = form.row("가릴 범위")
        ctk.CTkCheckBox(cell, text="결과처럼 보기", variable=self.solid, width=110, height=theme.BUTTON_H,
                        command=self._show_preview, **theme.CHECK).pack(side="right")
        self.mode_var = tk.StringVar(self, self.MODES[0])
        self.mode_radios = [
            ctk.CTkRadioButton(cell, text=mode, variable=self.mode_var, value=mode, width=110,
                               height=theme.BUTTON_H, command=lambda: self.set_mode(
                                   self.mode_var.get() == self.MODES[1]), **theme.RADIO)
            for mode in self.MODES]
        for radio in self.mode_radios:
            radio.pack(side="left")
        # 쪽 이동 도구는 쪽별 편집에서만 보입니다.
        self.nav = ctk.CTkFrame(cell)
        small = dict(width=60, height=theme.BUTTON_H)
        self.prev_button = ctk.CTkButton(self.nav, text="이전", command=lambda: self.go(self.index - 1), **small)
        self.prev_button.pack(side="left", padx=(0, 6))
        self.page_entry = ctk.CTkEntry(self.nav, justify="center", **small)
        self.page_entry.pack(side="left")
        self.page_entry.bind("<Return>", lambda e: self.jump())
        self.total_label = ctk.CTkLabel(self.nav, text="/ 0쪽")
        self.total_label.pack(side="left", padx=6)
        self.next_button = ctk.CTkButton(self.nav, text="다음", command=lambda: self.go(self.index + 1), **small)
        self.next_button.pack(side="left")

        box = tk.Frame(self)
        theme.paint(box, bg=theme.LINE)
        box.pack(fill="both", expand=True, padx=16, pady=(8, 0))
        # 캔버스가 요청하는 높이를 작게 두어야 창이 작을 때 아래쪽 버튼이 밀려나지 않습니다.
        self.cv = tk.Canvas(box, highlightthickness=0, cursor="crosshair", height=100)
        theme.paint(self.cv, bg=self.CANVAS_BG)
        self.cv.pack(fill="both", expand=True, padx=1, pady=1)
        ctk.AppearanceModeTracker.add(self._retheme, self)
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Configure>", self._on_canvas_resize)

        # 키는 창 전체에서 받되, 이 화면이 보일 때만 동작합니다.
        self.winfo_toplevel().bind("<Delete>", self._on_delete_key, add="+")
        self.bind_key("<Prior>", lambda: self.go(self.index - 1))
        self.bind_key("<Next>", lambda: self.go(self.index + 1))

        self._update_controls()
        self._show_preview()
        self.enable_drop()

    # ───────── 파일 불러오기 ─────────
    def load(self, p=None):
        p = p or self.pick_pdf()
        if not p:
            return
        doc = None
        try:
            with open(p, "rb") as f:
                data = f.read()
            doc = open_pdf(p, data)
            if doc.page_count == 0:
                raise ValueError("페이지가 없는 PDF입니다.")
            img = self._render(doc[0])
            pages = doc.page_count
            digest = hashlib.sha256(data).hexdigest()
        except Exception as e:
            if doc is not None:
                doc.close()
            return messagebox.showerror("오류", f"PDF를 열지 못했습니다.\n{e}")
        self._close_doc()
        self.doc = doc
        self.src = p
        self.digest = digest
        self.page_count = pages
        self.boxes = MaskBoxes()
        self.index = 0
        self._images = {0: img}
        self.solid.set(False)
        self.name.configure(text=clip_name(f"{os.path.basename(p)}  (총 {pages}쪽)"), text_color=theme.TEXT)
        self.set_mode(False)

    def _close_doc(self):
        if self.doc is not None:
            self.doc.close()
            self.doc = None

    def _retheme(self, _mode=None):
        """화면 밝기가 바뀌면 캔버스의 글자·테두리를 다시 그립니다."""
        if self._redraw_job:
            self.after_cancel(self._redraw_job)
        self._redraw_job = self.after(1, self._show_preview)

    def destroy(self):
        ctk.AppearanceModeTracker.remove(self._retheme)
        if self._redraw_job:
            self.after_cancel(self._redraw_job)
            self._redraw_job = None
        self._close_doc()
        super().destroy()

    # ───────── 쪽과 모드 ─────────
    @property
    def target(self):
        """상자를 고치는 대상: 쪽별 편집이면 보고 있는 쪽, 공통이면 None."""
        return self.index if self.per_page else None

    def set_mode(self, per_page):
        self.per_page = per_page
        self._reset_pointer()
        self._update_controls()
        self._show_preview()

    def go(self, index):
        if not (self.per_page and 0 <= index < self.page_count):
            return
        self.index = index
        self._reset_pointer()
        self._update_controls()
        self._show_preview()

    def jump(self):
        """쪽 번호 칸에 적은 쪽으로 이동합니다. 범위를 벗어나면 처음이나 끝 쪽으로 갑니다."""
        try:
            number = int(self.page_entry.get().strip())
        except ValueError:
            number = None
        if number is not None:
            self.go(min(max(number, 1), self.page_count) - 1)
        self._update_controls()          # 잘못 적은 값은 현재 쪽 번호로 되돌림
        self.cv.focus_set()

    def _reset_pointer(self):
        """끌던 상자와 선택을 버립니다. (다른 쪽에 상자가 생기지 않도록)"""
        self.drag_start = None
        if self.drag_id:
            self.cv.delete(self.drag_id)
            self.drag_id = None
        self.selected = None

    def _update_controls(self):
        loaded = self.src is not None
        moving = "normal" if loaded and self.per_page else "disabled"
        for radio in self.mode_radios:
            radio.configure(state="normal" if loaded else "disabled")
        self.mode_var.set(self.MODES[1 if self.per_page else 0])
        self.prev_button.configure(state=moving)
        self.next_button.configure(state=moving)
        self.page_entry.configure(state="normal")
        self.page_entry.delete(0, "end")
        if loaded:
            self.page_entry.insert(0, str(self.index + 1 if self.per_page else 1))
        self.page_entry.configure(state=moving)
        self.total_label.configure(text=f"/ {self.page_count}쪽")
        if self.per_page:
            self.nav.pack(side="left", padx=(20, 0))
        else:
            self.nav.pack_forget()
        self.clear_button.configure(text="이 쪽 수정 되돌리기" if self.per_page else "영역 모두 지우기")

    def _update_info(self, notice=None):
        if notice:
            return self.info.configure(text=notice, text_color=theme.ERROR)
        if self.src and self.solid.get() and not self.per_page and 0 in self.boxes.edited_pages():
            # 공통 화면은 공통 상자만 보여 주므로 1쪽의 저장 결과와 다를 수 있습니다.
            return self.info.configure(text="1쪽의 실제 결과는 '쪽별 편집'에서 확인", text_color=theme.ERROR)
        text = ""
        if self.src:
            text = f"공통 {len(self.boxes.common)}개"
            edited = [n + 1 for n in self.boxes.edited_pages()]
            if edited:
                pages = format_pages(edited, limit=6)
                text += f" · 쪽별 수정: {pages}" + ("" if pages.endswith("외") else "쪽")
        self.info.configure(text=text, text_color=theme.SUB)

    # ───────── 화면 그리기 ─────────
    def _render(self, page):
        # page.rect 는 회전까지 반영된 '눈에 보이는' 쪽 크기라서 미리보기와 정확히 맞습니다.
        zoom = min(self.PREVIEW_DPI / 72.0, self.PREVIEW_MAX_SIDE / max(page.rect.width, page.rect.height))
        return render_page(page, zoom)

    def _page_image(self, index):
        img = self._images.pop(index, None)
        if img is None:
            if not os.path.exists(self.src):     # 옮기거나 지운 파일은 보여 주지 않습니다.
                raise FileNotFoundError(self.src)
            img = self._render(self.doc[index])
        self._images[index] = img            # 가장 최근에 본 것을 뒤로
        while len(self._images) > self.CACHE_PAGES:
            del self._images[next(iter(self._images))]
        return img

    def _on_canvas_resize(self, event):
        # 창 크기를 줄였다 늘렸다 할 때 계속 다시 그리지 않도록 잠깐 기다렸다가 한 번만 그립니다.
        if self._redraw_job:
            self.after_cancel(self._redraw_job)
        self._redraw_job = self.after(80, self._show_preview)

    def _show_preview(self):
        self._redraw_job = None
        self.cv.delete("all")
        self.drag_id = None
        self.view = None
        self._update_info()
        cw, ch = self.cv.winfo_width(), self.cv.winfo_height()
        if cw < 20 or ch < 20:
            return
        if self.src is None:
            self.cv.create_text(cw // 2, ch // 2, fill=theme.pick(theme.SUB), font=(FONT, 13),
                                text="PDF 파일을 선택하거나 이 창 위로 끌어다 놓으세요.\n첫 쪽이 여기에 나타납니다.")
            return
        try:
            img = self._page_image(self.index if self.per_page else 0)
        except Exception:
            # 보이지 않는 쪽에는 상자를 그리지 못하게 view 를 비워 둡니다.
            self.cv.create_text(cw // 2, ch // 2, fill=theme.pick(theme.SUB), font=(FONT, 13),
                                text="쪽 그림을 만들지 못했습니다.")
            return
        w, h = img.size
        s = min(cw / w, ch / h)
        iw, ih = max(1, int(w * s)), max(1, int(h * s))
        ox, oy = (cw - iw) // 2, (ch - ih) // 2
        self.view = (ox, oy, iw, ih)
        self.tk_img = ImageTk.PhotoImage(img.resize((iw, ih), Image.LANCZOS))
        self.cv.create_image(ox, oy, anchor="nw", image=self.tk_img)
        self.cv.create_rectangle(ox, oy, ox + iw, oy + ih, outline=theme.pick(theme.LINE))
        self._draw_boxes()

    def _draw_boxes(self):
        ox, oy, iw, ih = self.view
        solid = self.solid.get()
        for box in self.boxes.boxes_on(self.target):
            a, b, c, d = box.rect
            x0, y0, x1, y1 = ox + a * iw, oy + b * ih, ox + c * iw, oy + d * ih
            on = self.boxes.is_on(box, self.target)
            color = "#667085" if not on else "#D92D20" if box.page is None else "#175CD3"
            style = dict(outline=color, width=4 if box is self.selected else 2)
            if not on:
                style.update(fill="", dash=(4, 3))
            else:
                style.update(fill="black", stipple="" if solid else "gray50")
            self.cv.create_rectangle(x0, y0, x1, y1, tags="box", **style)
            if box.page is None and not solid:
                self.cv.create_text(x0 + 4, y0 + 2, text=str(self.boxes.common.index(box) + 1),
                                    anchor="nw", fill=color, font=(FONT, 11, "bold"))

    # ───────── 마우스: 누르기와 끌기 ─────────
    def _clamp(self, x, y):
        """마우스 위치를 미리보기 그림 안쪽으로 제한합니다."""
        ox, oy, iw, ih = self.view
        return min(max(x, ox), ox + iw), min(max(y, oy), oy + ih)

    def _moved(self, event):
        x0, y0 = self.drag_start
        return max(abs(event.x - x0), abs(event.y - y0)) > self.CLICK_PX

    def _press(self, event):
        self.cv.focus_set()      # 쪽 번호 칸에 있던 초점을 가져와 Delete 키가 듣게 함
        if not self.view:
            return
        self.drag_start = (event.x, event.y)
        if self.drag_id:
            self.cv.delete(self.drag_id)
            self.drag_id = None

    def _motion(self, event):
        if not self.drag_start or not self.view or not (self.drag_id or self._moved(event)):
            return
        x0, y0 = self._clamp(*self.drag_start)
        x, y = self._clamp(event.x, event.y)
        if self.drag_id:
            self.cv.coords(self.drag_id, x0, y0, x, y)
        else:
            self.drag_id = self.cv.create_rectangle(x0, y0, x, y, outline="#175CD3",
                                                    width=2, dash=(4, 2))

    def _release(self, event):
        if not self.drag_start or not self.view:
            return
        click = not self._moved(event)
        start, self.drag_start = self.drag_start, None
        if self.drag_id:
            self.cv.delete(self.drag_id)
            self.drag_id = None
        ox, oy, iw, ih = self.view
        if click:
            # 그림 밖을 누른 것은 비율이 0~1 밖이라 어떤 상자에도 닿지 않습니다.
            self.selected = self.boxes.hit((event.x - ox) / iw, (event.y - oy) / ih, self.target)
            if self.selected is not None:
                self.boxes.toggle(self.selected, self.target)
        else:
            x0, y0 = self._clamp(*start)
            x, y = self._clamp(event.x, event.y)
            if abs(x - x0) < self.MIN_DRAG_PX or abs(y - y0) < self.MIN_DRAG_PX:
                return  # 너무 작게 끌었으면 무시
            a, c = sorted(((x0 - ox) / iw, (x - ox) / iw))
            b, d = sorted(((y0 - oy) / ih, (y - oy) / ih))
            self.selected = self.boxes.add((a, b, c, d), self.target)
        self._show_preview()

    # ───────── 키와 지우기 ─────────
    def _on_delete_key(self, event):
        if self.keys_apply():
            self.delete_selected()

    def delete_selected(self):
        box = self.selected
        if box is None:
            return
        if self.per_page and box.page is None:
            return self._update_info("공통 상자는 '모든 쪽 공통'에서 삭제합니다. 여기서는 눌러서 끌 수 있습니다.")
        self.boxes.delete(box)
        self.selected = None
        self._show_preview()

    def undo_rect(self):
        box = self.boxes.undo_last(self.target)
        if box is None:
            return
        if self.selected is box:
            self.selected = None
        self._show_preview()

    def clear_rects(self):
        if self.per_page:
            self.boxes.reset_page(self.index)
        else:
            if self.boxes.edited_pages() and not messagebox.askyesno("확인", "쪽별 수정까지 모두 지울까요?"):
                return
            self.boxes.clear()
        self.selected = None
        self._show_preview()

    # ───────── 비식별화 저장 ─────────
    def run(self):
        if not self.src:
            return messagebox.showinfo("안내", "먼저 PDF 파일을 선택해 주세요.")
        boxes, pages = self.boxes, self.page_count
        if not any(boxes.active_rects(i) for i in range(pages)):
            return messagebox.showinfo("안내", "가릴 영역이 없습니다.\n미리보기 위에서 마우스를 끌어 영역을 먼저 지정해 주세요.")
        out = ask_save_pdf(os.path.splitext(os.path.basename(self.src))[0] + "_비식별화.pdf", [self.src])
        if not out:
            return
        src, boxes = self.src, copy.deepcopy(boxes)    # 저장 중에 화면에서 바꿔도 영향이 없게 복사
        digest = self.digest

        def work():
            return mask_pdf(src, out, boxes, self.app, pages, digest)

        def done(result, err):
            if err:
                return messagebox.showerror("오류", str(err))
            total, unmasked = result
            msg = (f"{total}쪽 중 {total - len(unmasked)}쪽에 비식별화를 적용했습니다.\n"
                   "가려진 부분의 내용은 파일에서 삭제되었습니다.")
            if unmasked:
                msg += f"\n\n가린 곳이 없는 쪽: {format_pages(unmasked)}"
            messagebox.showinfo("완료", msg)

        self.app.run_bg(work, done, "비식별화 중...")
