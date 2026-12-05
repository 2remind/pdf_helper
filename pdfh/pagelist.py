"""합치기 화면의 쪽 목록 상태 (순서·선택·회전·끌어 옮기기). 화면은 모릅니다."""
from dataclasses import dataclass

from pdfh.common import parse_pages
from pdfh.compose import PageRef


@dataclass(eq=False)          # 객체 자체로 구분합니다.
class PageItem:
    path: str                 # 원본 파일
    no: int                   # 원본의 몇 번째 쪽 (0부터)
    rot: int = 0              # 시계 방향 회전 각도 (0/90/180/270)
    checked: bool = False


class PageList:
    """items 의 순서가 곧 저장될 쪽 순서입니다."""

    def __init__(self):
        self.items: list[PageItem] = []

    def append_file(self, path, count):
        added = [PageItem(path, i) for i in range(count)]
        self.items += added
        return added

    def remove_files(self, paths):
        removed = [e for e in self.items if e.path in paths]
        self.items = [e for e in self.items if e.path not in paths]
        return removed

    def reset(self, order, counts):
        """파일 순서대로 모든 쪽을 처음 상태(회전·선택 없음)로 다시 배열합니다."""
        self.items = []
        for path in order:
            self.append_file(path, counts.get(path, 0))

    def is_edited(self, order, counts):
        """파일 순서가 order 일 때의 기본 배열과 달라졌는지 (옮김·삭제·회전)"""
        default = [(p, i) for p in order for i in range(counts.get(p, 0))]
        return default != [(e.path, e.no) for e in self.items] or any(e.rot for e in self.items)

    def set_all(self, flag):
        for e in self.items:
            e.checked = flag

    def select_range(self, text):
        """'1-3,5' 에 적은 순서 번호만 선택합니다. 잘못 적으면 ValueError."""
        chosen = parse_pages(text, len(self.items))
        for i, e in enumerate(self.items):
            e.checked = i in chosen

    def checked(self):
        return [e for e in self.items if e.checked]

    def move_checked(self, step):
        """선택한 쪽을 한 칸 앞(-1)이나 뒤(+1)로 옮깁니다. 끝에 닿아 있으면 False."""
        index = [i for i, e in enumerate(self.items) if e.checked]
        edge = 0 if step < 0 else len(self.items) - 1
        if not index or edge in index:
            return False
        items = self.items
        for i in (index if step < 0 else reversed(index)):
            items[i], items[i + step] = items[i + step], items[i]
        return True

    def rotate_checked(self, delta):
        chosen = self.checked()
        for e in chosen:
            e.rot = (e.rot + delta) % 360
        return len(chosen)

    def delete_checked(self):
        removed = self.checked()
        self.items = [e for e in self.items if not e.checked]
        return removed

    def drag_group(self, item):
        """item 을 끌 때 함께 움직이는 칸들."""
        chosen = self.checked()
        return chosen if item.checked and len(chosen) > 1 else [item]

    def drop(self, group, dragged, onto):
        """group 을 빼고, onto 의 앞(위로 끌었을 때)이나 뒤(아래로)에 한 덩어리로 끼워 넣습니다."""
        if onto in group:
            return False
        down = self.items.index(onto) > self.items.index(dragged)
        rest = [e for e in self.items if e not in group]
        position = rest.index(onto) + down
        rest[position:position] = group
        self.items = rest
        return True

    def refs(self, only_checked):
        return [PageRef(e.path, e.no, e.rot) for e in self.items if e.checked or not only_checked]
