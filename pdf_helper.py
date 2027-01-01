"""Moon PDF편집기 실행 파일. 코드는 pdfh/ 아래에 있습니다.

설치:  pip install -r requirements.txt
실행:  python pdf_helper.py
"""
from pdfh.ui.app import App


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
