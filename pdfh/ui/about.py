"""정보·라이선스 창 (AGPL-3.0 이 요구하는 저작권·무보증·소스 안내)."""
import sys
import webbrowser
from pathlib import Path

import customtkinter as ctk

from pdfh import __version__
from pdfh.common import ICON
from pdfh.ui import theme

SOURCE_URL = f"https://github.com/2remind/pdf_helper/releases/tag/v{__version__}"
NOTICE = (
    f"Moon PDF편집기 {__version__}\n"
    "Copyright (C) 2026 2remind\n\n"
    "이 프로그램은 자유 소프트웨어이며, GNU Affero General Public License v3.0\n"
    "(AGPL-3.0) 조건에 따라 다시 배포하거나 고칠 수 있습니다.\n"
    "이 프로그램은 어떠한 보증도 없이 제공됩니다.\n\n"
    f"이 버전의 소스코드: {SOURCE_URL}\n"
)


def license_text():
    """화면에 보여 줄 전체 글. exe 로 묶으면 파일은 sys._MEIPASS 에 풀립니다."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    texts = [NOTICE]
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.txt"):
        try:
            texts.append((base / name).read_text(encoding="utf-8"))
        except OSError:
            texts.append(f"{name} 파일이 없습니다. 위 소스코드 주소에서 확인해 주세요.")
    return "\n\n".join(texts)


def show_about(parent):
    win = ctk.CTkToplevel(parent)
    win.title("정보·라이선스")
    win.iconbitmap(ICON)
    win.geometry("680x520")
    ctk.CTkButton(win, text="소스코드 열기", height=theme.BUTTON_H,
                  command=lambda: webbrowser.open(SOURCE_URL)).pack(side="bottom", pady=10)
    box = ctk.CTkTextbox(win, wrap="word")
    box.pack(fill="both", expand=True, padx=10, pady=(10, 0))
    box.insert("1.0", license_text())
    box.configure(state="disabled")
    win.transient(parent)
    win.after(100, win.lift)
    win.after(100, lambda: theme.dark_titlebar(win))       # 어두운 화면에서 제목줄이 흰색으로 남지 않게
    return win
