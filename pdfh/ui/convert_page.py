"""PDF로 변환하기 화면."""
import shutil
import tempfile
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from pdfh.compose import merge_files
from pdfh.convert import FILETYPES, convert_all
from pdfh.ui import theme
from pdfh.ui.widgets import BasePage, FileList, ask_save_pdf


class ConvertPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app,
                         "PDF, 한글, 파워포인트, 엑셀, 워드, 이미지 파일을 목록에 담고 순서를 정해 하나의 PDF로 저장합니다.\n"
                         "한글 파일 추가 시 접근 허용 팝업이 뜨면 허용을 눌러주세요.")
        # 아래쪽을 먼저 배치해 두어야 창이 작아져도 저장 버튼이 가려지지 않음
        bottom = ctk.CTkFrame(self)
        bottom.pack(side="bottom", fill="x", padx=16, pady=(10, 14))
        self.btn_run = theme.PrimaryButton(bottom, text="목록 순서대로 PDF 저장", width=200, command=self.save)
        self.btn_run.pack(side="right")
        # 쪽 번호 옵션 (기본값: 체크 해제 = 번호 없음)
        self.num_var = tk.BooleanVar(self, False)
        ctk.CTkCheckBox(bottom, text="쪽 번호 넣기  (아래쪽 가운데에 '1/전체쪽수' 형태로 표시)",
                        variable=self.num_var, **theme.CHECK).pack(side="left")

        self.fl = FileList(self, FILETYPES)
        self.fl.pack(fill="both", expand=True, padx=16)
        self.enable_drop()

    def handle_drop(self, paths):
        added, skipped = self.fl.add_paths(paths)
        if skipped:
            messagebox.showinfo("안내", f"{added}개를 추가했습니다.\n"
                                        f"지원하지 않는 형식이거나 폴더인 {skipped}개는 건너뛰었습니다.")

    def save(self):
        paths = list(self.fl.paths)
        if not paths:
            return messagebox.showinfo("안내", "먼저 파일을 추가해 주세요.")
        out = ask_save_pdf("합친문서.pdf", paths)
        if not out:
            return
        numbering = self.num_var.get()  # 별도 스레드에서 화면 값을 읽지 않도록 미리 가져옴

        def work():
            tmp = tempfile.mkdtemp()
            try:
                pdfs, failed = convert_all(paths, tmp, self.app)
                self.app.busy("PDF 저장 중...")
                count = merge_files(pdfs, out, numbering)   # 합쳐진 결과의 순서대로 1/전체쪽수
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            return count, failed

        def done(result, err):
            if err:
                return messagebox.showerror("오류", str(err))
            count, failed = result
            detail = "\n\n처리하지 못한 파일:\n" + "\n".join(failed) if failed else ""
            if not count:      # 쪽이 하나도 없으면 저장되지 않습니다.
                return messagebox.showwarning("안내", "PDF를 저장하지 못했습니다." + detail)
            messagebox.showinfo("완료", "PDF 저장이 완료되었습니다." + detail)

        self.app.run_bg(work, done, "PDF를 만드는 중...")
