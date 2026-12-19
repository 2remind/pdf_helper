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

### Testing Requirements
- `tests/test_ui_*.py`, `tests/test_mask_page.py`

## Dependencies

### Internal
- `pdfh/` 처리 모듈

### External
- customtkinter, tkinterdnd2, pillow

## Manual Notes

이 제목 아래의 내용은 사람이 적은 것으로, 다시 생성할 때 보존합니다.
