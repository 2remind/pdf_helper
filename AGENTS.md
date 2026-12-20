# pdf_helper

**Generated:** 2026-12-06 · **Updated:** 2026-12-06

## Purpose
PDF 합치기·분리·회전·변환·비식별화·용량 줄이기를 하는 Windows 프로그램(PDF 도우미)입니다.

## Key Files
| File | 설명 |
|---|---|
| `pdf_helper.py` | 진입점 |
| `build.bat` | PyInstaller 빌드. 쓰지 않는 모듈을 제외해 exe 크기를 줄임 |
| `msix/`, `tools/make_msix.py` | Microsoft Store용 MSIX 만들기 (`build.bat` 다음에 실행) |
| `LICENSE`, `THIRD_PARTY_NOTICES.txt` | exe·MSIX에 함께 넣는 라이선스 (`tools/make_notices.py`로 생성) |
| `docs/store_listing.md` | 스토어 제출 문구 |
| `version.json` | 3.4.0 이하의 업데이트 안내가 읽는 파일. 프로그램은 더 읽지 않음 |
| `pyproject.toml` | pytest 설정(`--capture=sys`) |
| `requirements.txt / requirements-dev.txt` | 실행 / 개발 의존성 |

## Subdirectories
| Directory | 설명 |
|---|---|
| `pdfh/` | 프로그램 코드 (`pdfh/AGENTS.md`) |
| `tests/` | pytest 시험 (`tests/AGENTS.md`) |
| `tools/` | 성능 측정과 exe 점검 도구 (`tools/AGENTS.md`) |
| `docs/` | `change.md` 버전 이력, `progress.md` 진행 상황·점검 방법, `superpowers/` 설계·계획 |
| `images/` | README 화면 사진 |

## For AI Agents

### Working In This Directory
- 작업 전에 `docs/progress.md`의 결정 사항과 미룬 문제를 읽습니다.
- 버전 문자열은 `pdfh/__init__.py`의 `__version__`에 있습니다.
- `build.bat`의 제외 목록을 바꾸면 exe 점검(`tools/exe_smoke.py`)을 다시 합니다.
- 라이선스는 AGPL-3.0입니다(PyMuPDF).

### Testing Requirements
- `python -m pip install -r requirements-dev.txt` 후 `python -m pytest -q`
- 한글·오피스가 없는 PC에서는 해당 시험을 건너뜁니다. 화면 시험은 창을 만들 수 없으면 실패합니다.

## Dependencies

### External
- pymupdf, pillow, customtkinter, tkinterdnd2, pywin32
- 한글·오피스 파일 변환에는 해당 프로그램 설치 필요

## Manual Notes

이 제목 아래의 내용은 사람이 적은 것으로, 다시 생성할 때 보존합니다.

- 작업 지침은 상위 작업 폴더의 `CLAUDE.md`(별도 저장소)를 따릅니다.
- 버전을 올려 푸시하기 전에 `README.md`, `docs/change.md`, `images/screenshot.png`를 살펴보고 필요한 것은 함께 커밋합니다.
- GitHub 릴리즈는 초안 릴리즈에 새 파일을 먼저 올리고, 소스를 푸시한 다음 바로 게시합니다.
- 빌드는 `build.bat` 하나입니다. 같은 exe를 스토어(MSIX)와 GitHub 릴리즈에 씁니다. 업데이트는 스토어로만 하며 새 버전 확인 기능은 넣지 않습니다.
- `version.json`은 3.4.0 이하 사용자에게 안내하는 용도로만 남깁니다. 스토어에 게시되면 `download_url`을 스토어 주소로 바꿉니다.
- 릴리즈 파일 이름은 `pdf_helper_v버전.exe`입니다.
