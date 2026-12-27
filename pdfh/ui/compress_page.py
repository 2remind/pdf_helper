"""PDF 용량 줄이기 화면."""
import os
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from pdfh.common import fmt_size
from pdfh.compress import LEVELS, compress_file
from pdfh.ui import theme
from pdfh.ui.widgets import BasePage, ask_save_pdf, clip_name


class CompressPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app,
                         "압축 강도를 고르고 저장하면 새 파일로 만들어집니다. 원본은 그대로 남습니다. "
                         "PDF 파일을 끌어다 놓아도 불러옵니다.\n"
                         "어떤 경우에도 결과가 원본보다 커지지는 않습니다. (더 줄일 수 없으면 원본 용량 그대로 저장)")
        self.src = None
        form = theme.FormTable(self)
        form.pack(fill="x", padx=16)

        cell = form.row("PDF 파일")
        ctk.CTkButton(cell, text="PDF 파일 선택", width=130, height=theme.BUTTON_H,
                      command=self.load).pack(side="left")
        self.name = ctk.CTkLabel(cell, text="선택된 파일 없음", text_color=theme.SUB, justify="left", anchor="w")
        self.name.pack(side="left", padx=10)

        cell = form.row("압축 강도")
        self.level = tk.StringVar(self, "high")
        for key, title, desc in LEVELS:
            ctk.CTkRadioButton(cell, text=title, variable=self.level, value=key, height=24,
                               font=theme.font(13, "bold"), **theme.RADIO).pack(anchor="w", pady=(2, 0))
            ctk.CTkLabel(cell, text=desc, text_color=theme.SUB, font=theme.font(12), anchor="w",
                         justify="left", wraplength=640).pack(anchor="w", padx=24, pady=(0, 4))
        self.btn_run = theme.PrimaryButton(self, text="압축하여 저장", width=200, command=self.run)
        self.btn_run.pack(anchor="e", padx=16, pady=(12, 0))
        self.enable_drop()

    def load(self, p=None):
        p = p or self.pick_pdf()
        if p:
            self.src = p
            self.name.configure(text=clip_name(f"{os.path.basename(p)}  ({fmt_size(os.path.getsize(p))})"),
                                text_color=theme.TEXT)

    def run(self):
        if not self.src:
            return messagebox.showinfo("안내", "먼저 PDF 파일을 선택해 주세요.")
        out = ask_save_pdf(os.path.splitext(os.path.basename(self.src))[0] + "_압축.pdf", [self.src])
        if not out:
            return
        level, src = self.level.get(), self.src

        def done(r, e):
            if e:
                return messagebox.showerror("오류", str(e))
            if r.same:
                msg = (f"{fmt_size(r.before)} → {fmt_size(r.after)}\n이 파일은 이미 충분히 압축되어 있어 더 줄어들지 않았습니다.\n"
                       "(원본과 같은 내용으로 저장했습니다.)")
            else:
                msg = f"{fmt_size(r.before)} → {fmt_size(r.after)}  ({(1 - r.after / r.before) * 100:.0f}% 감소)"
                detail = []
                if r.images:
                    detail.append(f"이미지 {r.images}개 중 {r.shrunk}개 축소")
                if r.rasterized:
                    detail.append(f"{r.rasterized}쪽을 그림으로 변환")
                if detail:
                    msg += "\n" + " / ".join(detail)
            messagebox.showinfo("완료", msg)

        self.app.run_bg(lambda: compress_file(src, out, level, self.app), done, "압축 준비 중...")
