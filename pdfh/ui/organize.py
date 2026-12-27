"""합치기 · 분리하기 · 회전하기 화면.

쪽마다 위젯을 만들지 않고, 캔버스 하나에 칸을 도형으로 직접 그립니다. 미리보기 그림은 ThumbWorker 가
뒤에서 만들고, 화면은 30ms마다 결과를 가져옵니다. 쪽 순서·선택·회전 상태는 PageList 가 가집니다."""
import os
import time
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox

import customtkinter as ctk
from PIL import Image, ImageTk

from pdfh import compose
from pdfh.common import FILE_COLORS, FONT
from pdfh.pagelist import PageList
from pdfh.thumbs import THUMB_BOX, FileError, FileInfo, ThumbWorker, fit_size, rotate_image
from pdfh.ui import theme
from pdfh.ui.widgets import BasePage, FileList, ask_save_pdf

POLL_MS = 30
IMAGE_BUDGET_SEC = 0.03       # 그림을 올리는 데 한 번에 쓰는 시간. 남으면 다음 차례에 이어서.
DRAG_PX = 8                   # 이만큼 움직여야 끌기로 봅니다.
EDGE_PX = 30                  # 끌 때 위아래 이 안에 들어가면 자동 스크롤


class Cell:
    """캔버스에 그려 둔 칸 하나. (x, y)는 칸 위쪽 가운데의 캔버스 좌표입니다."""

    def __init__(self, tag):
        self.tag = tag
        self.signature = None     # 모양이 달라졌는지 비교하는 값
        self.checked = False      # 지금 그려 둔 체크 상태
        self.x = self.y = 0
        self.width = self.height = 0
        self.picture = (0, 0, 0, 0)   # 그림 자리: (왼쪽, 위, 가로, 세로) — (x, y) 기준
        self.check = (0, 0)           # 체크 표시 가운데 — (x, y) 기준
        self.background = None
        self.image_id = None
        self.photo = None
        self.photo_key = None     # (크기, 회전, 선명한지)
        self.asked = None         # 선명한 그림을 부탁한 (크기, 회전)
        self.check_right = 0      # 누르면 체크되는 오른쪽 끝(번호 글자까지) — x 기준

    def contains(self, x, y):
        return abs(x - self.x) <= self.width / 2 and self.y <= y <= self.y + self.height


class OrganizePage(BasePage):
    DEFAULT_W = 150                                  # 100%일 때 그림 가로 크기 (처음 창 크기에서 한 줄에 3장)
    MIN_PCT, MAX_PCT, DEFAULT_PCT = 50, 200, 100    # 미리보기 비율(%) 조절 범위
    C_DRAG = ("#bbd7f2", "#2c4b6e")                  # 끌려가는 칸
    C_TARGET = ("#ffe7a3", "#6b5a1e")                # 놓을 칸
    C_BLANK = ("#e5e8ee", "#34383d")                 # 그림을 만들기 전 빈자리 색

    def __init__(self, master, app):
        super().__init__(master, app,
                         "여러 PDF를 목록에 담고, 페이지 미리보기에서 순서를 바꾸거나 지우거나 회전한 뒤 하나로 합치거나 일부만 저장·낱장 분리합니다.\n"
                         "PDF 파일을 끌어다 놓아도 목록에 추가됩니다.")
        self.plist = PageList()
        self.worker = ThumbWorker()
        self.page_counts = {}   # 파일 -> 전체 쪽 수 (읽은 파일만)
        self.dims = {}          # 파일 -> 쪽마다 작은 그림 크기
        self.small = {}         # (파일, 쪽) -> 회전하지 않은 작은 그림
        self.sharp = {}         # (파일, 쪽) -> 가장 최근의 선명한 그림 결과
        self.file_colors = {}   # 파일 -> 색깔 띠
        self.color_no = 0
        self.cells = {}         # PageItem -> Cell
        self._arrived = {}      # 파일 -> FileInfo (앞 파일을 기다리는 중)
        self._wanted = set()    # 먼저 만들어 달라고 한 쪽
        self._errors = []
        self._made = {}         # 파일 -> 만든 작은 그림 수
        self._status = None     # 상태 줄에 쓸 미리보기 진행 글
        self._status_mine = False
        self.thumb_w = self.DEFAULT_W
        self.thumb_pct = self.DEFAULT_PCT
        self.cols = 4
        self.content_h = 0
        self.row_h = 0
        self.drag = None
        self._relayout_job = None
        self._size_job = None
        self._img_job = None
        self._tag_no = 0
        self._fonts = {}        # (크기, 굵기) -> 캔버스 글꼴
        self._theme_job = None
        self._build()
        self.update_info()
        self.enable_drop()
        self._poll_job = self.after(POLL_MS, self._poll)
        ctk.AppearanceModeTracker.add(self._retheme, self)

    def _build(self):
        # 아래쪽 (먼저 배치해 두어야 창이 작아져도 가려지지 않음)
        bottom = ctk.CTkFrame(self)
        bottom.pack(side="bottom", fill="x", padx=16, pady=(8, 12))
        self.btn_run = theme.PrimaryButton(bottom, text="전체 페이지를 하나의 PDF로 저장", width=210,
                                           command=lambda: self.save_pages(False))
        self.btn_run.pack(side="right")
        ctk.CTkButton(bottom, text="선택한 페이지만 하나의 PDF로 저장", width=200, height=theme.PRIMARY_H,
                      command=lambda: self.save_pages(True)).pack(side="right", padx=6)
        ctk.CTkButton(bottom, text="선택한 페이지 낱장 분리", width=150, height=theme.PRIMARY_H,
                      command=self.split_checked).pack(side="right")
        # 쪽 번호 옵션 (기본값: 체크 해제 = 번호 없음)
        self.num_var = tk.BooleanVar(self, False)
        opt = ctk.CTkFrame(bottom)
        opt.pack(side="left")
        ctk.CTkCheckBox(opt, text="쪽 번호 넣기", variable=self.num_var, height=20,
                        **theme.CHECK).pack(anchor="w")
        ctk.CTkLabel(opt, text="아래쪽 가운데에 '1/전체쪽수' 형태로 표시\n낱장 분리 시에는 미리보기 순서 번호",
                     font=theme.font(12), text_color=theme.SUB, justify="left", height=34).pack(anchor="w")

        body = ctk.CTkFrame(self)
        body.pack(fill="both", expand=True, padx=16)

        # ── 왼쪽: 파일 목록 (접으면 좁은 '펼치기' 띠만 남아 미리보기가 넓어짐) ──
        left = ctk.CTkFrame(body, width=270)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        self.files_panel = left
        self.fl = FileList(left, [("PDF 파일", "*.pdf")], exts={".pdf"}, unique=True,
                           on_change=self.on_files_changed, delete_needs_focus=True,
                           title="PDF 파일 목록", two_rows=True)
        self.fl.pack(fill="both", expand=True)
        ctk.CTkButton(self.fl.head, text="접기", width=50, height=22, font=theme.font(12), bg_color=theme.HEAD_BG,
                      command=lambda: self.set_files_visible(False)).pack(side="right", padx=4)
        # 접었을 때 대신 보이는 띠 (지금은 배치하지 않고 만들어만 둠)
        self.show_button = ctk.CTkButton(body, text="파\n일\n\n목\n록", width=30,
                                         command=lambda: self.set_files_visible(True))

        # ── 오른쪽: 페이지 미리보기 ──
        right, head, inner = theme.section(body, "페이지 미리보기")
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.preview_panel = right
        self.info = ctk.CTkLabel(head, text="", anchor="e", font=theme.font(12), text_color=theme.SUB,
                                 fg_color=theme.HEAD_BG, bg_color=theme.HEAD_BG)
        self.info.pack(side="right", padx=8)

        def row(label, pady):
            frame = ctk.CTkFrame(inner)
            frame.pack(fill="x", padx=8, pady=pady)
            if label:
                ctk.CTkLabel(frame, text=label, width=66, anchor="w",
                             font=theme.font(12), text_color=theme.SUB).pack(side="left")
            return frame

        def button(frame, text, width, command, **pack):
            ctk.CTkButton(frame, text=text, width=width, height=theme.BUTTON_H,
                          command=command).pack(**{"side": "left", "padx": (0, 4), **pack})

        r1 = row("쪽 선택", (6, 0))
        button(r1, "순서·삭제·회전 초기화", 130, self.ask_reset, side="right", padx=0)
        self.entry = ctk.CTkEntry(r1, width=104, height=theme.BUTTON_H, placeholder_text="예: 1-3,5,8")
        self.entry.pack(side="left", padx=(0, 4))
        button(r1, "범위 선택", 66, self.apply_range)
        button(r1, "전체 선택", 66, lambda: self.set_all(True))
        button(r1, "전체 해제", 66, lambda: self.set_all(False))

        r2 = row("선택한 쪽", (4, 0))
        button(r2, "앞으로", 52, lambda: self.move_checked(-1))
        button(r2, "뒤로", 46, lambda: self.move_checked(1))
        button(r2, "왼쪽 90°", 68, lambda: self.rotate_checked(-90))
        button(r2, "오른쪽 90°", 76, lambda: self.rotate_checked(90))
        button(r2, "180° 회전", 68, lambda: self.rotate_checked(180))
        button(r2, "선택 삭제", 66, self.delete_checked)

        r3 = row(None, (4, 6))
        ctk.CTkLabel(r3, text="미리보기 크기", font=theme.font(12),
                     text_color=theme.SUB).pack(side="left")
        small = dict(font=theme.font(12), text_color=theme.SUB)
        ctk.CTkLabel(r3, text="작게", **small).pack(side="left", padx=(8, 2))
        self.size_slider = ctk.CTkSlider(r3, from_=self.MIN_PCT, to=self.MAX_PCT, width=100,
                                         number_of_steps=self.MAX_PCT - self.MIN_PCT,
                                         command=lambda v: self.set_thumb_percent(int(round(v))))
        self.size_slider.set(self.DEFAULT_PCT)
        self.size_slider.pack(side="left")
        ctk.CTkLabel(r3, text="크게", **small).pack(side="left", padx=(2, 6))
        # 비율을 숫자로 직접 입력 (Enter 를 누르거나 다른 입력칸으로 옮기면 적용)
        self.size_entry = ctk.CTkEntry(r3, width=44, height=theme.BUTTON_H, justify="right")
        self.size_entry.pack(side="left")
        self.size_entry.insert(0, str(self.DEFAULT_PCT))
        for key in ("<Return>", "<KP_Enter>", "<FocusOut>"):
            self.size_entry.bind(key, self.apply_size_entry)
        ctk.CTkLabel(r3, text="%", **small).pack(side="left", padx=(3, 0))
        ctk.CTkLabel(r3, text="끌어서 순서 변경, 체크한 쪽은 함께 이동·회전", **small).pack(side="right")

        theme.line(inner).pack(fill="x")
        view = ctk.CTkFrame(inner)
        view.pack(fill="both", expand=True)
        self.cv = tk.Canvas(view, bd=0, highlightthickness=0, yscrollincrement=1, width=100, height=100)
        theme.paint(self.cv, bg=theme.BG)
        scrollbar = ctk.CTkScrollbar(view, command=self.cv.yview, height=100)

        def on_scroll(first, last):
            scrollbar.set(first, last)
            self._schedule_images()  # 새로 보이게 된 쪽의 그림을 올림

        self.cv.configure(yscrollcommand=on_scroll)
        scrollbar.pack(side="right", fill="y", padx=(0, 2), pady=4)
        self.cv.pack(side="left", fill="both", expand=True, padx=(6, 2), pady=4)
        self.cv.bind("<Configure>", self._on_resize)
        self.cv.bind("<MouseWheel>", self._on_wheel)
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)

    def destroy(self):
        ctk.AppearanceModeTracker.remove(self._retheme)
        for job in (self._poll_job, self._relayout_job, self._size_job, self._img_job, self._theme_job):
            if job:
                self.after_cancel(job)
        self._poll_job = self._relayout_job = self._size_job = self._img_job = self._theme_job = None
        self.worker.close()
        super().destroy()

    # ───────── 끌어다 놓기 / 파일 목록 변화 ─────────
    def handle_drop(self, paths):
        added, skipped = self.fl.add_paths(paths)
        if skipped:
            messagebox.showinfo("안내", f"{added}개를 추가했습니다.\n"
                                        f"PDF가 아니거나 이미 추가된 파일, 폴더 {skipped}개는 건너뛰었습니다.")

    def on_files_changed(self, kind, old):
        """파일 목록이 바뀔 때마다 FileList 가 부릅니다. (kind: add / remove / clear / reorder)"""
        if kind == "add":
            for path in self.fl.paths:
                if path not in old:
                    self.worker.add_file(path)
            self._status_mine = True
            self._show_status("미리보기 만드는 중...")
            self.update_info()
        elif kind in ("remove", "clear"):
            self.drop_files(set(old) - set(self.fl.paths))
        elif kind == "reorder":
            if self.plist.is_edited(old, self.page_counts):
                ok = messagebox.askokcancel(
                    "페이지 순서 초기화 안내",
                    "파일 목록의 순서를 바꾸면, 미리보기에서 직접 조정한 페이지 순서와\n"
                    "지우거나 회전해 둔 내용이 모두 초기화됩니다. (페이지가 목록 순서대로 다시 배열됩니다.)\n\n"
                    "계속할까요?")
                if not ok:
                    return False  # 목록 순서를 원래대로 되돌림
            self.reset_pages()
        return True

    def drop_files(self, removed):
        """목록에서 빠진 파일의 남은 작업을 취소하고 칸을 지웁니다."""
        if not removed:
            return
        for path in removed:
            self.worker.cancel_file(path)
            for table in (self.page_counts, self.dims, self.file_colors, self._arrived, self._made):
                table.pop(path, None)
            for table in (self.small, self.sharp):
                for key in [k for k in table if k[0] == path]:
                    del table[key]
            self._wanted = {k for k in self._wanted if k[0] != path}
        self.plist.remove_files(removed)
        self._apply_arrived()
        self.relayout()

    # ───────── 일꾼이 만든 결과 받기 ─────────
    def _waiting(self):
        """아직 쪽수를 읽지 못한 파일들."""
        return [p for p in self.fl.paths if p not in self.page_counts]

    def loading(self):
        return bool(self._waiting()) or self.worker.pending() > 0

    def _poll(self):
        self._poll_job = self.after(POLL_MS, self._poll)   # 아래에서 오류가 나도 계속 돌도록 먼저 예약
        failed, pictures = set(), False
        for result in self.worker.poll():
            if result.path not in self.fl.paths or result.path in failed:
                continue
            if isinstance(result, FileInfo):
                self._arrived[result.path] = result
            elif isinstance(result, FileError):
                failed.add(result.path)
                self._errors.append(f"{os.path.basename(result.path)} ({result.message})")
            elif result.sharp:
                self.sharp[(result.path, result.no)] = result
                pictures = True
            else:
                self.small[(result.path, result.no)] = result.image
                done = self._made[result.path] = self._made.get(result.path, 0) + 1
                info = self._arrived.get(result.path)
                total = self.page_counts.get(result.path) or (info.count if info else done)
                self._status = f"미리보기 만드는 중...  {os.path.basename(result.path)}  {done}/{total}쪽"
                pictures = True
        if failed:
            self.fl.paths = [p for p in self.fl.paths if p not in failed]
            self.fl.refresh()
            self.drop_files(failed)
        if self._arrived and self._apply_arrived():
            self.relayout()
        if pictures:
            self._schedule_images()
        if self._status_mine:
            if self.loading():
                if self._status:
                    self._show_status(self._status)
            else:
                self._show_status("준비됨")
                self._status_mine, self._status = False, None
        if self._errors and not self._waiting():
            errors, self._errors = self._errors, []
            messagebox.showwarning("안내", "불러오지 못한 파일이 있습니다.\n\n" + "\n".join(errors))

    def _apply_arrived(self):
        """쪽수를 읽은 파일의 쪽을 목록 순서대로 붙입니다. 앞 파일이 아직이면 기다립니다."""
        changed = False
        for index, path in enumerate(self.fl.paths):
            if path in self.page_counts:
                continue
            info = self._arrived.pop(path, None)
            if info is None:
                break
            loaded = [p for p in self.fl.paths if p in self.page_counts]
            edited = self.plist.is_edited(loaded, self.page_counts)
            self.page_counts[path], self.dims[path] = info.count, info.dims
            self.file_colors[path] = FILE_COLORS[self.color_no % len(FILE_COLORS)]
            self.color_no += 1
            added = self.plist.append_file(path, info.count)
            if not edited:   # 손대지 않은 상태라면 목록에서의 자리에 넣습니다.
                later = set(self.fl.paths[index + 1:])
                rest = self.plist.items[:-len(added)]
                at = next((i for i, e in enumerate(rest) if e.path in later), len(rest))
                rest[at:at] = added
                self.plist.items = rest
            changed = True
        return changed

    def _show_status(self, text):
        if not self.app.jobs:      # 저장 같은 작업의 진행 표시를 덮지 않습니다.
            self.app.status.configure(text=text)

    # ───────── 칸 그리기와 배치 ─────────
    def _scaling(self):
        """윈도우 '디스플레이 배율'(125%, 150% 등). 배율이 없으면 1.0"""
        try:
            return float(self._get_widget_scaling())
        except Exception:
            return 1.0

    def _set_scaling(self, *args, **kwargs):
        """디스플레이 배율이 바뀌면(배율이 다른 모니터로 창을 옮김 등) CustomTkinter 가 부릅니다."""
        super()._set_scaling(*args, **kwargs)
        if self._size_job:
            self.after_cancel(self._size_job)
        self._size_job = self.after(60, self._apply_size)

    def _display_size(self, item):
        """지금 비율에서 그 쪽 그림이 화면에 차지할 크기(실제 픽셀)."""
        w, h = fit_size(*self.dims[item.path][item.no], item.rot)
        f = self.thumb_w / THUMB_BOX[0] * self._scaling()
        return max(1, int(w * f)), max(1, int(h * f))

    def _caption(self, index, item):
        """(번호, 설명). 예) ('3번', '회의 자료 2쪽 ↻90°') (회전한 쪽만 각도 표시)"""
        name = os.path.splitext(os.path.basename(item.path))[0]
        if len(name) > 10:
            name = name[:10] + "…"
        text = f"{name} {item.no + 1}쪽"
        return f"{index + 1}번", f"{text} ↻{item.rot}°" if item.rot else text

    def _font(self, size, weight="normal"):
        """캔버스에 쓰는 글꼴. size 는 실제 픽셀."""
        key = (size, weight)
        if key not in self._fonts:
            self._fonts[key] = tkfont.Font(self.cv, family=FONT, size=-size, weight=weight)
        return self._fonts[key]

    def _draw_cell(self, cell, item, caption, size):
        """칸을 (0, 0)을 위쪽 가운데로 해서 새로 그립니다."""
        cv, sc = self.cv, self._scaling()
        cv.delete(cell.tag)
        cell.image_id = cell.photo = cell.photo_key = cell.asked = None
        w, h = size
        width = int(max(w, 60 * sc) + 12 * sc)
        top = int(15 * sc)
        tags = ("cell", cell.tag)
        number, detail = caption
        bold, plain = self._font(round(12 * sc), "bold"), self._font(round(11 * sc))
        box, gap = 14 * sc, 5 * sc
        number_w, detail_w = bold.measure(number), plain.measure(detail)
        first_w = box + gap + number_w
        one_line = first_w + gap + detail_w <= width - 8 * sc
        total = first_w + gap + detail_w if one_line else first_w
        start = -total / 2
        check_y = int(top + h + 16 * sc)
        cv.create_text(start + box + gap, check_y, anchor="w", text=number, fill=theme.pick(theme.TEXT),
                       font=bold, tags=tags)
        if one_line:
            cv.create_text(start + first_w + gap, check_y, anchor="w", text=detail,
                           fill=theme.pick(theme.SUB), font=plain, tags=tags)
            height = int(check_y + 14 * sc)
        else:
            line = cv.create_text(0, check_y + 10 * sc, anchor="n", text=detail, justify="center",
                                  fill=theme.pick(theme.SUB), font=plain, width=width - 8 * sc, tags=tags)
            height = int(cv.bbox(line)[3] + 6 * sc)
        cell.background = cv.create_rectangle(-width / 2, 0, width / 2, height, tags=tags)
        cv.tag_lower(cell.background, tags[1])
        self._style_cell(cell, item.checked)
        cv.create_rectangle(-width / 2 + 6 * sc, 6 * sc, width / 2 - 6 * sc, 11 * sc, width=0,
                            fill=self.file_colors.get(item.path, "#8A94A6"), tags=tags)
        left = -(w // 2)
        cv.create_rectangle(left, top, left + w, top + h, width=0, fill=theme.pick(self.C_BLANK), tags=tags)
        cell.width, cell.height = width, height
        cell.picture = (left, top, w, h)
        cell.check = (int(start + box / 2), check_y)
        cell.check_right = int(start + first_w + 4 * sc)
        cell.x = cell.y = 0
        self._draw_check(cell, item.checked)

    def _style_cell(self, cell, checked):
        """칸의 바탕과 테두리. 체크한 칸은 강조색 2px."""
        self.cv.itemconfigure(cell.background, fill=theme.pick(theme.BG),
                              outline=theme.pick(theme.ACCENT if checked else theme.LINE),
                              width=max(2, round(2 * self._scaling())) if checked else 1)

    def _draw_check(self, cell, checked):
        cv, sc = self.cv, self._scaling()
        mark = cell.tag + "mark"
        cv.delete(mark)
        x, y = cell.x + cell.check[0], cell.y + cell.check[1]
        r, tags = 7 * sc, ("cell", cell.tag, mark)
        cv.create_rectangle(x - r, y - r, x + r, y + r, tags=tags, width=1,
                            fill=theme.pick(theme.ACCENT if checked else theme.BG),
                            outline=theme.pick(theme.ACCENT if checked else theme.CHECK_BORDER))
        if checked:
            cv.create_line(x - 4 * sc, y, x - 1 * sc, y + 3 * sc, x + 4 * sc, y - 3 * sc,
                           fill=theme.WHITE, width=max(2, round(2 * sc)), tags=tags)
        self._style_cell(cell, checked)
        cell.checked = checked

    def _slot(self):
        """한 칸이 차지하는 가로 폭 (가장 넓은 칸 + 좌우 여백)."""
        sc = self._scaling()
        widest = max((self._display_size(e)[0] for e in self.plist.items), default=0)
        return int(max(widest, 60 * sc) + 24 * sc)

    def _columns_for(self, slot):
        width = self.cv.winfo_width()
        if width < 100:
            return self.cols
        return max(1, int((width - 10 * self._scaling()) // slot))

    def relayout(self):
        """쪽 목록 순서대로 칸을 놓고 번호를 새로 매깁니다. 모양이 그대로인 칸은 옮기기만 합니다."""
        self._relayout_job = None
        with self.worker.hold():
            self._arrange()

    def _arrange(self):
        items = self.plist.items
        alive = set(items)
        for item in [e for e in self.cells if e not in alive]:
            self.cv.delete(self.cells.pop(item).tag)
        for index, item in enumerate(items):
            cell = self.cells.get(item)
            if cell is None:
                self._tag_no += 1
                cell = self.cells[item] = Cell(f"c{self._tag_no}")
            caption, size = self._caption(index, item), self._display_size(item)
            signature = (caption, size, item.rot, self.thumb_w, self._scaling())
            if cell.signature != signature:
                self._draw_cell(cell, item, caption, size)
                cell.signature = signature
            elif cell.checked != item.checked:
                self._draw_check(cell, item.checked)
        slot = self._slot()
        self.cols = self._columns_for(slot)
        pad = 6 * self._scaling()
        y = 0
        for first in range(0, len(items), self.cols):
            row = [self.cells[e] for e in items[first:first + self.cols]]
            row_h = int(max(c.height for c in row) + 2 * pad)
            for column, cell in enumerate(row):
                x, top = column * slot + slot // 2, y + (row_h - cell.height) // 2
                if (x, top) != (cell.x, cell.y):
                    self.cv.move(cell.tag, x - cell.x, top - cell.y)
                    cell.x, cell.y = x, top
            y += row_h
            self.row_h = row_h
        self.content_h = y
        self._update_scrollregion()
        self.update_info()

    def _update_scrollregion(self):
        """스크롤할 수 있는 범위를 내용 높이에 맞춥니다. (내용이 적으면 스크롤되지 않음)"""
        width, height = self.cv.winfo_width(), self.cv.winfo_height()
        self.cv.configure(scrollregion=(0, 0, width, max(self.content_h, height)))
        self._schedule_images()

    # ───────── 화면 밝기 ─────────
    def _retheme(self, _mode=None):
        """화면 밝기가 바뀌면 캔버스에 그린 칸을 다시 그립니다."""
        if self._theme_job is None:
            self._theme_job = self.after(1, self._redraw_all)

    def _redraw_all(self):
        self._theme_job = None
        for cell in self.cells.values():
            cell.signature = None
        self.relayout()

    # ───────── 그림 올리기 ─────────
    def _schedule_images(self, delay=15):
        if self._img_job is None:
            self._img_job = self.after(delay, self._refresh_images)

    def _refresh_images(self):
        """보이는 곳과 그 위아래 근처의 칸에만 그림을 올리고, 멀어진 칸의 그림은 내려놓습니다."""
        self._img_job = None
        with self.worker.hold():
            self._put_images()

    def _put_images(self):
        height = self.cv.winfo_height()
        top = self.cv.canvasy(0)
        lo, hi = top - height * 0.5, top + height * 1.5
        started, want, unfinished = time.perf_counter(), [], False
        for item in self.plist.items:
            cell = self.cells.get(item)
            if cell is None:
                continue
            key = (item.path, item.no)
            if not (cell.y + cell.height >= lo and cell.y <= hi):
                if cell.photo is not None:
                    self.cv.delete(cell.image_id)
                    cell.image_id = cell.photo = cell.photo_key = cell.asked = None
                    self.sharp.pop(key, None)
                continue
            small = self.small.get(key)
            if small is None:
                if key not in self._wanted:
                    self._wanted.add(key)
                    want.append(key)
                continue
            size = cell.picture[2:]
            sharp = self.sharp.get(key)
            if sharp and (sharp.size, sharp.rot) != (size, item.rot):
                sharp = None
            if sharp is None and size[0] > fit_size(*small.size, item.rot)[0] and cell.asked != (size, item.rot):
                cell.asked = (size, item.rot)      # 크게 볼 때는 원본에서 선명하게 다시 만듦
                self.worker.sharp(item.path, item.no, item.rot, size)
            photo_key = (size, item.rot, sharp is not None)
            if cell.photo_key == photo_key:
                continue
            if time.perf_counter() - started > IMAGE_BUDGET_SEC:
                unfinished = True
                continue
            image = sharp.image if sharp else rotate_image(small, item.rot).resize(size, Image.BILINEAR)
            cell.photo = ImageTk.PhotoImage(image, master=self.cv)
            if cell.image_id is None:
                cell.image_id = self.cv.create_image(cell.x + cell.picture[0], cell.y + cell.picture[1],
                                                     anchor="nw", image=cell.photo, tags=("cell", cell.tag))
            else:
                self.cv.itemconfigure(cell.image_id, image=cell.photo)
            cell.photo_key = photo_key
        if want:
            self.worker.want(want)
        if unfinished:
            self._schedule_images(1)

    # ───────── 화면 상태 조회 (시험에서도 씀) ─────────
    def columns(self):
        return self.cols

    def item_at(self, x, y):
        """캔버스 좌표 (x, y)에 있는 쪽. 없으면 None."""
        return next((e for e in self.plist.items if e in self.cells and self.cells[e].contains(x, y)), None)

    def center_of(self, item):
        cell = self.cells[item]
        return int(cell.x), int(cell.y + cell.height // 2)

    def checkbox_at(self, item):
        cell = self.cells[item]
        return int(cell.x + cell.check[0]), int(cell.y + cell.check[1])

    def has_picture(self, item):
        return self.cells[item].photo is not None

    def picture_size(self, item):
        return self.cells[item].picture[2:]

    def is_sharp(self, item):
        cell = self.cells[item]
        return cell.photo_key == (cell.picture[2:], item.rot, True)

    # ───────── 크기 조절 / 스크롤 ─────────
    def _on_resize(self, event):
        if event.width < 100:
            return
        # 창 크기가 바뀔 때마다 잠깐 기다렸다가(연속 호출 방지) 다시 배치합니다.
        if self._relayout_job:
            self.after_cancel(self._relayout_job)
        self._relayout_job = self.after(150, self._refit)

    def _refit(self):
        """칸 수가 달라지면 다시 배치하고, 아니면 스크롤 범위만 맞춥니다."""
        self._relayout_job = None
        if self.plist.items and self._columns_for(self._slot()) != self.cols:
            self.relayout()
        else:
            self._update_scrollregion()

    def _on_wheel(self, event):
        if not self.plist.items or self.content_h <= self.cv.winfo_height():
            return
        step = max(20 * self._scaling(), self.row_h / 8)  # 크게 볼수록 한 번에 더 많이 이동
        self.cv.yview_scroll(int(-event.delta / 120 * step), "units")

    def apply_size_entry(self, event=None):
        """입력칸에 적은 비율을 적용합니다. 범위를 벗어나면 가장 가까운 값으로, 숫자가 아니면 원래 값으로."""
        try:
            pct = int(self.size_entry.get().replace("%", "").strip())
        except ValueError:
            pct = self.thumb_pct
        pct = min(max(pct, self.MIN_PCT), self.MAX_PCT)
        self.size_slider.set(pct)
        if pct != self.thumb_pct:
            self.set_thumb_percent(pct)
        else:
            self._show_percent()

    def _show_percent(self):
        self.size_entry.delete(0, "end")
        self.size_entry.insert(0, str(self.thumb_pct))

    def set_thumb_percent(self, pct):
        """미리보기 비율을 바꿉니다. 너무 자주 다시 그리지 않도록 잠깐 기다렸다가 적용합니다."""
        self.thumb_pct = pct
        self.thumb_w = int(self.DEFAULT_W * pct / 100)
        self.size_slider.set(pct)
        self._show_percent()
        if self._size_job:
            self.after_cancel(self._size_job)
        self._size_job = self.after(60, self._apply_size)

    def _apply_size(self):
        self._size_job = None
        self.relayout()

    def set_files_visible(self, visible):
        """파일 목록을 펼치거나 접습니다. 미리보기 칸 수는 넓어진 폭에 맞춰 다시 계산됩니다."""
        show, hide = ((self.files_panel, self.show_button) if visible
                      else (self.show_button, self.files_panel))
        hide.pack_forget()
        show.pack(side="left", fill="y", before=self.preview_panel)

    def update_info(self):
        self.info.configure(text=f"파일 {len(self.fl.paths)}개  ·  전체 {len(self.plist.items)}쪽  ·  "
                                 f"선택 {len(self.plist.checked())}쪽")

    # ───────── 초기화 / 선택 / 이동 / 삭제 / 회전 ─────────
    def reset_pages(self):
        """파일 목록 순서대로 모든 쪽을 처음 상태(회전 없음)로 다시 배열합니다."""
        self.plist.reset(self.fl.paths, self.page_counts)
        self._apply_arrived()
        self.relayout()

    def ask_reset(self):
        if not self.plist.items and not self.fl.paths:
            return
        if not self.plist.is_edited(self.fl.paths, self.page_counts):
            return messagebox.showinfo("안내", "이미 처음 상태입니다.")
        if messagebox.askokcancel("초기화", "페이지 순서와 삭제·회전한 내용을 모두 처음 상태로 되돌립니다.\n계속할까요?"):
            self.reset_pages()

    def set_all(self, flag):
        self.plist.set_all(flag)
        self.relayout()

    def apply_range(self):
        if not self.plist.items:
            return
        try:
            self.plist.select_range(self.entry.get())
        except ValueError as e:
            msg = str(e)
            if "페이지 범위" not in msg:
                msg = "숫자와 - , 만 사용해 주세요. (예: 1-3,5,8)"
            return messagebox.showwarning("안내", f"범위를 확인해 주세요.\n(미리보기에 표시된 번호 기준입니다.)\n{msg}")
        self.relayout()

    def move_checked(self, step):
        """선택한 쪽을 한 칸씩 앞(-1) 또는 뒤(+1)로 옮깁니다."""
        if not self.plist.checked():
            return messagebox.showinfo("안내", "옮길 페이지를 체크해 주세요.")
        if self.plist.move_checked(step):
            self.relayout()

    def rotate_checked(self, delta):
        if not self.plist.rotate_checked(delta):
            return messagebox.showinfo("안내", "회전할 페이지를 체크해 주세요.\n"
                                               "(모두 돌리려면 '전체 선택'을 누르세요.)")
        self.relayout()

    def delete_checked(self):
        count = len(self.plist.checked())
        if not count:
            return messagebox.showinfo("안내", "삭제할 페이지를 체크해 주세요.")
        if not messagebox.askyesno("확인", f"선택한 {count}쪽을 미리보기에서 지웁니다.\n"
                                           "(원본 파일은 바뀌지 않으며, '순서·삭제·회전 초기화'로 되살릴 수 있습니다.)\n\n"
                                           "계속할까요?"):
            return
        self.plist.delete_checked()
        self.relayout()

    # ───────── 누르기와 끌기 (여러 쪽 함께 이동 가능) ─────────
    def _point(self, event):
        return self.cv.canvasx(event.x), self.cv.canvasy(event.y)

    def _item_under(self, event):
        """마우스 아래의 쪽. 미리보기 영역 바깥이면 None."""
        if not (0 <= event.x < self.cv.winfo_width() and 0 <= event.y < self.cv.winfo_height()):
            return None
        return self.item_at(*self._point(event))

    def _press(self, event):
        self.cv.focus_set()
        x, y = self._point(event)
        item = self.item_at(x, y)
        self.drag = None
        if item is None:
            return
        cell, sc = self.cells[item], self._scaling()
        cx, cy = cell.x + cell.check[0], cell.y + cell.check[1]
        if cx - 12 * sc <= x <= cell.x + cell.check_right and abs(y - cy) <= 12 * sc:   # 체크 표시와 번호
            item.checked = not item.checked
            self._draw_check(cell, item.checked)
            return self.update_info()
        self.drag = {"item": item, "group": self.plist.drag_group(item), "x": event.x, "y": event.y,
                     "moved": False, "target": None}

    def _paint(self, item, color):
        cell = self.cells.get(item)
        if cell:
            self.cv.itemconfigure(cell.background, fill=theme.pick(color))

    def _motion(self, event):
        d = self.drag
        if not d:
            return
        if not d["moved"]:
            if abs(event.x - d["x"]) + abs(event.y - d["y"]) < DRAG_PX:
                return  # 살짝 흔들린 것은 클릭으로 봄
            d["moved"] = True
        for item in d["group"]:      # 함께 끌려가는 칸은 파랗게
            self._paint(item, self.C_DRAG)
        target = self._item_under(event)
        if target is not None and target is not d["target"]:
            if d["target"] is not None and d["target"] not in d["group"]:
                self._paint(d["target"], theme.BG)
            d["target"] = target
        if d["target"] is not None and d["target"] not in d["group"]:    # 놓을 칸은 노랗게
            self._paint(d["target"], self.C_TARGET)
        step = int(20 * self._scaling())
        if event.y < EDGE_PX:
            self.cv.yview_scroll(-step, "units")
        elif event.y > self.cv.winfo_height() - EDGE_PX:
            self.cv.yview_scroll(step, "units")

    def _release(self, event):
        d, self.drag = self.drag, None
        if not d or not d["moved"]:
            return
        target = self._item_under(event) or d["target"]
        for item in self.plist.items:
            self._paint(item, theme.BG)
        present = set(self.plist.items)      # 끄는 사이에 파일이 빠졌을 수 있습니다.
        if target in present and d["item"] in present:
            group = [e for e in d["group"] if e in present]
            if self.plist.drop(group, d["item"], target):
                self.relayout()

    # ───────── 저장 ─────────
    def _still_reading(self):
        if not self._waiting():
            return False
        messagebox.showinfo("안내", "파일을 읽는 중입니다. 잠시 후 다시 눌러 주세요.")
        return True

    def save_pages(self, only_checked):
        if self._still_reading():
            return
        if not self.plist.items:
            return messagebox.showinfo("안내", "먼저 PDF 파일을 추가해 주세요.")
        refs = self.plist.refs(only_checked)
        if not refs:
            return messagebox.showinfo("안내", "저장할 페이지를 체크해 주세요.")
        files = list(dict.fromkeys(r.path for r in refs))
        if len(files) == 1:
            stem = os.path.splitext(os.path.basename(files[0]))[0]
            initial = f"{stem}_추출.pdf" if only_checked else f"{stem}_편집.pdf"
        else:
            initial = "추출문서.pdf" if only_checked else "합친문서.pdf"
        out = ask_save_pdf(initial, files)
        if not out:
            return
        numbering = self.num_var.get()  # 별도 스레드에서 화면 값을 읽지 않도록 미리 가져옴
        self.app.run_bg(lambda: compose.build_pdf(refs, out, numbering, self.app),
                        lambda n, e: messagebox.showerror("오류", str(e)) if e
                        else messagebox.showinfo("완료", f"{n}쪽을 하나의 PDF로 저장했습니다."),
                        "PDF를 만드는 중...")

    def split_checked(self):
        if self._still_reading():
            return
        if not self.plist.items:
            return messagebox.showinfo("안내", "먼저 PDF 파일을 추가해 주세요.")
        refs = self.plist.refs(True)
        if not refs:
            return messagebox.showinfo("안내", "분리할 페이지를 체크해 주세요.\n"
                                               "(모두 분리하려면 '전체 선택'을 누르세요.)")
        orders = [i + 1 for i, e in enumerate(self.plist.items) if e.checked]   # 미리보기의 순서 번호
        folder = filedialog.askdirectory(title="저장할 폴더 선택")
        if not folder:
            return
        numbering, total = self.num_var.get(), len(self.plist.items)
        keep = list(self.fl.paths)
        self.app.run_bg(lambda: compose.split_pages(refs, orders, folder, numbering, total, self.app, keep),
                        lambda made, e: messagebox.showerror("오류", str(e)) if e
                        else messagebox.showinfo("완료", f"선택한 {len(made)}쪽을 낱장 파일로 분리했습니다."),
                        "분리 저장 중...")
