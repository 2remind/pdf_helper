"""새 버전 확인. 안내창은 화면(pdfh/ui)이 띄웁니다."""
import json
import threading
import urllib.request

# 최신 버전 정보(version.json)가 있는 위치. 인터넷이 막힌 환경이면 공유 폴더 경로를 쓸 수 있습니다.
#   예) r"\\서버이름\공유폴더\version.json"
VERSION_URL = "https://raw.githubusercontent.com/2remind/pdf_helper/main/version.json"


def parse_version(text):
    """'1.2.10' 같은 글자를 (1, 2, 10) 숫자 묶음으로 바꿉니다.
    글자 그대로 비교하면 '1.10.0'이 '1.9.0'보다 작다고 잘못 나오기 때문입니다."""
    parts = []
    for piece in str(text).strip().lstrip("vV").split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def is_newer(latest, current):
    """latest가 current보다 높은 버전이면 True"""
    a, b = parse_version(latest), parse_version(current)
    length = max(len(a), len(b))
    a += (0,) * (length - len(a))
    b += (0,) * (length - len(b))
    return a > b


def fetch_version_info(source=VERSION_URL, timeout=5):
    """version.json 내용을 딕셔너리로 돌려줍니다. 실패하면 None."""
    try:
        if source.lower().startswith(("http://", "https://")):
            request = urllib.request.Request(source, headers={"User-Agent": "update-checker"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read().decode("utf-8-sig")
        else:
            with open(source, "r", encoding="utf-8-sig") as f:
                raw = f.read()
        info = json.loads(raw)
        if "version" not in info or "download_url" not in info:
            return None
        return info
    except Exception:
        # 네트워크 차단, 파일 없음, 형식 오류 등 모든 경우 조용히 넘어갑니다.
        return None


def check_async(root, current, show):
    """뒤에서 새 버전을 확인하고, 있으면 화면 스레드에서 show(info) 를 부릅니다."""

    def worker():
        info = fetch_version_info()
        if info and is_newer(info["version"], current):
            root.after(0, lambda: show(info))

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    return thread
