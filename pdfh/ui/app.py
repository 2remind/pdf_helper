"""메인 창: 왼쪽 메뉴, 상태 줄·진행 막대, 백그라운드 작업 실행."""
import queue
import threading
import webbrowser
from tkinter import messagebox
from types import SimpleNamespace

import customtkinter as ctk
from tkinterdnd2 import TkinterDnD

from pdfh import __version__
from pdfh.common import BG, ICON
from pdfh.ui.about import show_about
from pdfh.ui.compress_page import CompressPage
from pdfh.ui.convert_page import ConvertPage
from pdfh.ui.image_page import ImagePage
from pdfh.ui.mask_page import MaskPage
from pdfh.ui.organize import OrganizePage

try:
    from pdfh import updater
except ImportError:      # 스토어용 빌드에는 넣지 않습니다 (업데이트는 스토어가 맡습니다).
    updater = None

# (키, 버튼 이름, 화면 클래스) - 이 순서대로 왼쪽 메뉴에 표시됩니다.
MENU = [
    ("extract", "✂  합치기·분리하기·회전하기", OrganizePage),
    ("merge", "📎  PDF로 변환하기", ConvertPage),
    ("mask", "⬛  PDF 비식별화", MaskPage),
    ("image", "🖼  이미지 변환하기", ImagePage),
    ("compress", "🗜  용량 줄이기", CompressPage),
]

_POLL_MS = 30


def show_update_popup(info, current, parent):
    """업데이트 안내 팝업. '예'를 누르면 다운로드 페이지를 엽니다."""
    message = (
        f"새 버전이 있습니다.\n\n"
        f"현재 버전: {current}\n"
        f"최신 버전: {info['version']}\n"
    )
    notes = str(info.get("notes", "")).replace("\\n", "\n").strip()
    if notes:
        message += f"\n[변경 내용]\n{notes}\n"
    message += "\n지금 다운로드 페이지를 여시겠습니까?"

    if messagebox.askyesno("업데이트 안내", message, parent=parent):
        webbrowser.open(info["download_url"])


class App(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self, menu=None, check_update=True):
        super().__init__()
        self.TkdndVersion = TkinterDnD._require(self)  # 드래그앤드롭 기능 켜기
        self.title("PDF 편집 도우미")
        self.iconbitmap(default=ICON)       # 안 정하면 CustomTkinter 기본 아이콘이 뜹니다.
        self.geometry("1240x760")
        self.minsize(1100, 680)
        self._calls = queue.SimpleQueue()   # 다른 스레드가 화면 스레드에 맡긴 일
        self.jobs = 0                       # 실행 중인 백그라운드 작업 수

        side = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color="#1F2A44")
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        ctk.CTkLabel(side, text="PDF 편집 도우미", text_color="white",
                     font=ctk.CTkFont(size=22, weight="bold")).pack(pady=(30, 24))

        ctk.CTkButton(side, text="ⓘ  정보·라이선스", anchor="w", height=36, fg_color="transparent",
                      hover_color="#33415F", command=lambda: show_about(self)
                      ).pack(side="bottom", fill="x", padx=8, pady=8)

        main = ctk.CTkFrame(self, corner_radius=0, fg_color=BG)
        main.pack(side="left", fill="both", expand=True)
        bar = ctk.CTkFrame(main, height=36, fg_color="white", corner_radius=0)
        bar.pack(side="bottom", fill="x")
        self.status = ctk.CTkLabel(bar, text="준비됨", text_color="#667085", anchor="w")
        self.status.pack(side="left", padx=16)
        self.progress = ctk.CTkProgressBar(bar, mode="indeterminate", width=220)
        self._determinate = False

        self.pages, self.buttons = {}, {}
        menu = MENU if menu is None else menu
        for key, label, cls in menu:
            self.pages[key] = cls(main, self)
            button = ctk.CTkButton(side, text=label, anchor="w", height=44, corner_radius=8,
                                   fg_color="transparent", hover_color="#33415F",
                                   font=ctk.CTkFont(size=14), command=lambda k=key: self.show(k))
            button.pack(fill="x", padx=8, pady=3)
            self.buttons[key] = button
        if menu:
            self.show(menu[0][0])
        self._poll_job = self.after(_POLL_MS, self._run_calls)
        if check_update and updater:   # 창이 뜬 뒤 새 버전 확인 (뒤에서 조용히 진행)
            updater.check_async(SimpleNamespace(after=lambda ms, call: self.post(call)), __version__,
                                lambda info: show_update_popup(info, __version__, self))

    def show(self, key):
        for k, page in self.pages.items():
            page.pack_forget()
            self.buttons[k].configure(fg_color="#3B8ED0" if k == key else "transparent")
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
        self.progress.pack(side="right", padx=16)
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
