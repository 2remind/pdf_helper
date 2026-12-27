"""PDF -> 이미지 변환 화면."""
import os
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from pdfh.images import export_images
from pdfh.ui import theme
from pdfh.ui.widgets import BasePage, clip_name


class ImagePage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app,
                         "PDF의 모든 페이지를 이미지 파일로 저장합니다. PDF 파일을 끌어다 놓아도 불러옵니다.")
        self.src = None
        form = theme.FormTable(self)
        form.pack(fill="x", padx=16)

        cell = form.row("PDF 파일")
        ctk.CTkButton(cell, text="PDF 파일 선택", width=130, height=theme.BUTTON_H,
                      command=self.load).pack(side="left")
        self.name = ctk.CTkLabel(cell, text="선택된 파일 없음", text_color=theme.SUB, justify="left", anchor="w")
        self.name.pack(side="left", padx=10)

        cell = form.row("이미지 형식")
        self.fmt = tk.StringVar(self, "jpg")
        for fmt in ("jpg", "png", "bmp"):
            ctk.CTkRadioButton(cell, text=fmt, variable=self.fmt, value=fmt, width=70, height=theme.BUTTON_H,
                               **theme.RADIO).pack(side="left")

        cell = form.row("해상도(DPI)")
        self.dpi = ctk.CTkComboBox(cell, values=["72", "100", "150", "200", "300"], width=90,
                                   height=theme.BUTTON_H)
        self.dpi.set("150")
        self.dpi.pack(side="left")

        self.btn_run = theme.PrimaryButton(self, text="변환하여 폴더에 저장", width=200, command=self.convert)
        self.btn_run.pack(anchor="e", padx=16, pady=(12, 0))
        self.enable_drop()

    def load(self, p=None):
        p = p or self.pick_pdf()
        if p:
            self.src = p
            self.name.configure(text=clip_name(os.path.basename(p)), text_color=theme.TEXT)

    def convert(self):
        if not self.src:
            return messagebox.showinfo("안내", "먼저 PDF 파일을 선택해 주세요.")
        try:
            dpi = int(self.dpi.get())
        except ValueError:
            return messagebox.showwarning("안내", "DPI는 숫자로 입력해 주세요.")
        if dpi < 1:
            return messagebox.showwarning("안내", "DPI는 1 이상의 숫자로 입력해 주세요.")
        folder = filedialog.askdirectory(title="저장할 폴더 선택")
        if not folder:
            return
        src, fmt = self.src, self.fmt.get()
        self.app.run_bg(lambda: export_images(src, folder, fmt, dpi, self.app),
                        lambda n, e: messagebox.showerror("오류", str(e)) if e
                        else messagebox.showinfo("완료", f"{n}장의 이미지를 저장했습니다."), "이미지 변환 중...")
