"""쪽 목록으로 새 PDF 만들기, 낱장 분리, 쪽 번호 찍기."""
import os
from dataclasses import dataclass

import pymupdf

from pdfh.common import open_pdf


@dataclass(frozen=True)
class PageRef:
    """저장할 쪽 하나."""
    path: str       # 원본 파일
    no: int         # 원본의 몇 번째 쪽 (0부터)
    rot: int = 0    # 더 돌릴 각도 (시계 방향 0/90/180/270)


def stamp_page_numbers(doc, numbers=None, total=None):
    """PDF의 각 쪽 아래쪽 가운데에 '번호/전체쪽수' 글자를 찍습니다. (저장 직전의 새 PDF에만 사용)
    - numbers: 각 쪽에 찍을 번호 목록. 비워 두면 1, 2, 3... 순서대로 찍습니다.
    - total  : '/' 뒤에 찍을 전체 쪽수. 비워 두면 이 PDF의 전체 쪽수를 씁니다.
    회전된 쪽도 화면에서 보이는 방향 기준으로 바르게 읽히도록 위치와 방향을 맞춥니다."""
    total = total or doc.page_count
    for i, page in enumerate(doc):
        no = numbers[i] if numbers else i + 1
        text = f"{no}/{total}"
        rect = page.rect                                    # 화면에 보이는 쪽의 크기
        size = max(8.0, min(rect.width, rect.height) / 60)  # 쪽 크기에 비례한 글자 크기 (A4 약 10pt)
        width = pymupdf.get_text_length(text, fontname="helv", fontsize=size)
        # 화면에서 본 '아래쪽 가운데' 위치 -> 회전되지 않은 원래 좌표로 변환
        visible = pymupdf.Point((rect.width - width) / 2, rect.height - size * 1.8)
        point = visible * page.derotation_matrix
        page.insert_text(point, text, fontname="helv", fontsize=size,
                         rotate=page.rotation, color=(0.2, 0.2, 0.2), overlay=True)


def _open_source(path):
    """쪽을 옮겨 올 PDF를 엽니다. 목차(Catalog)가 깨진 PDF는 여기서 거절합니다.
    그대로 insert_pdf 에 넣으면 PyMuPDF 가 끝나지 않아 프로그램이 멈출 수 있습니다."""
    doc = open_pdf(path)
    # 손상은 객체를 읽을 때에야 드러나 문서를 고쳐 읽게 됩니다. 옮기기 전에 모두 한 번 읽어 둡니다.
    for xref in range(1, doc.xref_length()):
        try:
            doc.xref_object(xref)
        except Exception:
            pass      # 객체 하나가 깨진 것만으로는 거절하지 않습니다.
    try:
        usable = doc.xref_get_key(doc.pdf_catalog(), "Pages")[0] == "xref"
    except Exception:
        usable = False
    if not usable:
        doc.close()
        raise ValueError(f"손상된 PDF라서 처리할 수 없습니다: {os.path.basename(path)}")
    return doc


def _rotate(page, delta):
    page.set_rotation((page.rotation + delta) % 360)


def build_pdf(refs, out, numbering, rep):
    """refs 순서대로 하나의 PDF로 저장하고 저장한 쪽 수를 돌려줍니다."""
    runs = []  # 같은 파일의 연속된 쪽(회전각도도 같은 것)은 묶어서 한 번에 복사하면 훨씬 빠름
    for ref in refs:
        last = runs[-1] if runs else None
        if last and last[0] == ref.path and last[2] == ref.no - 1 and last[3] == ref.rot:
            last[2] = ref.no
        else:
            runs.append([ref.path, ref.no, ref.no, ref.rot])
    docs = {}
    try:
        with pymupdf.open() as dst:
            done = 0
            for path, first, last, rot in runs:
                if path not in docs:
                    docs[path] = _open_source(path)
                start = dst.page_count
                dst.insert_pdf(docs[path], from_page=first, to_page=last)
                if rot:
                    for k in range(start, dst.page_count):
                        _rotate(dst[k], rot)
                done += last - first + 1
                rep.step(done, len(refs), "저장 중")
            rep.busy("PDF 저장 중...")
            if numbering:
                stamp_page_numbers(dst)  # 저장될 결과의 순서대로 1/전체쪽수
            dst.save(out, garbage=3, deflate=True)
            return dst.page_count
    finally:
        for doc in docs.values():
            doc.close()


def _key(path):
    return os.path.normcase(os.path.abspath(path))


def split_pages(refs, orders, folder, numbering, total, rep, keep=()):
    """쪽마다 파일 하나로 저장하고 만든 파일 경로를 돌려줍니다.
    orders: 각 쪽의 미리보기 순서 번호(1부터), total: 미리보기의 전체 쪽수. 쪽 번호를 찍을 때 씁니다.
    keep: 덮어쓰면 안 되는 원본 파일들. 이름이 겹치면 _2, _3 을 붙여 피합니다."""
    docs, used, made = {}, set(), []
    originals = {_key(p) for p in [*keep, *(r.path for r in refs)]}
    try:
        for k, (ref, order) in enumerate(zip(refs, orders)):
            rep.step(k, len(refs), "분리 저장 중")
            if ref.path not in docs:
                docs[ref.path] = _open_source(ref.path)
            # 원래 쪽 번호를 파일명에 사용 (예: 문서_005.pdf). 이름이 겹치면 _2, _3 을 붙임
            base = f"{os.path.splitext(os.path.basename(ref.path))[0]}_{ref.no + 1:03d}"
            name, c = base, 2
            while name.lower() in used or _key(os.path.join(folder, name + ".pdf")) in originals:
                name = f"{base}_{c}"
                c += 1
            used.add(name.lower())
            target = os.path.join(folder, name + ".pdf")
            with pymupdf.open() as doc:
                doc.insert_pdf(docs[ref.path], from_page=ref.no, to_page=ref.no)
                if ref.rot:
                    _rotate(doc[0], ref.rot)
                if numbering:
                    stamp_page_numbers(doc, numbers=[order], total=total)
                doc.save(target, deflate=True)
            made.append(target)
    finally:
        for doc in docs.values():
            doc.close()
    return made


def merge_files(pdf_paths, out, numbering):
    """PDF 파일들을 통째로 이어 붙입니다. 쪽이 하나도 없으면 저장하지 않고 0을 돌려줍니다."""
    with pymupdf.open() as merged:
        for path in pdf_paths:
            with _open_source(path) as doc:
                merged.insert_pdf(doc)
        count = merged.page_count
        if count:
            if numbering:
                stamp_page_numbers(merged)
            merged.save(out, garbage=3, deflate=True)
    return count
