"""PDF 용량 줄이기 화면."""
import os
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from pdfh.common import fmt_size
from pdfh.compress import LEVELS, compress_file
from pdfh.ui.widgets import BasePage, ask_save_pdf


class CompressPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app, "PDF 용량 줄이기",
                         "압축 강도를 고르고 저장하면 새 파일로 만들어집니다. 원본은 그대로 남습니다. "
                         "PDF 파일을 끌어다 놓아도 불러옵니다.\n"
                         "※ 어떤 경우에도 결과가 원본보다 커지지는 않습니다. (더 줄일 수 없으면 원본 용량 그대로 저장)")
        self.src = None
        card = ctk.CTkFrame(self, fg_color="white", corner_radius=12)
        card.pack(fill="x", padx=28)
        r1 = ctk.CTkFrame(card, fg_color="transparent")
        r1.pack(fill="x", padx=20, pady=(20, 8))
        ctk.CTkButton(r1, text="PDF 파일 선택", width=130, command=self.load).pack(side="left")
        self.name = ctk.CTkLabel(r1, text="선택된 파일 없음", text_color="#667085")
        self.name.pack(side="left", padx=12)

        self.level = tk.StringVar(self, "high")
        for key, title, desc in LEVELS:
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=4)
            ctk.CTkRadioButton(row, text=title, variable=self.level, value=key,
                               font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w")
            ctk.CTkLabel(row, text=desc, text_color="#667085", anchor="w", justify="left",
                         wraplength=720).pack(anchor="w", padx=28)
        ctk.CTkButton(card, text="압축하여 저장", height=42, command=self.run).pack(pady=(14, 22))
        self.enable_drop()

    def load(self, p=None):
        p = p or self.pick_pdf()
        if p:
            self.src = p
            self.name.configure(text=f"{os.path.basename(p)}  ({fmt_size(os.path.getsize(p))})")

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
