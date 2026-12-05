"""PDF 도우미 실행 파일. 코드는 pdfh/ 아래에 있습니다.

설치:  pip install -r requirements.txt
실행:  python pdf_helper.py
"""
import customtkinter as ctk

from pdfh.common import FONT
from pdfh.ui.app import App


def main():
    try:
        ctk.ThemeManager.theme["CTkFont"]["family"] = FONT
    except Exception:
        pass
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    App().mainloop()


if __name__ == "__main__":
    main()
