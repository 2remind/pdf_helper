"""%APPDATA%\\pdf_helper\\config.json 읽기·쓰기. 화면 밝기 하나만 기억합니다. 화면은 모릅니다."""
import json
import os
from pathlib import Path

APPEARANCES = ("system", "light", "dark")


def settings_file():
    """스토어 앱은 Windows가 앱 전용 공간으로 돌려 주며, 앱을 삭제하면 함께 지워집니다."""
    appdata = os.environ.get("APPDATA")
    return (Path(appdata) if appdata else Path.home() / "AppData" / "Roaming") / "pdf_helper" / "config.json"


def load_appearance(path):
    """저장한 화면 밝기. 파일이 없거나 읽지 못하면 "system"."""
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))["appearance"]
    except (OSError, ValueError, KeyError, TypeError, RecursionError):   # RecursionError: 지나치게 겹친 JSON
        return "system"
    return value if value in APPEARANCES else "system"


def save_appearance(path, mode):
    """저장하지 못해도 프로그램은 계속 씁니다."""
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps({"appearance": mode}), encoding="utf-8")
    except OSError:
        pass
