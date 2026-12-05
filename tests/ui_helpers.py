"""화면 시험 도우미. 창은 화면 밖에 띄우고, 실제 마우스·키보드는 쓰지 않습니다."""
import time
from types import SimpleNamespace

import pytest
from tkinter import messagebox

OFFSCREEN = "1240x760-4000+50"


def pump(app, seconds):
    """seconds 동안 화면 이벤트를 처리합니다."""
    end = time.time() + seconds
    while True:
        app.update()
        if time.time() >= end:
            return
        time.sleep(0.005)


def wait_until(app, condition, timeout=30):
    end = time.time() + timeout
    while not condition():
        assert time.time() < end, "시간 안에 끝나지 않았습니다."
        app.update()
        time.sleep(0.005)


def wait_loaded(app, organize, timeout=60):
    wait_until(app, lambda: not organize.loading(), timeout)
    pump(app, 0.3)      # 마지막 배치와 그림 올리기


def max_gap(app, action, until, timeout):
    """action 을 실행하고 until 이 참이 될 때까지, 화면 스레드가 가장 오래 멈춘 시간(초)."""
    beats = [time.perf_counter()]
    job = [None]

    def beat():
        beats.append(time.perf_counter())
        job[0] = app.after(20, beat)

    app.update()
    beats[0] = time.perf_counter()
    job[0] = app.after(20, beat)
    action()
    end = time.time() + timeout
    while not until():
        assert time.time() < end, "시간 안에 끝나지 않았습니다."
        app.update()
        time.sleep(0.002)
    app.update()
    beats.append(time.perf_counter())
    app.after_cancel(job[0])
    return max(b - a for a, b in zip(beats, beats[1:]))


def _event(cv, x, y):
    return dict(x=round(x - cv.canvasx(0)), y=round(y - cv.canvasy(0)))


def click(cv, x, y):
    """캔버스 좌표 (x, y)를 누릅니다."""
    at = _event(cv, x, y)
    cv.event_generate("<ButtonPress-1>", **at)
    cv.event_generate("<ButtonRelease-1>", **at)
    cv.update()


def drag(cv, start, end):
    cv.event_generate("<ButtonPress-1>", **_event(cv, *start))
    for t in (0.3, 0.7, 1.0):
        point = [a + (b - a) * t for a, b in zip(start, end)]
        cv.event_generate("<B1-Motion>", state=0x100, **_event(cv, *point))
    cv.event_generate("<ButtonRelease-1>", **_event(cv, *end))
    cv.update()


@pytest.fixture(scope="session")
def app():
    from pdfh.ui.app import App
    window = App(check_update=False)      # 화면을 못 만들면 건너뛰지 않고 실패합니다.
    window.geometry(OFFSCREEN)
    pump(window, 0.3)
    yield window
    window.destroy()


@pytest.fixture
def messages(monkeypatch):
    """대화상자를 띄우지 않고 기록만 합니다. answer 는 예/아니오·확인/취소의 답입니다."""
    log = SimpleNamespace(shown=[], asked=[], answer=True)
    for name in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(messagebox, name,
                            lambda title, text, name=name, **kw: log.shown.append((name, text)))
    for name in ("askyesno", "askokcancel"):
        monkeypatch.setattr(messagebox, name, lambda title, text, **kw: log.asked.append(text) or log.answer)
    return log
