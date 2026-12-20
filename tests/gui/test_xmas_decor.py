"""크리스마스 장식 화면: 사이드바 캐릭터와 시작 화면. 기간 밖에는 아무것도 달라지지 않는다."""

from __future__ import annotations

from datetime import date
from typing import Any, Tuple

import pytest

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

    from bpe.core import seasonal_xmas as sx
    from bpe.gui import splash as splash_mod
    from bpe.gui.widgets import xmas_decor
except ImportError as _exc:  # pragma: no cover - 환경 의존
    pytest.skip("화면 부품을 불러올 수 없는 환경: {}".format(_exc), allow_module_level=True)

IN_SEASON = date(2026, 12, 22)
BEFORE = date(2026, 12, 19)
AFTER = date(2026, 12, 27)


def _sidebar(qtbot: Any, char: str = "deer") -> Tuple[Any, Any, Any]:
    """사이드바 흉내: 위는 빈 공간, 맨 아래에 버전 글자."""
    win = QWidget()
    win.resize(600, 400)
    qtbot.addWidget(win)
    lay = QVBoxLayout(win)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.addStretch()
    ver = QLabel("BPE v0.0.0")
    lay.addWidget(ver)
    mascot = xmas_decor.XmasMascot(win, char=char)
    lay.insertWidget(lay.indexOf(ver), mascot.slot, 0, Qt.AlignmentFlag.AlignLeft)
    return win, mascot, ver


@pytest.mark.parametrize("day", [BEFORE, AFTER])
def test_mascot_is_hidden_outside_the_period(qtbot: Any, day: date) -> None:
    win, mascot, _ = _sidebar(qtbot)
    win.show()
    qtbot.waitExposed(win)
    mascot.refresh_visibility(day)
    assert not mascot.slot.isVisible()
    assert not mascot.isVisible()
    assert not mascot._scene.isVisible()
    assert not mascot._fx.isVisible()
    assert not mascot._tick.isActive()


def test_mascot_stops_checking_the_date_after_the_period(qtbot: Any) -> None:
    _, mascot, _ = _sidebar(qtbot)
    mascot.refresh_visibility(AFTER)
    assert not mascot._day_timer.isActive()


def test_mascot_shows_above_the_version_label_in_season(qtbot: Any) -> None:
    win, mascot, ver = _sidebar(qtbot)
    win.show()
    qtbot.waitExposed(win)
    mascot.refresh_visibility(IN_SEASON)
    assert mascot.isVisible() and mascot._scene.isVisible()
    assert mascot._tick.isActive()
    assert mascot.y() + mascot.height() <= ver.y()
    # 겹쳐 그리는 층이 위에 있어도 누르기는 캐릭터 자리로 들어온다
    assert win.childAt(mascot.geometry().center()) is mascot
    assert not mascot._fx.isVisible()  # 말풍선 층은 누르기 전에는 숨김
    for layer in (mascot._scene, mascot._fx, mascot.slot):
        assert layer.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert not win.grab().isNull()


@pytest.mark.parametrize("char", sx.CHAR_KEYS)
def test_click_plays_action_and_greets_in_order(qtbot: Any, char: str) -> None:
    win, mascot, _ = _sidebar(qtbot, char)
    win.show()
    qtbot.waitExposed(win)
    mascot.refresh_visibility(IN_SEASON)
    assert mascot.character == char
    greets = sx.greetings_for(char)

    qtbot.mouseClick(mascot, Qt.MouseButton.LeftButton)
    assert mascot._playing and mascot._fx.isVisible()
    assert mascot._text == greets[0]
    assert not win.grab().isNull()

    qtbot.mouseClick(mascot, Qt.MouseButton.LeftButton)  # 너무 빠른 두 번째 누르기는 무시
    assert mascot._text == greets[0]

    mascot._last_click = -10_000
    mascot.play()
    assert mascot._text == greets[1]
    assert mascot._mode == 1

    mascot._end_ms = -1_000  # 동작이 끝난 것으로 치고 한 번 돌린다
    mascot._on_tick()
    assert not mascot._playing and not mascot._fx.isVisible()


def test_unknown_character_falls_back_to_session_pick(
    qtbot: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sx, "_SESSION_CHAR", "cookie")
    _, mascot, _ = _sidebar(qtbot, char="rabbit")
    assert mascot.character == "cookie"


def test_sprite_mirror_flips_left_and_right(qapp: Any) -> None:
    _ = qapp
    a = xmas_decor.sprite_image("sled")
    b = xmas_decor.sprite_image("sled", mirror=True)
    w = a.width()
    for y in range(a.height()):
        for x in range(w):
            assert a.pixel(x, y) == b.pixel(w - 1 - x, y)


def _frozen_splash(qtbot: Any) -> Any:
    sp = splash_mod.SplashScreen()
    qtbot.addWidget(sp)
    sp._timer.stop()
    sp._alpha = 1.0
    return sp


def test_splash_is_untouched_outside_the_period(
    qtbot: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sx, "is_xmas_active", lambda _day: False)
    sp = _frozen_splash(qtbot)
    assert sp._xmas_char is None and sp._xmas_paint is None

    def boom(*_a: Any, **_k: Any) -> None:
        raise AssertionError("기간 밖에는 장식을 그리면 안 된다")

    monkeypatch.setattr(sp, "_paint_xmas", boom)
    sp._prog = 0.5
    plain = sp.grab().toImage()

    monkeypatch.setattr(sx, "is_xmas_active", lambda _day: True)
    monkeypatch.setattr(sx, "_SESSION_CHAR", "santa")
    decorated = _frozen_splash(qtbot)
    decorated._prog = 0.5
    assert decorated._xmas_char == "santa"
    assert decorated.grab().toImage() != plain


@pytest.mark.parametrize("char", sx.CHAR_KEYS)
def test_splash_decor_paints_from_start_to_finish(
    qtbot: Any, monkeypatch: pytest.MonkeyPatch, char: str
) -> None:
    monkeypatch.setattr(sx, "is_xmas_active", lambda _day: True)
    monkeypatch.setattr(sx, "_SESSION_CHAR", char)
    sp = _frozen_splash(qtbot)
    assert sp._xmas_char == char
    for prog in (0.0, 0.3, 0.99):
        sp._prog = prog
        assert not sp.grab().isNull()
        assert sp._xmas_char == char  # 그리다 실패하면 None 으로 꺼진다
    sp._prog = 0.999
    sp._phase = "animate"
    sp._tick()  # 막대가 다 차는 순간을 기억한다
    assert sp._phase == "hold" and sp._xmas_done_ms is not None
    sp._timer.stop()
    assert not sp.grab().isNull()
    assert sp._xmas_char == char


def test_splash_survives_a_broken_decoration(qtbot: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sx, "is_xmas_active", lambda _day: True)
    sp = _frozen_splash(qtbot)

    def boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("장식 고장")

    sp._xmas_paint = boom
    assert not sp.grab().isNull()
    assert sp._xmas_char is None  # 한 번 실패하면 끄고 평소 화면으로
