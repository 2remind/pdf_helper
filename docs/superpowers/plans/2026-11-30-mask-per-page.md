# PDF 비식별화 쪽별 편집 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 비식별화 화면에서 상자를 눌러 빼고 다시 넣으며, 모든 쪽 공통 영역에 쪽별 예외와 전용 상자를 더할 수 있게 한다.

**Architecture:** 상자 상태(공통·전용·예외)는 화면을 모르는 `MaskBoxes` 클래스가 갖는다. `MaskPage`는 그 상태를 그리고 마우스·키 입력을 전달하며, 저장 함수 `mask_pdf`는 `MaskBoxes`에서 쪽마다 켜진 사각형을 받아 지운다.

**Tech Stack:** Python, CustomTkinter, tkinter Canvas, PyMuPDF, Pillow, pytest (새 실행 라이브러리 없음)

**Spec:** `docs/superpowers/specs/2026-11-30-mask-per-page-design.md`

## Global Constraints

- 작업 폴더는 `pdf_helper` 저장소. 첫 커밋 전에 `main`에서 `feature/mask-per-page` 브랜치를 만든다. 푸시·릴리즈는 하지 않는다.
- 프로그램 코드는 `pdf_helper.py` 단일 파일, 새 라이브러리 없음.
- 상자 좌표는 화면에 보이는 쪽 크기에 대한 비율 `(x0, y0, x1, y1)` (0~1). 회전한 쪽은 지금처럼 `derotation_matrix`로 되돌린다.
- 코드 안의 쪽 번호는 0부터, 화면·메시지의 쪽 번호는 1부터.
- 4px 이하로 움직이면 누르기. 가로·세로 중 하나가 6px 미만인 끌기는 무시.
- 테두리: 공통 상자 `#D92D20`(번호 표시), 쪽 전용 상자 `#175CD3`, 꺼진 상자 `#667085` 점선·칠 없음. 켜진 상자는 `stipple="gray50"`, `결과처럼 보기`에서는 검은색 꽉 채움. 선택한 상자는 굵게.
- 안내 문구: `상자 누르기: 빼기·다시 넣기 · 빈 곳 끌기: 새 상자 · Delete: 선택한 상자 삭제`
- 버튼·표시 문구: `모든 쪽 공통`, `쪽별 편집`, `◀ 이전`, `다음 ▶`, `결과처럼 보기`, `마지막 영역 취소`, `영역 모두 지우기`, `이 쪽 수정 되돌리기`, `비식별화하여 저장`
- 모든 쪽을 열어 보지 않아도 저장할 수 있다.
- 시험에는 가상 데이터만 쓴다.
- 커밋 메시지는 저장소의 한국어 관례를 따르고 끝에 `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`를 붙인다.

## Review Focus

1. **불러온 뒤 원본 파일이 바뀌어 쪽수가 달라짐** → 쪽별 수정이 엉뚱한 쪽에 가지 않도록 저장하지 않고 다시 불러오라고 알린다. (Task 2)
2. **쪽 번호 칸에 빈 값·글자·0·범위 밖 숫자** → 오류 없이 범위 안으로 맞추거나 현재 쪽 번호를 되돌려 쓴다. (Task 3)
3. **끌기 도중 PageUp/PageDown·모드 전환** → 끌기를 취소한다. 다른 쪽에 상자가 생기지 않는다. (Task 3)
4. **다른 메뉴를 보거나 쪽 번호 칸에서 Delete** → 상자를 지우지 않는다. (Task 3)
5. **가린 곳 없는 쪽이 아주 많음** → 완료 메시지의 쪽 번호는 범위로 묶고 길면 줄인다. (Task 2)

## 설계에 없던 추가 항목 (승인 필요)

현재 3.1.1은 가릴 영역 아래의 **입력 양식(폼) 값을 지우지 못한다.** 가상 PDF로 확인했다: 저장 후에도 값이 보이고 글자로 추출된다.
Task 2에서 함께 고친다. 빼려면 `test_form_field_value_is_removed`와 해당 구현을 제외한다.

## File Structure

| 파일 | 책임 |
|---|---|
| `pdf_helper.py` (수정) | `MaskBox`·`MaskBoxes`·`format_pages` 추가, `MaskPage` 변경, 머리 설명·버전 |
| `tests/conftest.py`, `pytest.ini` (새로) | 저장소 루트를 import 경로에 추가 |
| `tests/test_mask_boxes.py` (새로) | 상자 상태 |
| `tests/test_mask_pdf.py` (새로) | 저장 결과 |
| `tests/test_mask_page.py` (새로) | 화면 조작 |

---

### Task 1: 상자 상태 `MaskBoxes`

**Files:**
- Modify: `pdf_helper.py` (`class MaskPage` 바로 앞에 추가)
- Create: `pytest.ini`, `tests/conftest.py`, `tests/test_mask_boxes.py`
- Modify: `requirements.txt` (`# 시험용` 아래 `pytest`)

**Interfaces:**
- Produces:

```python
@dataclass(eq=False)          # 객체 자체를 dict 키로 씁니다.
class MaskBox:
    rect: tuple[float, float, float, float]
    page: int | None = None   # None 이면 공통 상자
    on: bool = True

class MaskBoxes:
    common: list[MaskBox]
    own: dict[int, list[MaskBox]]                 # 쪽 -> 전용 상자
    overrides: dict[int, dict[MaskBox, bool]]     # 쪽 -> {공통 상자: 그 쪽의 켜짐}
    # page 인자: None 은 '모든 쪽 공통' 화면, 정수는 '쪽별 편집'의 그 쪽
    def add(self, rect, page=None) -> MaskBox
    def boxes_on(self, page) -> list[MaskBox]     # None: 공통만, 정수: 공통 + 그 쪽 전용
    def is_on(self, box, page) -> bool
    def toggle(self, box, page) -> None
    def delete(self, box) -> None                 # 공통 상자면 관련 예외도 삭제
    def hit(self, x, y, page) -> MaskBox | None   # x, y 는 비율, 경계 포함
    def undo_last(self, page) -> MaskBox | None   # None: 마지막 공통, 정수: 그 쪽의 마지막 전용
    def reset_page(self, page: int) -> None
    def clear(self) -> None
    def edited_pages(self) -> list[int]           # 예외나 전용 상자가 있는 쪽, 오름차순
    def active_rects(self, page: int) -> list[tuple]
```

- [ ] **Step 1: 시험 준비와 실패하는 시험**

`pytest.ini`는 `testpaths = tests`, `conftest.py`는 저장소 루트를 `sys.path`에 넣는다.

```python
from pdf_helper import MaskBoxes

A, B, C = (0.1, 0.1, 0.3, 0.3), (0.5, 0.5, 0.9, 0.9), (0.6, 0.1, 0.8, 0.2)

def test_common_box_applies_to_every_page():
    m = MaskBoxes(); m.add(A)
    assert m.active_rects(0) == [A] and m.active_rects(7) == [A]

def test_page_toggle_affects_only_that_page():
    m = MaskBoxes(); a = m.add(A)
    m.toggle(a, 2)
    assert m.active_rects(2) == [] and m.active_rects(1) == [A]
    assert m.is_on(a, None) and m.edited_pages() == [2]

def test_toggle_back_removes_exception():
    m = MaskBoxes(); a = m.add(A)
    m.toggle(a, 2); m.toggle(a, 2)
    assert m.edited_pages() == []

def test_common_changes_keep_exceptions_and_own_boxes():
    m = MaskBoxes(); a = m.add(A); m.toggle(a, 2); m.add(C, 2)
    m.add(B)
    assert m.active_rects(2) == [B, C]
    m.toggle(a, None); m.toggle(a, None)
    assert m.active_rects(2) == [B, C] and m.active_rects(0) == [A, B]

def test_exception_survives_common_off_and_can_turn_page_on():
    m = MaskBoxes(); a = m.add(A); m.toggle(a, 1)      # 1 끔
    m.toggle(a, None)                                  # 공통도 끔
    m.toggle(a, 1)                                     # 1만 켬
    assert m.active_rects(1) == [A] and m.active_rects(0) == []

def test_delete_common_removes_exceptions():
    m = MaskBoxes(); a = m.add(A); m.toggle(a, 3)
    m.delete(a)
    assert m.common == [] and m.edited_pages() == []

def test_delete_own_box():
    m = MaskBoxes(); c = m.add(C, 4); m.delete(c)
    assert m.active_rects(4) == [] and m.edited_pages() == []

def test_hit_prefers_smallest_on_box_then_smallest():
    m = MaskBoxes()
    big, small = m.add((0, 0, 1, 1)), m.add((0.4, 0.4, 0.6, 0.6), 0)
    assert m.hit(0.5, 0.5, 0) is small
    assert m.hit(0.5, 0.5, None) is big          # 공통 화면에서는 전용 상자가 안 잡힘
    m.toggle(small, 0); assert m.hit(0.5, 0.5, 0) is big
    m.toggle(big, 0);   assert m.hit(0.5, 0.5, 0) is small
    assert MaskBoxes().hit(0.5, 0.5, 0) is None

def test_undo_last_and_reset_page():
    m = MaskBoxes(); a = m.add(A); b = m.add(B); c = m.add(C, 1); m.toggle(a, 1)
    assert m.undo_last(1) is c and m.undo_last(1) is None
    m.add(C, 1); m.reset_page(1)
    assert m.active_rects(1) == [A, B]
    assert m.undo_last(None) is b
    m.clear(); assert m.common == [] and m.edited_pages() == []
```

- [ ] **Step 2: 실패 확인** — `python -m pytest tests/test_mask_boxes.py -q` → `ImportError: cannot import name 'MaskBoxes'`

- [ ] **Step 3: `MaskBox`, `MaskBoxes` 구현**

`toggle(box, 정수)`가 공통 상자일 때: 새 값 = `not is_on(box, page)`. 새 값이 `box.on`과 같으면 예외를 지우고, 다르면 저장한다. 빈 `overrides`/`own` 항목은 남기지 않는다.

- [ ] **Step 4: 통과 확인** — 같은 명령 → 9 passed
- [ ] **Step 5: 커밋** — `git add pytest.ini tests requirements.txt pdf_helper.py` / `비식별화 상자 상태(공통·쪽별 예외) 추가`

---

### Task 2: 쪽별 저장과 결과 안내

**Files:**
- Modify: `pdf_helper.py` (`MaskPage.mask_pdf`, `MaskPage.run`, `format_pages` 추가)
- Test: `tests/test_mask_pdf.py`

**Interfaces:**
- Consumes: `MaskBoxes.active_rects(page)`
- Produces:
  - `format_pages(numbers: list[int], limit: int = 20) -> str` — 1부터 센 오름차순 번호를 `"2, 4-7"`로 묶는다. 묶음이 `limit`개를 넘으면 앞 `limit`개 뒤에 `" 외"`.
  - `MaskPage.mask_pdf(src, dst, boxes: MaskBoxes, report, busy, expected_pages: int | None = None) -> tuple[int, list[int]]` — `(전체 쪽수, 가린 곳이 없는 쪽 번호(1부터))`. 쪽수가 `expected_pages`와 다르면 `ValueError`(문구에 `다시 불러와`)를 내고 파일을 만들지 않는다.
- 이 Task가 끝나는 시점의 `run()`은 기존 `self.rects`를 임시 `MaskBoxes`로 옮겨 호출한다. Task 3에서 `self.boxes`로 바꾼다.

- [ ] **Step 1: 실패하는 시험**

도우미 `make(path, pages=3, rotation=0, size=(600, 800))`는 각 쪽의 보이는 왼쪽 위에 `SECRET{n}`, 아래쪽에 `KEEP{n}` 글자를 넣는다. `save(src, dst, boxes, **kw)`는 `report`/`busy`에 빈 함수를 넘긴다. `TOP = (0, 0, 1, 0.5)`.

```python
def test_common_box_with_page_exception(tmp_path):
    # TOP 공통, 2쪽(index 1)만 끔
    assert result == (3, [2])
    assert ["SECRET" in t for t in texts] == [False, True, False]
    assert all(f"KEEP{i+1}" in t for i, t in enumerate(texts))

def test_own_box_only_on_its_page(tmp_path):
    # TOP 을 index 2 전용으로
    assert result == (3, [1, 2]) and ["SECRET" in t for t in texts] == [True, True, False]

@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_rotated_page_uses_visible_position(tmp_path, rotation):
    # 눈에 보이는 위쪽 절반을 가리면 SECRET1 은 사라지고 KEEP1 은 남음

def test_mixed_page_sizes(tmp_path):
    # 600x800 과 800x400 두 쪽, 공통 TOP → 둘 다 SECRET 삭제, KEEP 유지

def test_page_count_changed_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="다시 불러와"):
        save(src, dst, boxes, expected_pages=2)      # 실제 3쪽
    assert not os.path.exists(dst)

def test_form_field_value_is_removed(tmp_path):
    # 텍스트 입력칸 값 FAKESECRET 위를 가림
    assert list(out[0].widgets()) == []
    assert "FAKESECRET" not in out[0].get_text()
    # 모든 xref 의 객체·스트림에도 값이 없음

def test_form_field_outside_box_is_kept(tmp_path):
    assert [w.field_value for w in out[0].widgets()] == ["FAKESECRET"]

def test_format_pages():
    assert format_pages([2]) == "2"
    assert format_pages([2, 4, 5, 6, 7, 9]) == "2, 4-7, 9"
    assert format_pages(list(range(1, 100, 2)), limit=3) == "1, 3, 5 외"
```

- [ ] **Step 2: 실패 확인** — `python -m pytest tests/test_mask_pdf.py -q` → FAIL
- [ ] **Step 3: 구현**

- 켜진 사각형이 없는 쪽은 주석 삭제·교정을 건너뛴다.
- 입력칸: `list(page.widgets())`를 먼저 만든 뒤 `widget.rect`가 지울 영역과 겹치면 `page.delete_widget(widget)`. 주석 삭제처럼 `except`로 삼키지 않는다(실패하면 저장도 실패해야 함).
- `run()`: 모든 쪽의 켜진 사각형이 없으면 대화상자를 띄우기 전에 `가릴 영역이 없습니다.` 안내. 스레드에는 `copy.deepcopy`한 상자를 넘긴다.
- 완료 문구: `{전체}쪽 중 {적용}쪽에 비식별화를 적용했습니다.\n가려진 부분의 내용은 파일에서 삭제되었습니다.` 빠진 쪽이 있으면 `\n\n가린 곳이 없는 쪽: {format_pages(...)}`.

- [ ] **Step 4: 통과 확인** — `python -m pytest -q` → 전부 PASS
- [ ] **Step 5: 커밋** — `비식별화 저장을 쪽별 상자에 맞추고 입력 양식 값도 삭제`

---

### Task 3: 비식별화 화면

**Files:**
- Modify: `pdf_helper.py` (`MaskPage`)
- Test: `tests/test_mask_page.py`

**Interfaces:**
- Consumes: Task 1의 `MaskBoxes`, Task 2의 `mask_pdf`
- Produces (`MaskPage`):
  - 상태: `boxes: MaskBoxes`, `per_page: bool`, `index: int`, `page_count: int`, `selected: MaskBox | None`, `view: (x, y, 가로, 세로) | None`
  - `target -> int | None` (property): 쪽별 편집이면 `index`, 아니면 `None`
  - `load(p=None)`, `set_mode(per_page: bool)`, `go(index: int)`, `jump()` (쪽 번호 칸 Enter)
  - `_press(event)`, `_motion(event)`, `_release(event)` — `event.x`, `event.y`만 사용
  - `delete_selected()`, `undo_rect()`, `clear_rects()`
  - 위젯: `mode_switch`, `page_entry`, `solid`(BooleanVar), `clear_button`, `info`

- [ ] **Step 1: 실패하는 시험**

fixture: 모듈에서 한 번 `pdf_helper.check_for_update_async`를 빈 함수로 바꾸고 `App()`을 만든다(`TclError`면 skip). 시험마다 `show("mask")`, `update()`, 3쪽 가상 PDF를 `load`. 도우미 `drag(page, a, b)`는 비율 좌표를 `view`로 화면 좌표로 바꿔 `_press`/`_motion`/`_release`를 부르고, `click(page, a)`는 같은 점에서 누르고 뗀다. `messagebox`는 monkeypatch로 기록만 한다.

```python
def test_load_starts_in_common_mode_page_one(page)
    # per_page False, index 0, page_count 3, 상자 없음
def test_drag_adds_common_box_and_click_toggles(page)
    # drag → common 1개; click 안쪽 → on False; 다시 → True; selected 는 그 상자
def test_small_drag_ignored_and_empty_click_deselects(page)
def test_drag_starting_on_box_makes_new_box(page)
def test_per_page_click_and_own_box(page)
    # set_mode(True); go(1); 공통 click → active_rects(1)==[] 이고 (0)은 유지; drag → own[1] 1개
def test_delete_in_per_page_mode_keeps_common(page)
    # 공통 선택 후 delete_selected → 남아 있고 info 에 안내; 전용 선택 후 → 삭제
def test_delete_in_common_mode_removes_box(page)
def test_mode_switch_keeps_edits_and_returns_to_page_one_view(page)
    # 공통 모드에서는 target None, 그리는 쪽 0; 다시 쪽별로 가면 보던 index 유지
def test_second_button_by_mode(page)
    # 쪽별: 글자 '이 쪽 수정 되돌리기', 그 쪽만 초기화
    # 공통: 글자 '영역 모두 지우기', 쪽별 수정이 있으면 askyesno; False 면 유지, True 면 전부 삭제
def test_undo_by_mode(page)
@pytest.mark.parametrize("text, expected", [("3", 2), ("0", 0), ("99", 2), ("", 1), ("abc", 1)])
def test_page_jump_clamps(page, text, expected)    # index 1 에서 시작, 칸에는 index+1 이 다시 표시됨
def test_page_change_cancels_drag(page)
    # _press → go(2) → _release : 상자 없음. set_mode 도 동일
def test_delete_key_ignored_when_hidden_or_in_entry(page)
    # 다른 메뉴 show 상태, 그리고 page_entry 에 focus 인 상태에서 키 처리 함수 호출 → 상자 유지
def test_new_file_resets(page)
def test_run_with_nothing_on_shows_message_without_dialog(page)
def test_info_lists_edited_pages(page)             # "공통 1개 · 쪽별 수정: 2쪽"
def test_preview_failure_blocks_editing(page)      # 파일을 지운 뒤 go(2): view None, 끌어도 상자 없음
```

- [ ] **Step 2: 실패 확인** — `python -m pytest tests/test_mask_page.py -q` → FAIL
- [ ] **Step 3: 화면 구현**

- 배치: 파일 선택 줄 아래에 도구 줄(`CTkSegmentedButton` 모드, 이전·쪽 번호 칸·`/ N쪽`·다음, `결과처럼 보기`), 미리보기, 안내 문구, 상태, 아래 버튼 줄. 쪽 이동 위젯은 공통 모드에서 비활성.
- 화면 설명문 2줄을 새 동작에 맞게 바꾼다(삭제는 복구 불가라는 문장은 유지).
- 쪽 그림은 `_page_image(index)`가 필요할 때 파일을 열어 만들고 최근 6쪽을 기억한다. `load`에서 비운다. 기존 `PREVIEW_DPI`, `PREVIEW_MAX_SIDE` 사용. 실패하면 `view = None`과 `쪽 그림을 만들지 못했습니다.`
- 누른 위치가 그림 밖이면 지금처럼 그림 안으로 제한한다.
- `go`, `set_mode`, `load`는 끌기 상태와 `selected`를 지운다.
- 키: 최상위 창에 `<Delete>`, `<Prior>`, `<Next>`를 `add="+"`로 연결하고 `winfo_viewable()`이 아니거나 초점이 입력칸이면 무시(`FileList.on_delete_key`와 같은 방식). 캔버스를 누르면 캔버스에 초점을 준다.
- `self.rects`, `base_img`는 없앤다. 새 파일을 불러오면 `결과처럼 보기`도 끈다.

- [ ] **Step 4: 통과 확인** — `python -m pytest -q` → 전부 PASS
- [ ] **Step 5: 커밋** — `비식별화 화면에 상자 선택·해제와 쪽별 편집 추가`

---

### Task 4: 실행 확인, 버전 3.2.0, 문서

**Files:**
- Modify: `pdf_helper.py` (머리 설명의 3번 항목, `CURRENT_VERSION = "3.2.0"`), `version.json`, `README.md`, `docs/change.md`, `images/screenshot.png`

**Interfaces:** Consumes: Task 1~3의 완성된 화면

- [ ] **Step 1: 실제 실행 확인** — 가상 3쪽 PDF로 앱을 띄워 끌기·누르기·Delete·모드 전환·PageDown·번호 이동·저장을 거치고, 창을 최소 크기 `1100x680`으로 줄여 버튼과 미리보기가 잘리지 않는지 화면을 캡처해 확인한다.
- [ ] **Step 2: 문서** — README 3번 기능 설명을 조작 표와 함께 고치고 현재 버전·exe 예시를 3.2.0으로. `change.md` 맨 위에 v3.2.0 행. `version.json`의 `version`과 `notes`.
- [ ] **Step 3: 스크린샷** — 기존 `images/screenshot.png`를 열어 어느 화면인지 보고, 비식별화 화면이거나 바뀐 부분이 보일 때만 같은 크기로 다시 만든다.
- [ ] **Step 4: 확인** — `python -m pytest -q` PASS, `git diff --stat`에 의도한 파일만.
- [ ] **Step 5: 커밋** — `v3.2.0: 비식별화 상자 선택·해제와 쪽별 편집` (설계·계획 문서 포함). 푸시하지 않는다.
