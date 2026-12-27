"""화면들이 함께 쓰는 부품: 파일 목록, 화면 공통 틀, 저장 위치 묻기."""
import os
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from tkinterdnd2 import DND_FILES

from pdfh.common import FONT, natural_key, same_path
from pdfh.convert import ALL_EXT
from pdfh.ui import theme

NAME_WIDTH = 520      # 고른 파일 이름이 두 줄까지 차지하는 폭

SAME_NAME_MESSAGE = "원본 파일과 다른 이름으로 저장해 주세요."


def ask_save_pdf(initial, sources, parent=None):
    """PDF 저장 위치를 묻습니다. 취소했거나 원본과 같은 파일이면 None."""
    options = dict(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")], initialfile=initial)
    if parent is not None:
        options["parent"] = parent
    out = filedialog.asksaveasfilename(**options)
    if not out:
        return None
    if any(same_path(out, source) for source in sources):
        messagebox.showwarning("안내", SAME_NAME_MESSAGE)
        return None
    return out


def typing(widget):
    """글자 입력칸에 초점이 있는지."""
    focus = widget.focus_get()
    return focus is not None and focus.winfo_class() in ("Entry", "Text", "TEntry")


def clip_name(text):
    """긴 파일 이름은 두 줄까지만, 넘치면 가운데를 줄입니다."""
    return theme.clip(text, theme.font(13).measure, NAME_WIDTH)


class FileList(ctk.CTkFrame):
    """추가 / 삭제 / 정렬 / 끌어서 순서 바꾸기가 되는 파일 목록

    - exts: 받아들일 확장자 (기본: 모든 지원 형식)
    - unique: True 이면 같은 파일을 두 번 추가하지 않음
    - on_change(kind, old_paths): 목록이 바뀔 때마다 불리는 함수 (합치기 화면에서 사용)
        kind 는 "add" / "remove" / "clear" / "reorder"
        "reorder" 일 때 False 를 돌려주면 순서 변경을 취소하고 원래대로 되돌립니다.
    - delete_needs_focus: True 이면 목록을 클릭해 둔 상태에서만 Delete 키로 삭제
    """

    def __init__(self, master, filetypes, exts=None, unique=False,
                 on_change=None, delete_needs_focus=False, title="파일 목록", two_rows=False):
        super().__init__(master)
        self.paths = []
        self.filetypes = filetypes
        self.exts = exts or ALL_EXT
        self.unique = unique
        self.on_change = on_change
        self.delete_needs_focus = delete_needs_focus

        # 드래그 상태를 기억하는 변수들
        self.drag_start_y = 0
        self.drag_start_index = -1
        self.dragged_indices = ()
        self.is_dragging = False
        self.order_before = []  # 드래그를 시작하기 직전의 순서 (취소할 때 되돌리기 위해)

        # 버튼 줄을 먼저 배치해 두어야 창이 작아져도 목록만 줄어듭니다.
        buttons = [("파일 추가", self.add), ("선택 삭제", self.remove), ("전체 비우기", self.clear),
                   ("이름 오름차순", lambda: self.sort_by_name(False)),
                   ("이름 내림차순", lambda: self.sort_by_name(True))]
        rows = (buttons[:3], buttons[3:]) if two_rows else (buttons,)
        area = ctk.CTkFrame(self)
        area.pack(side="bottom", fill="x", pady=(6, 0))
        for row in rows:
            line = ctk.CTkFrame(area)
            line.pack(fill="x", pady=(0, 4) if row is not rows[-1] else 0)
            for i, (text, cmd) in enumerate(row):
                button = ctk.CTkButton(line, text=text, width=70 if two_rows else 100,
                                       height=theme.BUTTON_H, command=cmd)
                button.pack(side="left", fill="x", expand=two_rows, padx=(6 if i else 0, 0))

        box, self.head, body = theme.section(self, title)
        box.pack(fill="both", expand=True)
        hint = "목록의 파일을 끌어서 순서를\n바꿀 수 있습니다. (Delete 키로 삭제)" if two_rows \
            else "목록의 파일을 끌어서 순서를 바꿀 수 있습니다. (Delete 키로 삭제)"
        ctk.CTkLabel(body, text=hint, text_color=theme.SUB, font=theme.font(12), justify="left",
                     anchor="w").pack(side="bottom", fill="x", padx=8, pady=4)
        # exportselection=False: 다른 입력칸을 눌러도 목록의 선택이 풀리지 않게 함
        self.lb = tk.Listbox(body, selectmode="extended", bd=0, highlightthickness=0, activestyle="none",
                             exportselection=False, font=(FONT, 11), height=3)
        theme.paint(self.lb, bg=theme.BG, fg=theme.TEXT, selectbackground=theme.ACCENT,
                    selectforeground=theme.WHITE)
        sb = ctk.CTkScrollbar(body, command=self.lb.yview, height=40)
        self.lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, 2), pady=4)
        self.lb.pack(side="left", fill="both", expand=True, padx=8, pady=6)

        # 키보드 Delete 로 삭제 (창 전체에서 받되, 이 화면이 보일 때만 동작)
        top = self.winfo_toplevel()
        top.bind("<Delete>", self.on_delete_key, add="+")
        top.bind("<BackSpace>", self.on_delete_key, add="+")

        # 마우스로 끌어서 순서 바꾸기
        self.lb.bind("<Button-1>", self.on_drag_start)
        self.lb.bind("<B1-Motion>", self.on_drag_motion)
        self.lb.bind("<ButtonRelease-1>", self.on_drag_release)

    def _notify(self, kind, old):
        """목록이 바뀐 것을 화면(페이지)에 알립니다. 순서 변경은 화면이 거절하면 되돌립니다."""
        if self.on_change is None:
            return
        if self.on_change(kind, old) is False and kind == "reorder":
            self.paths = list(old)
            self.refresh()

    def refresh(self, select=()):
        self.lb.delete(0, "end")
        for i, p in enumerate(self.paths, 1):
            self.lb.insert("end", f"  {i:>2}.  {os.path.basename(p)}")
        for i in select:
            self.lb.selection_set(i)

    def add(self):
        files = filedialog.askopenfilenames(filetypes=self.filetypes)
        if not files:
            return
        added, skipped = self.add_paths(files)
        if skipped:
            messagebox.showinfo("안내", f"{added}개를 추가했습니다.\n"
                                        f"지원하지 않는 형식이거나 이미 추가된 파일 {skipped}개는 건너뛰었습니다.")

    def add_paths(self, paths):
        """파일 추가(끌어다 놓기 포함). 추가된 개수와 건너뛴 개수를 돌려줍니다."""
        old = list(self.paths)
        added = skipped = 0
        for p in paths:
            ok = os.path.isfile(p) and os.path.splitext(p)[1].lower() in self.exts
            if ok and self.unique and any(same_path(p, q) for q in self.paths):
                ok = False  # 이미 목록에 있는 파일
            if ok:
                self.paths.append(p)
                added += 1
            else:
                skipped += 1
        self.refresh()
        if added:
            self._notify("add", old)
        return added, skipped

    def remove(self):
        sel = self.lb.curselection()
        if not sel:
            return
        old = list(self.paths)
        first = sel[0]
        for i in reversed(sel):
            del self.paths[i]
        # 삭제 후 그 자리의 다음 파일을 선택해 두면 Delete 를 계속 눌러 연속 삭제할 수 있음
        nxt = min(first, len(self.paths) - 1)
        self.refresh([nxt] if nxt >= 0 else ())
        self.lb.focus_set()
        self._notify("remove", old)

    def on_delete_key(self, event):
        """Delete / BackSpace 키 처리. 글자 입력칸에서 누른 키는 건드리지 않습니다."""
        if not self.winfo_viewable() or typing(self):  # 다른 화면을 보고 있거나 입력 중이면 무시
            return
        if self.delete_needs_focus and self.focus_get() is not self.lb:
            return  # 목록을 클릭해 둔 상태가 아니면 무시 (페이지 작업 중 실수 방지)
        if self.lb.curselection():
            self.remove()
            return "break"

    def clear(self):
        if not self.paths:
            return
        old = list(self.paths)
        self.paths.clear()
        self.refresh()
        self._notify("clear", old)

    def sort_by_name(self, reverse=False):
        """파일 이름 기준 정렬 (숫자는 크기대로: 2번 < 10번)"""
        if not self.paths:
            return
        old = list(self.paths)
        self.paths.sort(key=natural_key, reverse=reverse)
        self.refresh()
        if self.paths != old:
            self._notify("reorder", old)

    # ── 끌어서 순서 바꾸기 ──
    def on_drag_start(self, event):
        self.lb.focus_set()  # 키보드(Delete) 입력을 받을 수 있도록 포커스를 목록에 둠
        self.order_before = list(self.paths)
        self.drag_start_y = event.y
        self.is_dragging = False
        index = self.lb.nearest(event.y)

        # 항목이 없는 빈 곳을 눌렀으면 선택 해제
        bbox = self.lb.bbox(index)
        if bbox and (event.y < bbox[1] or event.y > bbox[1] + bbox[3]):
            self.lb.selection_clear(0, "end")
            self.dragged_indices = ()
            return

        # Shift / Ctrl 로 여러 개 고르는 중이면 기본 동작에 맡김
        if event.state & 0x0001 or event.state & 0x0004:
            self.after(10, self._record_drag_start, event.y)
            return

        # 이미 여러 개가 선택된 상태에서 그중 하나를 누르면, 선택을 유지한 채 함께 끌기
        if len(self.lb.curselection()) > 1 and index in self.lb.curselection():
            self.drag_start_index = index
            self.dragged_indices = self.lb.curselection()
            return "break"
        self.after(10, self._record_drag_start, event.y)

    def _record_drag_start(self, y):
        self.drag_start_index = self.lb.nearest(y)
        self.dragged_indices = self.lb.curselection()

    def on_drag_motion(self, event):
        if abs(event.y - self.drag_start_y) > 3:
            self.is_dragging = True
        if not self.is_dragging or not self.dragged_indices:
            return "break"

        target = self.lb.nearest(event.y)
        if target < 0 or target >= self.lb.size() or target == self.drag_start_index:
            return "break"

        step = 1 if target > self.drag_start_index else -1
        new_indices = [i + step for i in self.dragged_indices]
        if min(new_indices) < 0 or max(new_indices) >= len(self.paths):
            return "break"

        # 선택한 항목을 한 칸씩 위/아래로 이동
        if step == 1:
            for i in reversed(self.dragged_indices):
                self.paths[i], self.paths[i + 1] = self.paths[i + 1], self.paths[i]
        else:
            for i in self.dragged_indices:
                self.paths[i], self.paths[i - 1] = self.paths[i - 1], self.paths[i]

        self.refresh(new_indices)
        self.dragged_indices = new_indices
        self.drag_start_index += step
        return "break"

    def on_drag_release(self, event):
        # 끌어서 순서가 실제로 바뀌었다면 화면(페이지)에 알림 (필요하면 경고창 후 되돌림)
        if self.is_dragging and self.paths != self.order_before:
            before = self.order_before
            self.is_dragging = False
            self._notify("reorder", before)
            return
        # 끌지 않고 그냥 클릭만 한 경우: 그 항목 하나만 선택
        if not self.is_dragging and not (event.state & 0x0001 or event.state & 0x0004):
            index = self.lb.nearest(event.y)
            bbox = self.lb.bbox(index)
            if bbox and bbox[1] <= event.y <= bbox[1] + bbox[3]:
                self.lb.selection_clear(0, "end")
                self.lb.selection_set(index)
                self._record_drag_start(event.y)
        self.is_dragging = False


class BasePage(ctk.CTkFrame):
    """화면 공통 틀: 설명, 끌어다 놓기, 창 전체 키."""

    def __init__(self, master, app, desc):
        super().__init__(master)
        self.app = app
        ctk.CTkLabel(self, text=desc, anchor="w", justify="left", font=theme.font(12),
                     text_color=theme.SUB).pack(fill="x", padx=16, pady=(12, 10))

    def pick_pdf(self):
        return filedialog.askopenfilename(filetypes=[("PDF 파일", "*.pdf")])

    # ── 드래그앤드롭 ──
    def enable_drop(self, widget=None):
        """이 화면의 모든 위젯을 '파일 놓는 곳'으로 등록합니다 (화면 구성이 끝난 뒤 호출)."""
        widget = widget or self
        try:
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self._on_drop)
        except Exception:
            pass
        for child in widget.winfo_children():
            self.enable_drop(child)

    def _on_drop(self, event):
        self.handle_drop(list(self.tk.splitlist(event.data)))
        return event.action

    def handle_drop(self, paths):
        """기본 동작: 끌어다 놓은 파일 중 첫 번째 PDF를 불러옵니다."""
        pdfs = [p for p in paths if p.lower().endswith(".pdf") and os.path.isfile(p)]
        if not pdfs:
            return messagebox.showinfo("안내", "이 화면에는 PDF 파일을 끌어다 놓아 주세요.")
        self.load(pdfs[0])

    # ── 키 ──
    def keys_apply(self):
        """이 화면이 보이고, 글자 입력칸에 초점이 없을 때만 키를 받습니다."""
        return bool(self.winfo_viewable()) and not typing(self)

    def bind_key(self, sequence, handler):
        """키를 창 전체에서 받되, keys_apply() 일 때만 handler 를 부릅니다."""
        def on_key(event):
            if self.keys_apply():
                handler()

        self.winfo_toplevel().bind(sequence, on_key, add="+")
