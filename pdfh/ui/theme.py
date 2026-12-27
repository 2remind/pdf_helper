"""화면의 색·모양값(화면 설계서 4절). 이 모듈을 불러오면 customtkinter 기본 모양값이 바뀐다."""

from __future__ import annotations

import ctypes
import math
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

FONT = "맑은 고딕"
# (밝은 화면, 어두운 화면)
BG = ("#ffffff", "#202124")
LINE = ("#b4b9bf", "#4a4f55")
HEAD_BG = ("#ddebf7", "#2b3a4a")
ACCENT = ("#1f5a94", "#2f74b5")
ACCENT_HOVER = ("#174572", "#28649c")
TEXT = ("#1a1a1a", "#e8e8e8")
SUB = ("#5c6167", "#a6abb1")
CHECK_BORDER = SUB
HOVER = ("#eef3f8", "#2c3136")
DISABLED = ("#8a9097", "#6b7076")
TRACK = ("#e4e7ea", "#34383d")
ERROR = ("#b91c1c", "#f87171")
WHITE = "#ffffff"

MODES = ("system", "light", "dark")          # 누를 때마다 이 순서로 돈다
MODE_NAMES = {"system": "시스템 설정", "light": "밝게", "dark": "어둡게"}

BUTTON_H, PRIMARY_H = 28, 34
RADIO = dict(radiobutton_width=16, radiobutton_height=16)
CHECK = dict(checkbox_width=16, checkbox_height=16)


def _pair(color) -> list[str]:
    return [color, color] if isinstance(color, str) else list(color)


def pick(color) -> str:
    """지금 화면 밝기에 맞는 색 하나. customtkinter가 아닌 위젯에 쓴다."""
    return color if isinstance(color, str) else color[ctk.AppearanceModeTracker.get_mode()]


def paint(widget: tk.Misc, **colors) -> None:
    """tk 위젯에 색을 칠하고, 화면 밝기가 바뀌면 다시 칠한다."""

    def update(_mode=None):
        widget.configure(**{key: pick(value) for key, value in colors.items()})
        if "bg" in colors:
            for child in widget.winfo_children():
                if isinstance(child, ctk.CTkBaseClass):
                    child.configure(bg_color="transparent")

    def forget(event):
        if event.widget is widget:
            ctk.AppearanceModeTracker.remove(update)

    ctk.AppearanceModeTracker.add(update, widget)
    widget.bind("<Destroy>", forget, add="+")
    update()


def dark_titlebar(window: tk.Misc, mode: str | None = None) -> None:
    """제목줄을 화면 밝기에 맞춘다. 창을 숨기지 않는다."""
    dark = ctk.AppearanceModeTracker.get_mode() if mode is None else int(mode.lower() == "dark")
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        value = ctypes.c_int(dark)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
    except (AttributeError, OSError, tk.TclError):
        pass


# customtkinter는 제목줄 색을 바꾸려고 창을 숨겼다 다시 띄운다. 그때 딸린 창(transient)이 숨은 채 남아
# 검토 창이 사라지고 프로그램이 잠길 수 있으므로, 숨기지 않는 것으로 바꾼다.
ctk.CTk._windows_set_titlebar_color = dark_titlebar
ctk.CTkToplevel._windows_set_titlebar_color = dark_titlebar


def set_mode(mode: str) -> None:
    """화면 밝기를 바꾼다. "system"도 다음 점검을 기다리지 않고 바로 반영한다."""
    ctk.set_appearance_mode(mode)
    if mode == "system":
        ctk.AppearanceModeTracker.init_appearance_mode()


def apply() -> None:
    """customtkinter의 기본 모양값을 바꾼다. 창을 만들기 전에 불려야 한다."""
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")     # 모양값을 새로 읽으므로 바로 아래에서 덮어쓴다
    values = {
        "CTk": dict(fg_color=BG),
        "CTkToplevel": dict(fg_color=BG),
        "CTkFrame": dict(corner_radius=0, fg_color=BG, top_fg_color=BG, border_color=LINE),
        "CTkButton": dict(corner_radius=0, border_width=1, fg_color=BG, hover_color=HOVER, border_color=LINE,
                          text_color=TEXT, text_color_disabled=DISABLED),
        "CTkLabel": dict(text_color=TEXT),
        "CTkEntry": dict(corner_radius=0, border_width=1, fg_color=BG, border_color=LINE, text_color=TEXT,
                         placeholder_text_color=SUB),
        "CTkCheckBox": dict(corner_radius=0, border_width=1, fg_color=ACCENT, border_color=CHECK_BORDER,
                            hover_color=ACCENT_HOVER, checkmark_color=WHITE, text_color=TEXT,
                            text_color_disabled=DISABLED),
        "CTkRadioButton": dict(border_width_checked=5, border_width_unchecked=1, fg_color=ACCENT,
                               border_color=CHECK_BORDER, hover_color=ACCENT_HOVER, text_color=TEXT,
                               text_color_disabled=DISABLED),
        "CTkProgressBar": dict(corner_radius=0, fg_color=TRACK, progress_color=ACCENT, border_color=LINE),
        "CTkSlider": dict(corner_radius=0, button_corner_radius=1, button_length=8,   # 반지름 0은 모래시계 모양으로 그려진다
                          fg_color=TRACK, progress_color=ACCENT,
                          button_color=ACCENT, button_hover_color=ACCENT_HOVER),
        "CTkOptionMenu": dict(corner_radius=0, fg_color=BG, button_color=BG, button_hover_color=HOVER,
                              text_color=TEXT, text_color_disabled=DISABLED),
        "CTkComboBox": dict(corner_radius=0, border_width=1, fg_color=BG, border_color=LINE, button_color=LINE,
                            button_hover_color=SUB, text_color=TEXT, text_color_disabled=DISABLED),
        "CTkScrollbar": dict(corner_radius=0, button_color=LINE, button_hover_color=SUB),
        "CTkTextbox": dict(corner_radius=0, border_width=1, fg_color=BG, border_color=LINE, text_color=TEXT,
                           scrollbar_button_color=LINE, scrollbar_button_hover_color=SUB),
        "CTkScrollableFrame": dict(label_fg_color=HEAD_BG),
        "DropdownMenu": dict(fg_color=BG, hover_color=HEAD_BG, text_color=TEXT),
    }
    for widget, options in values.items():
        for key, value in options.items():
            ctk.ThemeManager.theme[widget][key] = value if isinstance(value, int) else _pair(value)
    ctk.ThemeManager.theme["CTkFont"].update(family=FONT, size=13, weight="normal")


def font(size: int = 13, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(FONT, size, weight)


class PrimaryButton(ctk.CTkButton):
    """한 화면에 하나 두는 강조색 버튼. 쓸 수 없을 때는 회색 바탕에 흰 글자."""

    def __init__(self, master, **kwargs):
        options = dict(height=PRIMARY_H, border_width=0, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                       text_color=WHITE, text_color_disabled=WHITE, font=font(13, "bold"))
        options.update(kwargs)
        super().__init__(master, **options)
        if options.get("state") == "disabled":
            super().configure(fg_color=LINE)

    def configure(self, require_redraw=False, **kwargs):
        if "state" in kwargs:
            kwargs["fg_color"] = LINE if kwargs["state"] == "disabled" else ACCENT
        super().configure(require_redraw=require_redraw, **kwargs)


class FormTable(tk.Frame):
    """왼쪽 제목 칸, 오른쪽 내용 칸으로 된 서식 표. 선은 배율과 상관없이 1px이다."""

    def __init__(self, master, title_width: int = 110):
        super().__init__(master)
        paint(self, bg=LINE)
        self.title_width = title_width
        self.columnconfigure(1, weight=1)
        self._rows = 0

    def row(self, title: str) -> ctk.CTkFrame:
        """제목 칸을 만들고, 내용을 담을 틀을 돌려준다."""
        r = self._rows
        self._rows += 1
        head = tk.Frame(self)
        paint(head, bg=HEAD_BG)
        head.grid(row=r, column=0, sticky="nsew", padx=(1, 0), pady=(1 if r == 0 else 0, 1))
        ctk.CTkLabel(head, text=title, width=self.title_width, font=font(13, "bold"),
                     fg_color=HEAD_BG, bg_color=HEAD_BG).pack(expand=True, padx=4, pady=6)
        cell = tk.Frame(self)
        paint(cell, bg=BG)
        cell.grid(row=r, column=1, sticky="nsew", padx=1, pady=(1 if r == 0 else 0, 1))
        body = ctk.CTkFrame(cell, fg_color=BG)
        body.pack(fill="both", expand=True, padx=8, pady=6)
        return body


def line(master, vertical: bool = False) -> tk.Frame:
    """1px 선. 배치는 부르는 쪽에서 한다."""
    frame = tk.Frame(master, width=1, height=1)
    paint(frame, bg=LINE)
    return frame


def section(master, title: str) -> tuple[tk.Frame, tk.Frame, ctk.CTkFrame]:
    """제목 칸이 있는 네모 상자. (배치할 틀, 제목 칸, 내용을 담을 틀)을 돌려준다.

    제목 칸에 더 넣는 위젯은 fg_color·bg_color에 HEAD_BG를 주어야 화면 밝기를 따라온다."""
    box = tk.Frame(master)
    paint(box, bg=LINE)
    head = tk.Frame(box)
    paint(head, bg=HEAD_BG)
    head.pack(fill="x", padx=1, pady=(1, 0))
    ctk.CTkLabel(head, text=title, font=font(13, "bold"), height=BUTTON_H,
                 fg_color=HEAD_BG, bg_color=HEAD_BG).pack(side="left", padx=8, pady=3)
    body = ctk.CTkFrame(box, fg_color=BG, bg_color=BG)
    body.pack(fill="both", expand=True, padx=1, pady=1)
    return box, head, body


def option_menu(master, **kwargs) -> tuple[tk.Frame, ctk.CTkOptionMenu]:
    """1px 테두리가 있는 고르기 상자. (배치할 틀, 고르기 상자)를 돌려준다."""
    box = tk.Frame(master)
    paint(box, bg=LINE)
    options = dict(height=BUTTON_H - 2, font=font(13), dropdown_font=font(13), bg_color=BG)
    options.update(kwargs)
    menu = ctk.CTkOptionMenu(box, **options)
    menu.pack(fill="both", expand=True, padx=1, pady=1)
    return box, menu


def clip(text: str, measure, width: int, lines: int = 2) -> str:
    """text를 width 안의 lines줄로 만든다. 넘치면 가운데를 "…"로 줄인다. 줄바꿈은 직접 넣는다."""

    def longest(fits, high: int) -> int:
        """fits(n)이 참인 가장 큰 n(1..high). 없으면 1."""
        low = 1
        while low < high:
            middle = (low + high + 1) // 2
            if fits(middle):
                low = middle
            else:
                high = middle - 1
        return low

    def wrap(value: str) -> list[str]:
        result = []
        while value and len(result) <= lines:      # 넘친 것만 알면 되므로 한 줄 더까지만
            limit = 1
            while limit < len(value) and measure(value[:limit]) <= width:
                limit *= 2
            end = longest(lambda n: measure(value[:n]) <= width, min(limit, len(value)))
            if end < len(value):
                space = value.rfind(" ", 0, end + 1)
                if space > end // 2:        # 가까운 띄어쓰기에서 끊는다
                    end = space
            result.append(value[:end].rstrip())
            value = value[end:].lstrip()
        return result

    def shortened(keep: int) -> str:
        head = (keep + 1) // 2
        return text[:head] + "…" + text[len(text) - (keep - head):]

    wrapped = wrap(text)
    if len(wrapped) > lines:
        keep = longest(lambda n: len(wrap(shortened(n))) <= lines, len(text) - 1)
        wrapped = wrap(shortened(keep))
    return "\n".join(wrapped)


class ModeButton(tk.Canvas):
    """누를 때마다 시스템 설정 → 밝게 → 어둡게로 바꾸는 그림 버튼."""

    def __init__(self, master, mode: str, command=None):
        self.scale_factor = ctk.ScalingTracker.get_widget_scaling(master)
        size = round(BUTTON_H * self.scale_factor)
        super().__init__(master, width=size, height=size, highlightthickness=0, borderwidth=0,
                         cursor="hand2", takefocus=1)
        self.mode = mode if mode in MODES else "system"
        self.command = command
        self._hover = False
        self._tip = None
        for event in ("<Button-1>", "<Return>", "<space>"):
            self.bind(event, lambda e: self.invoke())
        for event, hover in (("<Enter>", True), ("<Leave>", False), ("<FocusIn>", True), ("<FocusOut>", False)):
            self.bind(event, lambda e, value=hover: self._set_hover(value))
        ctk.AppearanceModeTracker.add(self.redraw, self)
        self.bind("<Destroy>", lambda e: ctk.AppearanceModeTracker.remove(self.redraw), add="+")
        self.redraw()

    def invoke(self) -> None:
        self.mode = MODES[(MODES.index(self.mode) + 1) % len(MODES)]
        set_mode(self.mode)
        self.redraw()
        if self._tip is not None:
            self._set_hover(True)
        if self.command is not None:
            self.command(self.mode)

    def tip_text(self) -> str:
        return f"화면 밝기: {MODE_NAMES[self.mode]}"

    def _set_hover(self, hover: bool) -> None:
        self._hover = hover
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None
        if hover:       # 그림만으로는 알기 어려우므로 위에 이름을 띄운다
            top = self.winfo_toplevel()
            self._tip = ctk.CTkLabel(top, text=self.tip_text(), font=font(12), height=22, fg_color=HEAD_BG)
            x = self.winfo_rootx() - top.winfo_rootx()
            y = self.winfo_rooty() - top.winfo_rooty()
            self._tip.place(x=x / self.scale_factor, y=y / self.scale_factor - 26)
        self.redraw()

    def redraw(self, _mode=None) -> None:
        k = self.scale_factor
        back, ink = pick(HOVER if self._hover else BG), pick(TEXT)
        self.configure(bg=back)
        self.delete("all")

        def s(*points):
            return [p * k for p in points]

        width = max(1, round(1.5 * k))
        size = round(BUTTON_H * k)
        self.create_rectangle(0, 0, size - 1, size - 1, outline=pick(LINE))
        if self.mode == "system":       # 모니터
            self.create_rectangle(*s(6, 7, 22, 18), outline=ink, width=width)
            self.create_line(*s(14, 18, 14, 21), fill=ink, width=width)
            self.create_line(*s(10, 22, 18, 22), fill=ink, width=width)
        elif self.mode == "light":      # 해
            self.create_oval(*s(10, 10, 18, 18), outline=ink, width=width)
            for i in range(8):
                dx, dy = math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)
                self.create_line(*s(14 + 6.5 * dx, 14 + 6.5 * dy, 14 + 9 * dx, 14 + 9 * dy), fill=ink, width=width)
        else:                           # 초승달
            self.create_oval(*s(7, 7, 21, 21), fill=ink, outline="")
            self.create_oval(*s(12, 4, 25, 17), fill=back, outline="")


def style_table(widget: tk.Misc, name: str = "Treeview", row_height: int = 24) -> None:
    """ttk 표의 모양. 윈도우 기본 테마는 머리글 바탕색을 무시하므로 'default' 테마를 쓴다."""
    style = ttk.Style(widget)
    style.theme_use("default")
    scale = ctk.ScalingTracker.get_widget_scaling(widget)
    style.configure(name, background=pick(BG), fieldbackground=pick(BG), foreground=pick(TEXT), borderwidth=0,
                    rowheight=int(row_height * scale), font=(FONT, 10))
    style.map(name, background=[("selected", pick(ACCENT))], foreground=[("selected", WHITE)])
    style.configure(f"{name}.Heading", background=pick(HEAD_BG), foreground=pick(TEXT), relief="flat",
                    font=(FONT, 10, "bold"))
    style.map(f"{name}.Heading", background=[("active", pick(HEAD_BG))])


apply()
