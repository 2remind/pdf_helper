# Microsoft Store 등록 문구

파트너센터 제출 화면에 붙여 넣는 문구다. 값이 바뀌면(버전, 기능) 이 파일도 같이 고친다.

## 1. 제품 정보

| 항목 | 값 |
|---|---|
| 제품 이름(예약) | PDF 편집 도우미 (Store ID 9NCVDBMLP6H2) |
| 게시자 | 2remind |
| 카테고리 | 생산성 (Productivity) |
| 가격 | 무료 |
| 판매 시장 | 대한민국 |
| 검색 기능 | 공개 (스토어에서 검색됨) |
| 지원 언어 | 한국어 |
| 지원 연락처 | https://github.com/2remind/pdf_helper/issues |
| 웹사이트 | https://github.com/2remind/pdf_helper |
| 개인정보처리방침 URL | https://github.com/2remind/pdf_helper/blob/main/docs/privacy.md |
| 개인정보 접근·수집·전송 질문 | 예(사용자가 고른 문서를 읽으므로). 방침 URL을 함께 낸다 |
| 키워드 (최대 7개) | PDF, PDF 합치기, PDF 분리, PDF 변환, 비식별화, PDF 압축, 한글 PDF |

## 2. 짧은 설명

PDF 합치기·분리·회전·변환·비식별화·용량 줄이기를 파일을 끌어다 놓아 처리합니다. 파일을 외부로 보내지 않고 내 컴퓨터에서만 작업합니다.

## 3. 설명

PDF 작업을 내 컴퓨터에서 처리하는 프로그램입니다. 파일을 창에 끌어다 놓고 저장 버튼을 누르면 되며, 원본은 바꾸지 않고 항상 새 파일을 만듭니다. 파일을 인터넷으로 보내지 않습니다.

■ 주요 기능
- 합치기·분리·회전: 모든 쪽을 미리 보며 순서를 바꾸고, 필요 없는 쪽을 빼고, 선택한 쪽만 저장하거나 낱장으로 나눕니다. 쪽 번호를 넣을 수 있습니다.
- PDF로 변환: PDF·이미지·한글·엑셀·워드·파워포인트 파일을 하나의 PDF로 합칩니다.
- 비식별화: 가릴 곳을 네모로 그리면 그 자리의 글자·그림을 실제로 삭제합니다. 복구할 수 없으니 원본을 보관하세요.
- 이미지 변환: PDF의 쪽을 jpg·png·bmp 이미지로 저장합니다.
- 용량 줄이기: 세 단계 중에서 골라 PDF 크기를 줄입니다.

■ 화면
왼쪽 아래 버튼으로 화면 밝기(시스템 설정·밝게·어둡게)를 바꿀 수 있습니다.

■ 알아두실 점
- 한글·오피스 파일 변환에는 해당 프로그램(한컴오피스 한글, Microsoft Office)이 설치되어 있어야 합니다. 그 밖의 기능은 다른 프로그램 없이 동작합니다.
- 암호가 걸린 PDF는 처리할 수 없습니다.

■ 오픈소스
이 프로그램은 GNU AGPL-3.0 으로 배포하는 자유 소프트웨어입니다. 이 버전의 소스코드:
https://github.com/2remind/pdf_helper/releases/tag/v3.5.0

## 4. 새로운 기능

버전 3.5.0 (`docs/change.md`의 해당 버전 내용을 옮겨 쓴다.)

> • 화면을 새로 디자인했습니다. 흰 바탕의 서식 모양으로 바꾸고, 화면마다 주 작업 버튼 하나를 강조했습니다.
> • 화면 밝기 버튼을 추가했습니다. 왼쪽 아래 버튼으로 시스템 설정·밝게·어둡게 중에서 고릅니다.
> • 아이콘을 새로 바꿨습니다.
> • 손상된 일부 PDF를 합치거나 나눠 저장할 때 프로그램이 멈추던 문제를 고쳤습니다.
> • 이미지 변환에서 DPI에 0이나 음수를 넣으면 안내합니다.
> • 설정 파일이 손상되어도 프로그램이 켜지도록 보완했습니다.
> • 미리보기 크기 조절 손잡이가 모래시계 모양으로 보이던 것을 고쳤습니다.

## 5. 추가 사용 조건 (License terms)

스토어의 표준 사용 조건 대신 AGPL 을 적용하기 위해 아래를 넣는다.

> 이 프로그램은 GNU Affero General Public License v3.0 (AGPL-3.0)에 따라 사용 허가됩니다. 전문: https://www.gnu.org/licenses/agpl-3.0.html 소스코드: https://github.com/2remind/pdf_helper/releases/tag/v3.5.0

저작권 표시: `© 2026 2remind`

## 6. 스크린샷

`images/store/` 의 PNG(1366×768 이상). 화면의 문서는 점검용으로 지어낸 것이다. 만드는 법은 `tools/make_store_screenshots.py` 머리말을 본다.

## 7. 인증 참고사항

> No account or server is needed. Drag any PDF files onto the window, rearrange or rotate the page previews, then press the Save button (저장) to write a new PDF. Converting Hangul/Office documents requires those applications to be installed; all other features work on their own. The button at the bottom-left switches the screen theme (system / light / dark). The app makes no network connections.

## 8. runFullTrust 기능 사유 (500자 이내)

> Win32 desktop app (Python, packaged with PyInstaller) packaged as MSIX; runFullTrust is required to run the exe. It reads only the files the user adds and writes new files where the user chooses. It uses COM to drive locally installed Hangul/Microsoft Office when the user converts those documents. No network connections.

## 9. 연령 등급 설문 (IARC)

생산성 앱이라 모든 항목에 "아니오"로 답한다. 예상 등급은 전체 이용가(3+).

## 10. 제출 전 확인 (3.5.0)

- [x] 제품 이름 예약(2026-12-19, Store ID 9NCVDBMLP6H2), `msix/identity.json` 입력
- [ ] GitHub v3.5.0 릴리즈 게시 (AGPL 소스 안내 주소가 열려야 한다)
- [ ] 커밋·푸시한 코드에서 `build.bat` → `python tools/make_msix.py`
- [ ] 점검용 MSIX 설치 점검(`--test`, 인증서 등록 전 사용자 확인)
- [ ] '새로운 기능', 설명, 추가 사용 조건의 소스코드 주소, 인증 참고사항, 스크린샷 3장 갱신
