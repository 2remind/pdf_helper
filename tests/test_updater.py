from pdfh import updater
from pdfh.updater import fetch_version_info, is_newer


def test_versions():
    assert is_newer("3.10.0", "3.9.1") and not is_newer("v3.2", "3.2.0")


def test_fetch_local_file_and_bad_json(tmp_path):
    ok = tmp_path / "v.json"
    ok.write_text('{"version":"9.0.0","download_url":"u"}', encoding="utf-8-sig")
    bad = tmp_path / "b.json"
    bad.write_text("{", encoding="utf-8")
    assert fetch_version_info(str(ok))["version"] == "9.0.0"
    assert fetch_version_info(str(bad)) is None
    assert fetch_version_info(str(tmp_path / "없음.json")) is None


class Root:
    def __init__(self):
        self.calls = []

    def after(self, ms, fn):
        self.calls.append(fn)


def test_check_async_shows_only_newer(monkeypatch):
    shown = []
    for latest, expected in (("9.0.0", 1), ("1.0.0", 0)):
        monkeypatch.setattr(updater, "fetch_version_info",
                            lambda *a, v=latest: {"version": v, "download_url": "u"})
        root = Root()
        shown.clear()
        updater.check_async(root, "3.3.0", shown.append).join(2)
        for call in root.calls:
            call()
        assert len(shown) == expected
