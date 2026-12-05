# pdfh

**Parent context:** `../AGENTS.md`  
**Generated:** 2026-12-06 · **Updated:** 2026-12-06

## Purpose
화면을 모르는 처리 모듈입니다. Tk를 아는 코드는 `ui/`에만 둡니다.

## Key Files
| File | 설명 |
|---|---|
| `common.py` | 공용 도우미(보고, 쪽 범위, PDF 열기, 렌더링) |
| `compose.py` | 쪽 목록으로 PDF 생성, 낱장 분리, 쪽 번호 |
| `compress.py` | 용량 줄이기 |
| `convert.py` | 이미지·오피스·한글 → PDF (COM) |
| `images.py` | PDF → 이미지 |
| `mask.py` | 비식별화 상자 상태와 삭제 저장 |
| `pagelist.py` | 합치기 화면의 쪽 목록 상태 |
| `thumbs.py` | 백그라운드 미리보기 일꾼 |
| `updater.py` | 새 버전 확인 |

## Subdirectories
| Directory | 설명 |
|---|---|
| `ui/` | 화면 (`ui/AGENTS.md`) |

## For AI Agents

### Working In This Directory
- 원본 파일은 바꾸지 않고 새 파일로 저장합니다.
- 비식별화는 도형을 덮는 것이 아니라 글자·그림·양식 값을 실제로 삭제해야 합니다.
- 변환할 때 사용자가 쓰고 있는 파워포인트를 끄지 않아야 합니다.
- 용량 줄이기 결과는 원본보다 커지지 않아야 합니다.
- 새 버전 확인은 인터넷이 안 되거나 응답이 이상하면 조용히 넘어가야 합니다.

## Dependencies

### External
- pymupdf, pillow, pywin32

## Manual Notes

이 제목 아래의 내용은 사람이 적은 것으로, 다시 생성할 때 보존합니다.
