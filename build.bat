@echo off
rem Build a single exe: dist\pdf_helper.exe
cd /d "%~dp0"
rem Excluded modules are pulled in by libraries but never used (pywin32 GUI, numpy/pandas, AVIF/WebP ...).
rem "build.bat store" builds dist\store\pdf_helper.exe for Microsoft Store (without the update check).
set "STORE="
set "DIST=dist"
if /i "%~1"=="store" set "STORE=--exclude-module pdfh.updater"
if /i "%~1"=="store" set "DIST=dist\store"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name pdf_helper --distpath %DIST% %STORE% ^
  --add-data "pdf_helper.ico;." --add-data "LICENSE;." --add-data "THIRD_PARTY_NOTICES.txt;." ^
  --icon pdf_helper.ico --collect-data customtkinter --collect-all tkinterdnd2 ^
  --exclude-module pytest --exclude-module lxml ^
  --exclude-module numpy --exclude-module pandas --exclude-module openpyxl --exclude-module dateutil ^
  --exclude-module yaml --exclude-module psutil --exclude-module sqlite3 --exclude-module pydoc_data ^
  --exclude-module win32ui --exclude-module pywin --exclude-module win32uiole --exclude-module dde ^
  --exclude-module PIL._avif --exclude-module PIL.AvifImagePlugin ^
  --exclude-module PIL._webp --exclude-module PIL.WebPImagePlugin ^
  pdf_helper.py
