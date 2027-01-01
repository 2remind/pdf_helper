"""메인 창: 왼쪽 메뉴, 상태 줄·진행 막대, 백그라운드 작업 실행."""
import queue
import threading

import customtkinter as ctk
from tkinterdnd2 import TkinterDnD

from pdfh import settings
from pdfh.common import ICON
from pdfh.ui import theme
from pdfh.ui.about import show_about
from pdfh.ui.compress_page import CompressPage
from pdfh.ui.convert_page import ConvertPage
from pdfh.ui.image_page import ImagePage
from pdfh.ui.mask_page import MaskPage
from pdfh.ui.organize import OrganizePage

# (키, 버튼 이름, 화면 클래스) - 이 순서대로 왼쪽 메뉴에 표시됩니다.
MENU = [
    ("extract", "합치기·분리하기·회전하기", OrganizePage),
    ("merge", "PDF로 변환하기", ConvertPage),
    ("mask", "PDF 비식별화", MaskPage),
    ("image", "이미지 변환하기", ImagePage),
    ("compress", "용량 줄이기", CompressPage),
]

_POLL_MS = 30


class App(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self, menu=None):
        super().__init__()
        self.TkdndVersion = TkinterDnD._require(self)  # 드래그앤드롭 기능 켜기
        self.title("Moon PDF편집기")
        self.iconbitmap(default=ICON)       # 안 정하면 CustomTkinter 기본 아이콘이 뜹니다.
        self.after(500, self.iconbitmap, ICON)   # 창이 뜬 뒤 다시 보내야 작업 표시줄이 새로 읽습니다.
        self.geometry("1240x760")
        self.minsize(1100, 680)
        self._calls = queue.SimpleQueue()   # 다른 스레드가 화면 스레드에 맡긴 일
        self.jobs = 0                       # 실행 중인 백그라운드 작업 수

        self.appearance = settings.load_appearance(settings.settings_file())
        theme.set_mode(self.appearance)

        # 상태 줄은 창 전체 폭. 먼저 배치해 두어야 창이 작아져도 가려지지 않습니다.
        bar = ctk.CTkFrame(self, height=36)
        bar.pack(side="bottom", fill="x")
        theme.line(self).pack(side="bottom", fill="x")
        self.btn_mode = theme.ModeButton(bar, self.appearance, command=self.set_appearance)
        self.btn_mode.pack(side="left", padx=(12, 0), pady=4)
        self.status = ctk.CTkLabel(bar, text="준비됨", font=theme.font(12), text_color=theme.SUB, anchor="w")
        self.status.pack(side="left", padx=12)
        self.progress = ctk.CTkProgressBar(bar, mode="indeterminate", width=220)
        self._determinate = False

        side = ctk.CTkFrame(self, width=205)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        theme.line(self, vertical=True).pack(side="left", fill="y")
        about = dict(anchor="w", height=40, border_width=0, border_spacing=12)
        ctk.CTkButton(side, text="정보·라이선스", command=lambda: show_about(self), **about
                      ).pack(side="bottom", fill="x")
        theme.line(side).pack(side="bottom", fill="x")

        main = ctk.CTkFrame(self)
        main.pack(side="left", fill="both", expand=True)

        self.pages, self.buttons = {}, {}
        menu = MENU if menu is None else menu
        for key, label, cls in menu:
            self.pages[key] = cls(main, self)
            button = ctk.CTkButton(side, text=label, command=lambda k=key: self.show(k), **about)
            button.pack(fill="x")
            theme.line(side).pack(fill="x")
            self.buttons[key] = button
        if menu:
            self.show(menu[0][0])
        self._poll_job = self.after(_POLL_MS, self._run_calls)

    def set_appearance(self, mode):
        self.appearance = mode
        settings.save_appearance(settings.settings_file(), mode)

    def show(self, key):
        for k, page in self.pages.items():
            page.pack_forget()
            chosen = k == key
            self.buttons[k].configure(fg_color=theme.HEAD_BG if chosen else theme.BG,
                                      hover_color=theme.HEAD_BG if chosen else theme.HOVER,
                                      font=theme.font(13, "bold" if chosen else "normal"))
        self.pages[key].pack(fill="both", expand=True)

    def destroy(self):
        if self._poll_job:
            self.after_cancel(self._poll_job)
            self._poll_job = None
        super().destroy()

    # ── 다른 스레드에서 화면에 일 맡기기 (Tk 는 화면 스레드에서만 만집니다) ──
    def post(self, call):
        self._calls.put(call)

    def _run_calls(self):
        self._poll_job = self.after(_POLL_MS, self._run_calls)   # 아래에서 오류가 나도 계속 돌도록 먼저 예약
        while not self._calls.empty():
            self._calls.get()()

    # ── 상태·진행도 표시 (어느 스레드에서 불러도 안전. step·busy 는 Reporter 형식) ──
    def say(self, text):
        self.post(lambda: self.status.configure(text=text))

    def step(self, done, total, text, unit="쪽"):
        """진행 막대가 채워지고 '12/80쪽 (15%)' 같은 글자가 나옵니다."""
        def ui():
            if not self._determinate:
                self.progress.stop()
                self.progress.configure(mode="determinate")
                self._determinate = True
            ratio = (done / total) if total else 0
            self.progress.set(ratio)
            self.status.configure(text=f"{text}  {done}/{total}{unit} ({int(ratio * 100)}%)")
        self.post(ui)

    def busy(self, text):
        """개수를 셀 수 없는 단계(저장·정리 등)에서는 막대를 좌우로 움직이는 표시로 바꿉니다."""
        def ui():
            if self._determinate:
                self.progress.configure(mode="indeterminate")
                self._determinate = False
                self.progress.start()
            self.status.configure(text=text)
        self.post(ui)

    def run_bg(self, work, done, msg="작업 중..."):
        """오래 걸리는 work() 를 별도 스레드에서 실행하고, 끝나면 화면 스레드에서 done(결과, 오류)."""
        self.jobs += 1
        self.status.configure(text=msg)
        self._determinate = False
        self.progress.configure(mode="indeterminate")
        self.progress.pack(side="right", padx=16, before=self.status)   # 긴 상태 글에 밀리지 않게
        self.progress.start()

        def target():
            try:
                result, error = work(), None
            except Exception as e:
                result, error = None, e

            def finish():
                self.jobs -= 1
                self.progress.stop()
                self.progress.pack_forget()
                self.status.configure(text="준비됨")
                done(result, error)
            self.post(finish)

        threading.Thread(target=target, daemon=True).start()
