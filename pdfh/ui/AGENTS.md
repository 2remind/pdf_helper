# ui

**Parent context:** `../AGENTS.md`  
**Generated:** 2026-12-06 · **Updated:** 2026-12-06

## Purpose
customtkinter 화면입니다.

## Key Files
| File | 설명 |
|---|---|
| `app.py` | 메인 창, 왼쪽 메뉴, 상태 줄, 백그라운드 작업 실행 |
| `about.py` | 정보·라이선스 창 |
| `theme.py` | 색·모양값, 서식 표, 제목 칸 상자, 주 버튼, 화면 밝기 버튼 (다른 도우미 프로그램과 같은 모양) |
| `widgets.py` | 공용 부품(파일 목록, 화면 틀, 저장 위치 묻기) |
| `organize.py` | 합치기·분리·회전 화면 |
| `convert_page.py` | PDF 변환 화면 |
| `mask_page.py` | 비식별화 화면 |
| `image_page.py` | 이미지 변환 화면 |
| `compress_page.py` | 용량 줄이기 화면 |

## For AI Agents

### Working In This Directory
- 쪽이 많은 PDF를 넣어도 화면이 멈추지 않아야 합니다. 합치기 화면을 고치면 `tools/bench_organize.py`로 잽니다.
- 처리 로직은 상위 `pdfh/` 모듈에 둡니다.
- 색은 `theme.py`의 것만 씁니다. tk 위젯은 `theme.paint`로 칠하고, 캔버스에 직접 그린 것은 화면 밝기가 바뀌면 다시 그립니다.
- 강조색 버튼(`theme.PrimaryButton`)은 화면마다 `btn_run` 하나입니다.

### Testing Requirements
- `tests/test_ui_*.py`, `tests/test_mask_page.py`, `tests/test_theme.py`

## Dependencies

### Internal
- `pdfh/` 처리 모듈

### External
- customtkinter, tkinterdnd2, pillow
