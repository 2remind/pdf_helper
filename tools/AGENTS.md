# tools

**Parent context:** `../AGENTS.md`  
**Generated:** 2026-12-06 · **Updated:** 2026-12-06

## Purpose
개발용 보조 도구입니다.

## Key Files
| File | 설명 |
|---|---|
| `make_icon.py` | 아이콘 `pdf_helper.ico` 생성. 원본 그림은 `icon_large.svg`·`icon_small.svg`(Pillow, PyMuPDF 필요) |
| `bench_organize.py` | 300쪽 PDF에서 가장 긴 화면 멈춤과 불러오기 시간 측정 |
| `make_msix.py` | Microsoft Store용 MSIX 만들기 |
| `make_notices.py` | 오픈소스 라이선스 고지 생성 |
| `make_store_screenshots.py` | 스토어 스크린샷 생성 |
| `exe_smoke.py` | 묶은 exe 안에서 전체 기능 점검 |

## For AI Agents

### Working In This Directory
- `exe_smoke.py`는 한글·엑셀·워드를 모두 닫은 뒤, `build.bat`과 같은 옵션의 콘솔 exe로 묶어 실행합니다. 명령은 `docs/progress.md`에 있습니다.

## Dependencies

### Internal
- `../pdfh/`, `../tests/ui_helpers.py`
