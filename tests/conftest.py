import pymupdf
import pytest

from pdfh import settings


@pytest.fixture(scope="session", autouse=True)
def temp_settings(tmp_path_factory):
    """시험이 사용자의 %APPDATA% 설정을 읽거나 쓰지 않게 합니다."""
    path = tmp_path_factory.mktemp("appdata") / "config.json"
    patch = pytest.MonkeyPatch()
    patch.setattr(settings, "settings_file", lambda: path)
    yield path
    patch.undo()


@pytest.fixture
def make_pdf(tmp_path):
    """쪽마다 '{이름} {n}쪽' 글자를 넣은 PDF를 한글·공백이 든 폴더에 만듭니다."""

    def make(name="문서.pdf", pages=3, size=(595, 842), rotation=0, password=None, folder=None):
        folder = folder or tmp_path / "한글 폴더 (1)"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / name
        with pymupdf.open() as doc:
            for n in range(pages):
                page = doc.new_page(width=size[0], height=size[1])
                page.set_rotation(rotation)
                point = pymupdf.Point(40, 60) * page.derotation_matrix
                page.insert_text(point, f"{path.stem} {n + 1}쪽", fontname="korea", rotate=rotation)
            options = {}
            if password:
                options = dict(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password)
            doc.save(path, **options)
        return path

    return make


from ui_helpers import app, messages  # noqa: E402,F401  (화면 시험 픽스처)
