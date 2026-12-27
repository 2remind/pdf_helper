# 3.5.0 릴리즈 준비 (2026-12-27)

> 끝난 구현 계획서는 2026-12-27에 지웠습니다. 필요하면 git 기록에서 꺼냅니다.

- 버전·문서·화면 사진·라이선스 고지를 갱신했다. 제출과 GitHub 릴리즈는 아직 하지 않았다. 순서: push → GitHub v3.5.0 릴리즈(정보 창의 소스코드 주소) → 스토어 제출.
- 릴리즈 전 점검에서 고친 것: 손상된 PDF를 합치거나 나눌 때 멈춤, DPI 0·음수, 지나치게 겹친 설정 JSON, 미리보기 크기 손잡이 모양, `test_real_hwp`의 준비 코드(제품 결함 아님).
- 고치지 않고 남긴 것(설계를 정해야 함):
  - 비식별화: 태그 PDF의 `ActualText`·`Alt`에 같은 글이 있으면 파일에 남는다. 책갈피·문서 정보·첨부 파일도 지우지 않는다.
  - 저장 중 디스크가 가득 차면, 덮어쓰기로 고른 기존 파일이 깨진 채 남는다(원본은 안전). 임시 파일에 쓰고 바꿔치기하면 막을 수 있다.
  - 한글 대체 저장 방법(`HParameterSet`)은 한글 형식 정보가 등록되지 않은 PC에서 쓸 수 없다(기본 저장 방법은 동작).

---

# 화면 디자인 새 모양 (2026-12-27, 다음 릴리즈에 반영)

- 설계서: 작업 폴더(`C:\Dev`)의 `docs/specs/2026-12-27-screen-design.md`. 직각·흰 바탕·1px 선·강조색 하나의 서식 화면으로 바꾸고, 화면 밝기 버튼(시스템 설정·밝게·어둡게)을 넣었다.
- 스토어에 게시된 버전에는 아직 없다. 릴리즈할 때 README의 화면 설명(버튼 이름)과 `images/` 화면 사진을 함께 고친다.
- 확인하지 못한 것: 실제 마우스 끌어다 놓기, 실제 150% 모니터(배율 값으로 흉내), 실행 중 Windows 밝기를 실제로 바꾸는 것, exe·MSIX 빌드.
- `tools/make_store_screenshots.py`는 PC의 밝기를 따라가므로, 사진을 찍기 전에 밝게로 둔다.

---

# 진행 상황 (2026-12-20)

## 지금 상태: Microsoft Store 게시됨 (v3.4.1, 2026-12-21 승인 확인)

- 2026-12-20 제출. 인증을 통과하면 바로 게시되도록 설정했다(검색에 노출, 대한민국, 무료). Store ID `9NCVDBMLP6H2`.
- [GitHub 릴리즈 v3.4.1](https://github.com/2remind/pdf_helper/releases/tag/v3.4.1) 게시 완료.
- 새 버전 확인 기능과 스토어용 별도 빌드는 없앴다. 빌드는 `build.bat` 하나다.
- 3.4.1 패키지의 설치 상태 점검은 하지 않았다(3.4.0 설치 점검은 통과).

### 남은 것
없음. 승인 뒤 README의 다운로드 안내를 스토어 주소(`https://apps.microsoft.com/detail/9NCVDBMLP6H2`)로 바꿨다. `version.json`은 2026-12-26에 없앴다.

## 이전 세션에서 한 일 (2026-12-05, v3.3.0)

구현 계획(`docs/plans/2026-12-05-rewrite.md`)의 Task 1~12를 `rewrite` 브랜치에서 모두 구현하고 v3.3.0으로 올렸다. 이어서 **main에 병합하고 [v3.3.0을 릴리즈](https://github.com/2remind/pdf_helper/releases/tag/v3.3.0)했다**(2026-12-05). 게시된 exe를 내려받아 로컬 빌드와 같은 파일임을 확인했다.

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
git pull
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

- 마지막 줄은 한글·엑셀이 설치된 PC에서 `136 passed`가 나와야 한다(없으면 해당 테스트는 건너뜀).
- exe 빌드는 `build.bat`. `dist/`는 커밋하지 않으므로 다시 빌드한다.
- 300쪽 성능 재기: `python tools/bench_organize.py`

### 묶은 exe 안에서 전체 기능 점검하기

한글·엑셀·워드를 모두 닫은 뒤, `tools/exe_smoke.py`를 `build.bat`과 같은 옵션의 콘솔 exe로 묶어 실행한다.

```powershell
python -m PyInstaller --noconfirm --clean --onefile --console --name smoke --paths "$PWD" --distpath build\smoke-dist --workpath build\smoke-work --specpath build\smoke-spec --add-data "$PWD\pdf_helper.ico;." --collect-data customtkinter --collect-all tkinterdnd2 --exclude-module pytest --exclude-module lxml --exclude-module numpy --exclude-module pandas --exclude-module openpyxl --exclude-module dateutil --exclude-module yaml --exclude-module psutil --exclude-module sqlite3 --exclude-module pydoc_data --exclude-module win32ui --exclude-module pywin --exclude-module win32uiole --exclude-module dde --exclude-module PIL._avif --exclude-module PIL.AvifImagePlugin --exclude-module PIL._webp --exclude-module PIL.WebPImagePlugin tools\exe_smoke.py
```

```powershell
$env:PYTHONUTF8 = '1'; .\build\smoke-dist\smoke.exe
```
