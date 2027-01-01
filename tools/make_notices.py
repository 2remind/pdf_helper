"""exe에 함께 들어가는 오픈소스의 라이선스 전문을 THIRD_PARTY_NOTICES.txt 로 모은다.

사용법 (저장소 최상위에서, 빌드에 쓰는 파이썬으로): python tools/make_notices.py
라이브러리나 파이썬 버전을 바꾸면 다시 실행해 커밋한다.
"""
import platform
import sys
from importlib import metadata
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = [
    ("pymupdf", "AGPL-3.0", "https://github.com/pymupdf/PyMuPDF"),
    ("pillow", "MIT-CMU (HPND)", "https://github.com/python-pillow/Pillow"),
    ("customtkinter", "MIT (포함된 Roboto 글꼴은 Apache-2.0)", "https://github.com/TomSchimansky/CustomTkinter"),
    ("darkdetect", "BSD-3-Clause", "https://github.com/albertosottile/darkdetect"),
    ("packaging", "Apache-2.0 또는 BSD-2-Clause", "https://github.com/pypa/packaging"),
    ("tkinterdnd2", "MIT (포함된 tkdnd는 BSD 계열)", "https://github.com/Eliav2/tkinterdnd2"),
    ("pywin32", "PSF / BSD 계열", "https://github.com/mhammond/pywin32"),
    ("pyinstaller", "GPL-2.0-or-later, 실행부는 예외 조항", "https://github.com/pyinstaller/pyinstaller"),
]
NAMES = ("LICENSE", "COPYING", "NOTICE")


def read(path):
    return Path(path).read_text(encoding="utf-8", errors="replace").strip()


def section(title, *bodies):
    line = "=" * 78
    return "\n".join([line, title, line, "", "\n\n".join(bodies), ""])


def build():
    parts = [
        "Moon PDF편집기에 포함된 오픈소스 소프트웨어 고지\n"
        "Moon PDF편집기 자체는 GNU AGPL-3.0 으로 배포합니다(LICENSE 파일).\n"
    ]
    for name, license_name, url in PACKAGES:
        dist = metadata.distribution(name)
        texts = [read(dist.locate_file(f)) for f in dist.files or []
                 if any(key in f.name.upper() for key in NAMES) and f.suffix != ".py"]
        if not texts:
            sys.exit(f"{name} 의 라이선스 파일을 찾지 못했습니다.")
        parts.append(section(f"{name} {dist.version} - {license_name}\n{url}", *texts))
    mupdf = pymupdf.mupdf_version
    parts.append(section(
        f"MuPDF {mupdf} - AGPL-3.0 (Artifex Software, Inc.)\n"
        f"https://github.com/ArtifexSoftware/mupdf/tree/{mupdf}",
        "MuPDF와 그 안에 포함된 제3자 라이브러리의 라이선스는 위 소스 저장소에서 볼 수 있습니다."))
    base = Path(sys.base_prefix)
    parts.append(section(f"Python {platform.python_version()} - PSF License\nhttps://www.python.org",
                         read(base / "LICENSE.txt")))
    tk = next((base / "tcl").glob("tk8*/license.terms"))
    parts.append(section("Tcl/Tk - Tcl/Tk License\nhttps://www.tcl-lang.org", read(tk)))
    return "\n".join(parts)


if __name__ == "__main__":
    out = ROOT / "THIRD_PARTY_NOTICES.txt"
    out.write_text(build(), encoding="utf-8", newline="\n")
    print(f"완료: {out} (pymupdf {pymupdf.VersionBind}, MuPDF {pymupdf.mupdf_version})")
