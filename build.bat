@echo off
rem Build a single exe: dist\pdf_helper.exe
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name pdf_helper ^
  --icon pdf_helper.ico --collect-all customtkinter --collect-all tkinterdnd2 ^
  --exclude-module pytest --exclude-module lxml pdf_helper.py
