"""PDF -> 이미지 변환 화면."""
import os
from tkinter import filedialog, messagebox

import customtkinter as ctk

from pdfh.images import export_images
from pdfh.ui.widgets import BasePage


class ImagePage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app, "PDF → 이미지 변환하기",
                         "PDF의 모든 페이지를 이미지 파일로 저장합니다. PDF 파일을 끌어다 놓아도 불러옵니다.")
        self.src = None
        card = ctk.CTkFrame(self, fg_color="white", corner_radius=12)
        card.pack(fill="x", padx=28)
        r1 = ctk.CTkFrame(card, fg_color="transparent")
        r1.pack(fill="x", padx=20, pady=(20, 8))
        ctk.CTkButton(r1, text="PDF 파일 선택", width=130, command=self.load).pack(side="left")
        self.name = ctk.CTkLabel(r1, text="선택된 파일 없음", text_color="#667085")
        self.name.pack(side="left", padx=12)

        r2 = ctk.CTkFrame(card, fg_color="transparent")
        r2.pack(fill="x", padx=20, pady=8)
        ctk.CTkLabel(r2, text="이미지 형식").pack(side="left")
        self.fmt = ctk.CTkSegmentedButton(r2, values=["jpg", "png", "bmp"])
        self.fmt.set("jpg")
        self.fmt.pack(side="left", padx=(10, 30))
        ctk.CTkLabel(r2, text="해상도(DPI)").pack(side="left")
        self.dpi = ctk.CTkComboBox(r2, values=["72", "100", "150", "200", "300"], width=90)
        self.dpi.set("150")
        self.dpi.pack(side="left", padx=10)

        ctk.CTkButton(card, text="변환하여 폴더에 저장", height=42,
                      command=self.convert).pack(pady=(14, 22))
        self.enable_drop()

    def load(self, p=None):
        p = p or self.pick_pdf()
        if p:
            self.src = p
            self.name.configure(text=os.path.basename(p))

    def convert(self):
        if not self.src:
            return messagebox.showinfo("안내", "먼저 PDF 파일을 선택해 주세요.")
        try:
            dpi = int(self.dpi.get())
        except ValueError:
            return messagebox.showwarning("안내", "DPI는 숫자로 입력해 주세요.")
        folder = filedialog.askdirectory(title="저장할 폴더 선택")
        if not folder:
            return
        src, fmt = self.src, self.fmt.get()
        self.app.run_bg(lambda: export_images(src, folder, fmt, dpi, self.app),
                        lambda n, e: messagebox.showerror("오류", str(e)) if e
                        else messagebox.showinfo("완료", f"{n}장의 이미지를 저장했습니다."), "이미지 변환 중...")
