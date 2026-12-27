# tests

**Parent context:** `../AGENTS.md`  
**Generated:** 2026-12-06 · **Updated:** 2026-12-06

## Purpose
pytest 시험입니다.

## Key Files
| File | 설명 |
|---|---|
| `conftest.py` | 한글·공백 경로에 시험 PDF를 만드는 픽스처, 설정 파일을 임시 폴더로 돌림 |
| `data/broken_catalog.pdf` | 임의로 손상시킨 가짜 PDF. 합치기·분리가 멈추지 않는지 확인 |
| `ui_helpers.py` | 화면 시험 도우미. 창은 화면 밖에 띄움 |
| `test_mask_*.py` | 비식별화 상태·화면·저장 결과 |
| `test_ui_*.py` | 화면 |
| `test_theme.py` | 모양값, 화면 밝기, 가장 작은 창의 버튼 위치 |
| `test_*.py` | 처리 모듈별 시험 |

## For AI Agents

### Working In This Directory
- 화면 시험은 실제 마우스·키보드를 쓰지 않습니다.
- 시험에는 가상 데이터만 씁니다.

### Testing Requirements
- 저장소 최상위에서 `python -m pytest -q`

## Dependencies

### Internal
- `../pdfh/`
