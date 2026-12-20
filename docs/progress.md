# 진행 상황 (2026-12-19)

## 지금 하는 일: Microsoft Store 첫 제출 (v3.4.0)

사용자가 "ms 스토어에 제출해 주세요"라고 요청해 진행하다가, 중지 후 인계를 요청했다.
**작업 내용은 `store-3.4.0` 브랜치에 있다.** main에는 이 문서만 올렸다.
main에 먼저 올리면 `version.json`이 3.4.0이 되어, 릴리즈가 없는데 3.3.0 사용자에게 업데이트 안내가 뜬다.

### 사용자가 정한 것
- 버전 3.4.0, 같은 버전을 GitHub 릴리즈로도 게시 (AGPL). 푸시·게시 전에 따로 확인받지 않아도 된다고 선택함.
- 마지막 '스토어에 제출'은 누르기 전에 승인을 받는다.
- 이름: 처음 고른 `PDF 도우미`가 "사용 불가"여서 **`PDF 편집 도우미`**로 정함. 창 제목·왼쪽 메뉴·정보 창·README 제목도 바꿨다. 릴리즈 파일 이름은 `pdf_helper_v버전.exe` 그대로.

### 한 것
- 파트너센터(사용자의 Chrome)에서 `PDF 편집 도우미` 예약. Store ID `9NCVDBMLP6H2`, `msix/identity.json` 입력. 제출은 시작 전(초안). 2026-12-19부터 3개월 안에 제출하지 않으면 이름이 풀린다.
  - `PDF 도우미` 첫 예약 요청은 화면이 멈춘 뒤 목록에 없었다. 접수 여부는 확인하지 못했다.
- `build.bat store`: 업데이트 확인(`pdfh.updater`)을 뺀 `dist\store\pdf_helper.exe`. 빠진 것을 확인함.
- `정보·라이선스` 창(`pdfh/ui/about.py`), `LICENSE`, `THIRD_PARTY_NOTICES.txt`(`tools/make_notices.py`), `docs/privacy.md`
- `tools/make_msix.py`, `docs/store_listing.md`, 화면 사진(`tools/make_store_screenshots.py`, `images/store/`, `images/screenshot.png`)
- 버전 문자열, `docs/change.md`, `version.json`, README, AGENTS.md 갱신
- 점검: `python -m pytest -q` 141개 통과. 일반 빌드 옵션의 exe 점검(`tools/exe_smoke.py`) 모두 정상(한글·엑셀·워드 변환 포함).

### 남은 것 (순서대로)
1. **설치 상태 점검.** 점검 패키지를 `python tools/make_msix.py --test`로 만든다. 실행할 때마다 인증서가 새로 생기고 개인 키는 지워진다.
   - 사용자에게 인증서(`CN=PdfHelperLocalTest`) 등록 승인을 다시 받는다. 이번 세션에서는 승인받았지만 등록 전에 중지했다(등록·설치한 것 없음).
   - `tools/exe_smoke.py`로 만든 `smoke.exe`를 점검 패키지의 stage에 함께 담고(`make_msix.make_assets`를 감싸 복사), 설치 후 `Invoke-CommandInDesktopPackage`로 패키지 안에서 실행해 결과를 파일로 받는다. 설치 상태에서 `%TEMP%`의 변환 임시 파일을 한글·오피스가 읽는지가 핵심이다.
   - 끝나면 앱과 인증서를 모두 제거한다. 한글·엑셀·워드는 닫고 실행한다.
2. `tools/make_store_screenshots.py`는 창을 화면에 잠깐 띄운다(화면 밖에서는 글자가 깨져 찍힘). 다시 찍을 일이 있을 때만 참고.
3. `store-3.4.0`을 main에 병합. GitHub 초안 릴리즈 v3.4.0에 `pdf_helper_v3.4.0.exe`(`build.bat`)를 올리고, 푸시한 다음 바로 게시.
4. 그 커밋에서 `build.bat store` → `python tools/make_msix.py`로 제출용 MSIX를 만든다.
5. 파트너센터에서 업로드하고 `docs/store_listing.md` 문구 입력(검색 공개, 라이선스 조건란에 AGPL). 승인받은 뒤 '스토어에 제출'.
6. 게시되면 README의 다운로드 안내를 스토어 기준(`https://apps.microsoft.com/detail/9NCVDBMLP6H2`)으로 바꾼다. GitHub 릴리즈 주소는 유지.

## 이전 세션에서 한 일 (2026-12-05, v3.3.0)

구현 계획(`docs/superpowers/plans/2026-12-05-rewrite.md`)의 Task 1~12를 `rewrite` 브랜치에서 모두 구현하고 v3.3.0으로 올렸다. 이어서 **main에 병합하고 [v3.3.0을 릴리즈](https://github.com/2remind/pdf_helper/releases/tag/v3.3.0)했다**(2026-12-05). 게시된 exe를 내려받아 로컬 빌드와 같은 파일임을 확인했다.

- 기존 단일 파일을 `pdfh/`(화면 없는 처리)와 `pdfh/ui/`(화면)로 나눴다. 진입점은 `pdf_helper.py`.
- 자동 테스트 56개 → 137개. 모두 통과.
- 설치된 한글·엑셀·워드·파워포인트로 실제 변환을 확인했고, 끝난 뒤 남은 프로세스는 없었다.
- 전체 검토는 작성자(클로드) 스스로 했다. 별도 검토자는 쓰지 않았다.
  - 고친 것 1건: 사용자가 파워포인트를 쓰는 중에 PPT를 변환하면 그 파워포인트까지 꺼질 수 있었다(v3.2.0부터 있던 문제).

## 측정 결과 (개발 PC, Windows 11, 파이썬 3.14.3)

| 항목 | v3.2.0 | v3.3.0 |
|---|---|---|
| 빽빽한 300쪽 PDF: 가장 긴 화면 멈춤 | 3.89~4.00초 | 0.11~0.14초 |
| 빽빽한 300쪽 PDF: 다 불러오기 | 3.96~4.08초 | 0.54~0.60초 |
| 오피스·한글 파일 7개 변환 | 28.0 / 25.8초 | 14.7 / 13.5초 |
| exe 크기 | 65,411,104바이트 | 36,176,636바이트 (약 45% 감소) |
| 켜지는 시간 (평균) | 4.5~5.0초 | 3.6~3.7초 |

- 기존 코드와 같은 입력·같은 조작으로 대조한 11개 항목(합치기 전체·선택, 변환, 비식별화, 낱장, 이미지 3종, 압축 3단계)은 모두 같았다. 압축 결과 크기는 800,170 / 224,946 / 236,427바이트로 양쪽이 같다. 대조 도구는 커밋 "기존 코드와 결과를 대조하는 도구 추가"에 있다(기존 코드를 지우면서 함께 지움).
- exe 크기를 줄인 단계: customtkinter 자료만 넣기 65,416,583 → numpy·pandas 등 제외 43,785,757 → pywin32 화면 모듈 제외 40,727,108 → AVIF·WebP 제외 36,176,627.

## 구현하면서 정한 것 (틀렸다면 생기는 비용)

- 커밋의 공동 작성자 표기는 실제 작성 모델(Sonnet 5.5)로 했다. (표기 차이뿐)
- 서브에이전트를 쓰지 않아 전체 검토도 자체 검토다. (검토 강도가 약함)
- `Thumb`에 `rot` 값을 더했다. 크기만으로는 0°와 180°를 구분할 수 없다. (없음)
- 미리보기 일꾼은 0.5초 쉬면 문서를 닫는다. 원본 파일을 붙잡지 않기 위해서다. (선명한 그림을 다시 만들 때 한 번 더 열기)
- 한글은 한 번 켠 뒤 그 실행에 타입 정보를 붙인다. (타입 정보를 못 붙이면 없이 사용)
- pytest는 `--capture=sys`로 돌리고, 창을 못 만들면 건너뛰지 않고 실패한다. (화면 없는 PC에서는 실패)
- 쪽수를 아직 못 읽은 파일이 있을 때 저장·분리를 누르면 "파일을 읽는 중입니다"를 띄운다. (한 번 더 눌러야 함)
- 불러오는 중에도 쪽은 파일 목록 순서대로 붙인다. (없음)
- 칸을 배치하는 동안 미리보기 일꾼을 잠깐 쉬게 한다. (그동안 그림 만들기 지연)
- 비식별화 미리보기 문서는 파일 내용을 메모리에 읽어 연다. 원본을 붙잡지 않는다. (파일 크기만큼 메모리)
- 변환 결과 PDF는 모두 한 번 열어 본다. 암호·깨진 파일은 실패 목록으로 간다. (파일마다 한 번 더 열기)
- 변환 화면도 원본과 같은 이름으로는 저장하지 않는다. (안내창 하나)
- 새 미리보기 칸의 체크 상자 크기와 간격을 기존 화면에 맞췄다. (모양만)
- 손상된 오피스 파일의 오류 글은 기존처럼 COM 오류 원문이 나온다. (읽기 어려움)
- 암호 걸린 엑셀·워드의 대화상자는 막지 않았고 시험하지 않았다. 기존과 같다. (숨은 대화상자에서 기다릴 수 있음)
- 깨진 `.hwp`는 실제 한글로 시험하지 않았다. 다시 시도·종료 처리는 가짜 객체 테스트로만 확인했다. (한글이 대화상자에서 기다릴 수 있음)

## 미룬 사소한 문제 (2026-12-19에 모두 고침, 아직 릴리즈 전)

- 배율이 바뀌면 합치기 화면의 미리보기 칸을 바로 다시 그린다. 배율 변경은 CustomTkinter 배율값을 바꿔 시험했고, 배율이 다른 실제 모니터로는 확인하지 않았다.
- 낱장 분리 때 파일 목록의 원본과 이름이 겹치면 `_2`를 붙인다. 목록에 없는 같은 이름의 파일은 전처럼 덮어쓴다.
- 모든 파일의 변환이 실패하면 "PDF를 저장하지 못했습니다" 경고를 띄운다.

## 이 개발 PC의 참고 사항

- pywin32 타입 정보 캐시가 깨져 있다: `%TEMP%\gen_py\3.14\7D2B6F3C-1D95-4E0C-BF5A-5EE564186FBCx0x1x0` (빈 폴더, 2026-11-30 생성). 지우지 않았다. 이 상태에서 v3.2.0을 소스로 실행하면 한글 변환이 실패한다. v3.3.0은 성공한다.

## 다른 컴퓨터에서 이어서 하려면

```powershell
git -C C:\Dev pull
cd C:\Dev\pdf_helper
git fetch
git switch store-3.4.0
git pull
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

- 마지막 줄은 한글·엑셀이 설치된 PC에서 `141 passed`가 나와야 한다(없으면 해당 테스트는 건너뜀).
- exe 빌드: `build.bat`(GitHub용), `build.bat store`(스토어용). `dist/`는 커밋하지 않으므로 다시 빌드한다.
- 300쪽 성능 재기: `python tools/bench_organize.py`

### 묶은 exe 안에서 전체 기능 점검하기

한글·엑셀·워드를 모두 닫은 뒤, `tools/exe_smoke.py`를 `build.bat`과 같은 옵션의 콘솔 exe로 묶어 실행한다.

```powershell
python -m PyInstaller --noconfirm --clean --onefile --console --name smoke --paths "$PWD" --distpath build\smoke-dist --workpath build\smoke-work --specpath build\smoke-spec --add-data "$PWD\pdf_helper.ico;." --collect-data customtkinter --collect-all tkinterdnd2 --exclude-module pytest --exclude-module lxml --exclude-module numpy --exclude-module pandas --exclude-module openpyxl --exclude-module dateutil --exclude-module yaml --exclude-module psutil --exclude-module sqlite3 --exclude-module pydoc_data --exclude-module win32ui --exclude-module pywin --exclude-module win32uiole --exclude-module dde --exclude-module PIL._avif --exclude-module PIL.AvifImagePlugin --exclude-module PIL._webp --exclude-module PIL.WebPImagePlugin tools\exe_smoke.py
```

```powershell
$env:PYTHONUTF8 = '1'; .\build\smoke-dist\smoke.exe
```
