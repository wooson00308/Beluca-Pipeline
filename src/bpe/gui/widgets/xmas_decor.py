"""크리스마스 시즌 장식 — 사이드바 캐릭터(버전 표시 위)와 시작 화면 장식.

사이드바: 가만히 두면 숨을 쉬고 눈을 깜빡이며 눈이 내린다. 누르면 캐릭터마다 다른
동작을 하고 눈 쌓인 말풍선으로 인사한다. 인사말과 말풍선 등장 방식은 누를 때마다
순서대로 바뀐다.

시작 화면: 글자 B 에 산타 모자, 내리는 눈, 진행 막대 위를 달리는 그날의 캐릭터.

표시 기간·인사말·도트 그림·움직임 시간표는 ``bpe.core.seasonal_xmas`` 에 있다.
빈 자리(``_Slot``)와 투명 층(``_FxLayer``)은 추석 장식(``seasonal_mascot``) 것을 같이 쓴다.
"""

from __future__ import annotations

import math
import random
from datetime import date
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import (
    QElapsedTimer,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QBoxLayout, QWidget

from bpe.core import seasonal_xmas as sx
from bpe.core.logging import get_logger
from bpe.gui import splash as _splash
from bpe.gui import theme
from bpe.gui.widgets.seasonal_mascot import _FxLayer, _Slot

logger = get_logger("gui.widgets.xmas_decor")

_SCALE = 2  # 도트 1칸 = 화면 2px
_SPRITE_W = sx.GRID_W * _SCALE
_SPRITE_H = sx.GRID_H * _SCALE
_SLOT_GAP = 20  # 사이드바 왼쪽 여백 (버전 글자와 같은 선)
_SLOT_W = _SLOT_GAP + _SPRITE_W

_IDLE_TICK_MS = 50
_PLAY_TICK_MS = 16
_DEBOUNCE_MS = 300
_BUBBLE_MAX_TEXT_W = 256
_TAIL_X = 22  # 말풍선 왼쪽에서 꼬리 시작까지
_BUBBLE_LEFT_SHIFT = 12  # 말풍선 왼쪽 = 캐릭터 왼쪽 - 12

# 캐릭터·눈·조각을 그리는 층이 캐릭터 그림 밖으로 나가는 폭 (px)
_SCENE_LEFT = 44
_SCENE_RIGHT = 60
_SCENE_TOP = 48
_SCENE_BOTTOM = 4

_PIX: Dict[Tuple[str, float, bool], QPixmap] = {}


def sprite_image(name: str, mirror: bool = False) -> QImage:
    """도트 격자 하나를 1칸=1px 이미지로 만든다. ``mirror`` 면 좌우를 뒤집는다."""
    rows = sx.SPRITES[name]
    img = QImage(len(rows[0]), len(rows), QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    for y, row in enumerate(rows):
        for x, key in enumerate(row[::-1] if mirror else row):
            if key != ".":
                img.setPixelColor(x, y, QColor(sx.PALETTE[key]))
    return img


def sprite_pixmap(name: str, dpr: float, mirror: bool = False) -> QPixmap:
    """화면 배율에 맞춰 키운 도트 그림 (한 번 만들면 다시 쓴다)."""
    key = (name, dpr, mirror)
    pm = _PIX.get(key)
    if pm is None:
        img = sprite_image(name, mirror)
        w = int(round(img.width() * _SCALE * dpr))
        h = int(round(img.height() * _SCALE * dpr))
        pm = QPixmap.fromImage(
            img.scaled(
                w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation
            )
        )
        pm.setDevicePixelRatio(dpr)
        _PIX[key] = pm
    return pm


def _sprite_w(name: str) -> int:
    return len(sx.SPRITES[name][0]) * _SCALE


# ── 사이드바 캐릭터 ───────────────────────────────────────────────────
class XmasMascot(QWidget):
    """크리스마스 캐릭터 (창 위에 겹쳐 그리는 버튼).

    이 위젯은 누르는 자리만 맡는다. 캐릭터·눈·조각은 ``_scene`` 층에, 말풍선은
    ``_fx`` 층에 그린다. 두 층 모두 마우스 누르기를 통과시킨다.
    """

    def __init__(self, overlay_parent: QWidget, char: Optional[str] = None) -> None:
        super().__init__(overlay_parent)
        self._tab = overlay_parent
        self._slot = _Slot(self, overlay_parent)  # type: ignore[arg-type]
        self._scene = _FxLayer(self, overlay_parent)  # type: ignore[arg-type]
        self._fx = _FxLayer(self, overlay_parent)  # type: ignore[arg-type]
        self._scene.hide()
        self._fx.hide()

        self.setFixedSize(_SPRITE_W, _SPRITE_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("크리스마스 인사 보기")
        self.setAccessibleName("크리스마스 인사 보기")
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        ok = char is not None and char in sx.CHAR_KEYS
        self._char: str = char if ok and char is not None else sx.session_character()
        self._greetings = sx.greetings_for(self._char)
        self._seed = random.randrange(1, 1 << 30)  # 내리는 눈 모양
        self._burst: List[Tuple[str, float, float, float, float, int]] = []
        self._hover = False
        self._kbd_focus = False  # 키보드(Tab)로 선택했을 때만 테두리 표시
        self._greet_idx = 0
        self._mode_idx = 0
        self._mode = 0
        self._text = ""
        self._idle = QElapsedTimer()
        self._idle.start()
        self._act = QElapsedTimer()
        self._last_click = -_DEBOUNCE_MS
        self._playing = False
        self._end_ms = 0
        self._last_sig: object = None

        self._tick = QTimer(self)
        self._tick.setInterval(_IDLE_TICK_MS)
        self._tick.timeout.connect(self._on_tick)

        # 날짜 확인: 1분마다 (자정 넘김·절전 복귀 모두 대응)
        self._day_timer = QTimer(self)
        self._day_timer.setInterval(60_000)
        self._day_timer.timeout.connect(self.refresh_visibility)
        self._day_timer.start()

        self.hide()
        self.refresh_visibility()

    # ── 배치 ───────────────────────────────────────────────────────
    @property
    def slot(self) -> QWidget:
        return self._slot

    @property
    def character(self) -> str:
        return self._char

    def refresh_visibility(self, today: Optional[date] = None) -> None:
        day = today or date.today()
        active = sx.is_xmas_active(day)
        if not active:
            self._stop_play()
        self._slot.setVisible(active)
        if day > sx.XMAS_END:
            self._day_timer.stop()
        self.sync_geometry()

    def sync_geometry(self) -> None:
        if not self._slot.isVisible() or self._slot.width() < _SLOT_W:
            self.hide()
            self._scene.hide()
            self._fx.hide()
            self._tick.stop()
            return
        top_left = self._slot.mapTo(self._tab, QPoint(_SLOT_GAP, 0))
        y = top_left.y() + (self._slot.height() - _SPRITE_H) // 2
        self.move(top_left.x(), y)
        self.show()
        self.raise_()
        sc_left = max(0, self.x() - _SCENE_LEFT)
        sc_top = max(0, self.y() - _SCENE_TOP)
        self._scene.setGeometry(
            QRect(
                sc_left,
                sc_top,
                self.x() + _SPRITE_W + _SCENE_RIGHT - sc_left,
                self.y() + _SPRITE_H + _SCENE_BOTTOM - sc_top,
            )
        )
        self._scene.show()
        self._scene.raise_()
        fx_left = max(0, self.x() - 40)
        fx_top = max(0, self.y() - 140)
        self._fx.setGeometry(QRect(fx_left, fx_top, 380, self.y() + _SPRITE_H + 40 - fx_top))
        if self._playing:
            self._fx.show()
            self._fx.raise_()
        if not self._tick.isActive():
            self._tick.start()

    # ── 그리기 ─────────────────────────────────────────────────────
    def _pix(self, name: str) -> QPixmap:
        return sprite_pixmap(name, self.devicePixelRatioF())

    def _act_ms(self) -> Optional[int]:
        return int(self._act.elapsed()) if self._playing else None

    def paintEvent(self, event: QPaintEvent) -> None:  # type: ignore[override]
        if not (self.hasFocus() and self._kbd_focus):
            return
        p = QPainter(self)
        pen = QPen(QColor(theme.ACCENT))
        pen.setWidth(2)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(1, 1, self.width() - 2, self.height() - 2), 6, 6)
        p.end()

    def paint_fx(self, p: QPainter, layer: QWidget) -> None:
        origin = self.pos() - layer.pos()
        if layer is self._scene:
            self._paint_scene(p, origin)
        else:
            self._paint_bubble(p, origin)

    def _paint_scene(self, p: QPainter, origin: QPoint) -> None:
        idle = int(self._idle.elapsed())
        act = self._act_ms()
        ox = origin.x()
        oy = origin.y() - (1 if self._hover and act is None else 0)
        s = _SCALE
        sc = sx.scene(self._char, idle, act, s)
        shadow = sc["shadow"]
        if shadow:
            shx, shy, shw = shadow  # type: ignore[misc]
            if shw > 0:
                p.fillRect(QRect(ox + shx, oy + shy - s, shw, s), QColor(0, 0, 0, 70))
                p.fillRect(QRect(ox + shx + s, oy + shy, shw - 2 * s, s // 2), QColor(0, 0, 0, 45))
        # 눈은 캐릭터 뒤로 지나간다 (얼굴 위에 점이 얹히지 않게)
        flake = QColor(sx.PALETTE["C"])
        for fx, fy, alpha in sx.flakes(idle, self._seed, scale=s):
            flake.setAlphaF(alpha)
            p.fillRect(QRect(ox + fx, oy + fy, s, s), flake)
        for name, x, y in sc["draws"]:  # type: ignore[union-attr]
            p.drawPixmap(QPoint(ox + x, oy + y), self._pix(name))
        if act is not None:
            for part in self._burst:
                hit = sx.particle_at(part, act, s)
                if hit:
                    name, x, y, alpha = hit
                    p.setOpacity(alpha)
                    p.drawPixmap(QPoint(ox + x, oy + y), self._pix(name))
            p.setOpacity(1.0)

    def _bubble_font(self) -> QFont:
        f = QFont(self.font())
        f.setPixelSize(theme.FONT_SIZE)
        f.setWeight(QFont.Weight.DemiBold)
        return f

    def _paint_bubble(self, p: QPainter, origin: QPoint) -> None:
        act = self._act_ms()
        if act is None or not self._text:
            return
        pose = sx.bubble_pose(act, self._mode)
        if pose is None:
            return
        sx_, sy, dy, rot, op = pose
        font = self._bubble_font()
        fm = QFontMetrics(font)
        flags = int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap)
        text_rect = fm.boundingRect(QRect(0, 0, _BUBBLE_MAX_TEXT_W, 1000), flags, self._text)
        bw = text_rect.width() + 24
        bh = text_rect.height() + 14
        left = origin.x() - _BUBBLE_LEFT_SHIFT
        tail_h = 6
        below = origin.y() - 2 - tail_h - bh < 10  # 위쪽 공간이 없으면 아래로 뒤집기
        if below:
            top = origin.y() + _SPRITE_H + 2 + tail_h
            pivot = QPointF(left + _TAIL_X + 5, top - tail_h)
        else:
            top = origin.y() - 2 - tail_h - bh
            pivot = QPointF(left + _TAIL_X + 5, top + bh + tail_h)

        p.save()
        p.setOpacity(op)
        p.translate(pivot.x(), pivot.y() + dy)
        p.rotate(rot)
        p.scale(sx_, sy)
        p.translate(-pivot.x(), -pivot.y())

        bg = QColor(sx.BUBBLE_BG)
        border = QColor(sx.BUBBLE_BORDER)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        shadow = QPainterPath()
        shadow.addRoundedRect(QRectF(left + 1, top + 3, bw, bh), 12, 12)
        p.fillPath(shadow, QColor(0, 0, 0, 90))
        body = QPainterPath()
        body.addRoundedRect(QRectF(left + 1, top + 1, bw - 2, bh - 2), 11, 11)
        pen = QPen(border)
        pen.setWidth(2)
        p.setPen(pen)
        p.setBrush(bg)
        p.drawPath(body)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.setPen(Qt.PenStyle.NoPen)

        # 위쪽에 쌓인 눈: 크기가 다른 둔덕 몇 개 + 군데군데 흘러내린 자국 (도트 2px 칸)
        white, shade = QColor(sx.BUBBLE_SNOW), QColor(sx.BUBBLE_SNOW_SHADE)
        x0, x1 = left + 8, left + bw - 8
        n = max(1, (x1 - x0) // 2)
        ph = (len(self._text) * 37) % 100 / 10.0
        for i in range(n):
            edge = min(i, n - 1 - i)
            wave = 4.2 + 2.3 * math.sin(i / 4.6 + ph) + 1.3 * math.sin(i / 1.9 + ph * 2.1)
            up = int(max(2, min(8, round(wave / 2) * 2, 2 + edge * 2)))
            drip = 2
            k = (i * 7 + int(ph * 3)) % 23
            if edge > 3 and k in (0, 1):
                drip = 6 if k == 0 else 4
            x = x0 + i * 2
            p.fillRect(QRect(x, top + 2 - up, 2, up + drip), white)
            p.fillRect(QRect(x, top + drip, 2, 2), shade)
        p.drawPixmap(QPoint(left + bw - 15, top - 9), self._pix("holly"))

        # 도트 계단 꼬리 (테두리색 10/6/2px, 안쪽 크림색)
        tx = left + _TAIL_X
        if below:
            steps = ((4, 2), (2, 6), (0, 10))
            y0 = top - tail_h
        else:
            steps = ((0, 10), (2, 6), (4, 2))
            y0 = top + bh
        for i, (off, w) in enumerate(steps):
            p.fillRect(QRect(tx + off, y0 + i * 2, w, 2), border)
        cream_y = top - 2 if below else top + bh - 2
        p.fillRect(QRect(tx + 1, cream_y, 8, 2), bg)
        p.fillRect(QRect(tx + 3, cream_y + (-2 if below else 2), 4, 2), bg)

        p.setFont(font)
        p.setPen(QColor(sx.BUBBLE_TEXT))
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.drawText(QRect(left + 12, top + 7, bw - 24, bh - 14), flags, self._text)
        p.restore()

    # ── 동작 ───────────────────────────────────────────────────────
    def play(self) -> None:
        now = int(self._idle.elapsed())
        if now - self._last_click < _DEBOUNCE_MS:
            return
        self._last_click = now
        self._text = self._greetings[self._greet_idx]
        self._mode = self._mode_idx
        self._greet_idx = (self._greet_idx + 1) % len(self._greetings)
        self._mode_idx = (self._mode_idx + 1) % len(sx.ENTRANCES)
        self._burst = sx.burst(self._char, random.randrange(1, 1 << 30), _SCALE)
        last_part = max(part[5] for part in self._burst) + sx.PARTICLE_MS
        self._end_ms = max(
            sx.BUBBLE_HIDE_MS + sx.BUBBLE_OUT_MS, sx.ACTION_MS[self._char], last_part
        )
        self._act.start()
        self._playing = True
        self._fx.show()
        self._fx.raise_()
        self._tick.setInterval(_PLAY_TICK_MS)
        self._on_tick()

    def _stop_play(self) -> None:
        self._playing = False
        self._tick.setInterval(_IDLE_TICK_MS)
        self._fx.hide()
        self._last_sig = None
        self._scene.update()

    def _idle_signature(self) -> object:
        """가만히 있을 때 그림이 바뀌었는지 비교할 값 (바뀔 때만 다시 그린다)."""
        ms = int(self._idle.elapsed())
        sc = sx.scene(self._char, ms, None, _SCALE)
        fl = tuple((x, y, round(a, 1)) for x, y, a in sx.flakes(ms, self._seed, scale=_SCALE))
        return (tuple(sc["draws"]), sc["shadow"], fl, self._hover)  # type: ignore[arg-type]

    def _on_tick(self) -> None:
        if self._playing:
            if self._act.elapsed() > self._end_ms + 20:
                self._stop_play()
                return
            self._scene.update()
            self._fx.update()
            return
        sig = self._idle_signature()
        if sig != self._last_sig:
            self._last_sig = sig
            self._scene.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.play()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # type: ignore[override]
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.play()
            return
        super().keyPressEvent(event)

    def enterEvent(self, event) -> None:  # type: ignore[override]
        self._hover = True
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._hover = False
        super().leaveEvent(event)

    def focusInEvent(self, event) -> None:  # type: ignore[override]
        self._kbd_focus = event.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
        )
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:  # type: ignore[override]
        self.update()
        super().focusOutEvent(event)


def add_xmas_mascot(
    overlay_parent: QWidget, layout: QBoxLayout, index: int = -1
) -> Optional[XmasMascot]:
    """``layout`` 의 ``index`` 위치에 크리스마스 캐릭터 자리를 넣는다. 기간 밖이면 숨겨진다.

    ``overlay_parent`` 는 그림·말풍선을 겹쳐 그릴 위젯(레이아웃이 속한 위젯의 조상)이다.
    """
    try:
        mascot = XmasMascot(overlay_parent)
    except Exception:  # 장식 실패가 창 전체를 막지 않도록
        logger.exception("크리스마스 장식 생성 실패 — 건너뜀")
        return None
    layout.insertWidget(index, mascot.slot, 0, Qt.AlignmentFlag.AlignLeft)
    return mascot


# ── 시작 화면 ─────────────────────────────────────────────────────────
_W, _H = _splash.W, _splash.H
_BAR = QRect(30, 168, _W - 60, 12)  # splash.py 의 진행 막대 자리와 같다
_BODY_PREFIX = ("deer", "santa", "snow_body", "snow_hat", "arms", "cookie", "twinkle")
_SKIP_ON_BAR = ("ground", "plate")
_FOOT_EXTRA = {"deer": 0, "santa": 0, "snowman": 1, "cookie": 2}  # 바닥까지 남는 칸
_BODY_CENTER = {"deer": 8, "santa": 7, "snowman": 9, "cookie": 6}  # 몸 가운데 (칸)
_SNOW_COUNT = 28
_SPLASH_SEED = 11  # 눈 자리 (시안에서 확인한 값)

# 시작 화면 글자 자리 (x, y, w, h). 눈이 글자 위에 티처럼 얹히지 않게 이 근처에서는 흐려진다.
_TEXT_ZONES = (
    (26, 20, 128, 28),
    (26, 52, 114, 16),
    (402, 20, 50, 16),
    (148, 112, 184, 20),
    (26, 190, 156, 18),
)


def _zone_fade(x: float, y: float) -> float:
    f = 1.0
    for zx, zy, zw, zh in _TEXT_ZONES:
        dx = max(zx - x, 0.0, x - (zx + zw))
        dy = max(zy - y, 0.0, y - (zy + zh))
        f = min(f, max(dx, dy) / 7.0)
    return max(0.0, min(1.0, f))


def _snow_field(p: QPainter, ms: int, seed: int, count: int) -> None:
    rng = random.Random(seed)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(count):
        x0 = rng.uniform(0, _W)
        y0 = rng.uniform(0, _H)
        speed = rng.uniform(16, 44)  # px/초
        size = rng.choice((1.4, 1.8, 1.8, 2.4, 3.0))
        sway = rng.uniform(3, 9)
        ph = rng.uniform(0, 6.28)
        y = (y0 + speed * ms / 1000.0) % (_H + 12) - 6
        x = x0 + math.sin(ms / 1000.0 * 0.9 + ph) * sway
        a = (0.28 + 0.5 * (size / 3.0)) * _zone_fade(x, y)
        if a <= 0.02:
            continue
        p.setBrush(QColor(255, 255, 255, int(255 * min(0.9, a))))
        p.drawEllipse(QPointF(x, y), size / 2, size / 2)


def _snow_cap(p: QPainter, x0: int, x1: int, y: int, seed: int) -> None:
    """막대 위에 쌓인 눈 (x0~x1)."""
    if x1 - x0 < 4:
        return
    white = QColor(255, 255, 255, 235)
    n = (x1 - x0) // 2
    for i in range(n):
        gx = x0 // 2 + i  # 막대 위 고정 자리 → 캐릭터가 지나가도 눈 모양이 흔들리지 않는다
        wave = 2.6 + 1.5 * math.sin(gx / 6.5 + seed) + 0.9 * math.sin(gx / 2.3 + seed * 1.7)
        up = int(max(1, min(5, round(wave), 1 + min(i, n - 1 - i))))
        p.fillRect(QRect(x0 + i * 2, y - up, 2, up), white)


def _letter_hat(p: QPainter, font: QFont, dpr: float) -> None:
    f = QFont(font)
    f.setPixelSize(22)
    f.setWeight(QFont.Weight.Bold)
    tight = QFontMetrics(f).tightBoundingRect("B")
    bx, top = 30 + tight.left(), 42 + tight.top()
    pm = sprite_pixmap("letter_hat", dpr)
    w, h = _sprite_w("letter_hat"), len(sx.SPRITES["letter_hat"]) * _SCALE
    # 챙의 그늘 줄만 글자 윗변에 걸치게 얹는다 (글자 윗부분을 가리지 않게)
    x = int(round(bx + tight.width() * 0.5 - w / 2 - 4))
    p.drawPixmap(QPoint(x, top - h + 2), pm)


def _bulb(p: QPainter, bx: int, dot_y: int, color: str, lit: bool) -> None:
    col = QColor(color)
    p.setPen(Qt.PenStyle.NoPen)
    if lit:
        glow = QRadialGradient(QPointF(bx + 4, dot_y + 5), 11)
        g0 = QColor(col)
        g0.setAlpha(120)
        g1 = QColor(col)
        g1.setAlpha(0)
        glow.setColorAt(0, g0)
        glow.setColorAt(1, g1)
        p.setBrush(glow)
        p.drawEllipse(QPointF(bx + 4, dot_y + 5), 11, 11)
    else:
        col.setAlphaF(0.38)
    p.setBrush(QColor(sx.SPLASH_SOCKET))
    p.drawRect(QRectF(bx + 2.5, dot_y - 2, 3, 3))
    p.setBrush(col)
    p.drawEllipse(QRectF(bx, dot_y + 0.5, 8, 9))


def paint_splash_decor(
    p: QPainter,
    font: QFont,
    ms: int,
    prog: float,
    dot_i: int,
    char: str,
    act: Optional[int],
    dpr: float = 1.0,
) -> None:
    """시작 화면을 다 그린 바로 뒤에 덧그린다.

    ms: 시작 화면이 뜬 뒤 흐른 시간. prog: 진행률(0~1). dot_i: 아래 점 번호.
    act: 막대가 다 찬 뒤 흐른 시간(아직이면 None).
    """
    seed = _SPLASH_SEED
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0.5, 0.5, _W - 2, _H - 2), 8, 8)
    p.save()
    try:
        p.setClipPath(clip)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bar = _BAR
        head = bar.left() + int(bar.width() * prog)
        done = act is not None

        _snow_field(p, ms, seed, _SNOW_COUNT)

        # 캐릭터는 소품까지 막대 위에 올라설 자리(46px)에서 기다렸다가 막대가 따라오면 달린다
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        cx = max(bar.left() + 46, min(bar.right() - 12, head))
        _snow_cap(p, cx + 14, bar.right() - 2, bar.top(), seed)  # 아직 안 채워진 막대 위 눈
        _letter_hat(p, font, dpr)

        # 막대 위를 달리는 캐릭터 (달리는 쪽이 오른쪽이라 좌우를 뒤집어 그린다)
        moving = head >= cx and not done
        hop = -3 if moving and (ms // 110) % 2 == 0 else 0
        lag = -2 if moving and ((ms - 70) // 110) % 2 == 0 else 0
        if act is not None:  # 다 차면 한 번만 폴짝 (화면이 사라지기 전에 끝난다)
            hop = round(sx.arc(act, 0, 320, 10))
        foot = bar.top() + 2 + _FOOT_EXTRA[char] * _SCALE
        gx = cx - (60 - _BODY_CENTER[char] * _SCALE)
        gy = foot - 64
        p.fillRect(QRect(cx - 12, bar.top() - 1, 24, 2), QColor(0, 0, 0, 60))
        for k in range(4):  # 지나온 자리에 뒤로 튀는 눈가루
            tx = cx - 58 - k * 9
            if tx > bar.left() + 2 and moving:
                ph = ((ms // 90) + k * 2) % 6
                p.setOpacity(max(0.0, 0.9 - ph * 0.16))
                p.fillRect(
                    QRect(tx - ph, bar.top() - 3 - (ph * (5 - ph)) // 2 - (k % 2) * 2, 2, 2),
                    QColor(sx.BUBBLE_SNOW),
                )
        p.setOpacity(1.0)
        draws = [d for d in sx.scene(char, ms, None, _SCALE)["draws"] if d[0] not in _SKIP_ON_BAR]  # type: ignore[union-attr]
        for body_pass in (False, True):  # 소품 먼저, 몸은 그 위에
            for name, x, y in draws:
                if name.startswith(_BODY_PREFIX) != body_pass:
                    continue
                dy = hop if body_pass else lag
                p.drawPixmap(
                    QPoint(gx + 60 - x - _sprite_w(name), gy + 20 + y + dy),
                    sprite_pixmap(name, dpr, mirror=True),
                )

        # 아래 점 4개 → 전구
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        dot_y = _H - 38
        p.fillRect(QRect(_W // 2 - 32, dot_y - 6, 72, 22), _splash.BG)
        wire = QPen(QColor(sx.SPLASH_WIRE))
        wire.setWidthF(1.2)
        p.setPen(wire)
        p.drawLine(_W // 2 - 30, dot_y - 2, _W // 2 + 38, dot_y - 2)
        active = dot_i // 4
        for i in range(4):
            _bulb(p, _W // 2 - 24 + i * 16, dot_y, sx.SPLASH_BULB_COLORS[i], i == active or done)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # 다 차면 별·조각이 튄다 (첫 묶음만)
        if act is not None:
            for part in sx.burst(char, seed, _SCALE):
                if part[5] > 100:
                    continue
                hit = sx.particle_at(part, act + part[5], _SCALE)
                if hit:
                    name, x, y, alpha = hit
                    p.setOpacity(alpha)
                    p.drawPixmap(
                        QPoint(gx + 60 - x - _sprite_w(name), gy + 20 + y),
                        sprite_pixmap(name, dpr),
                    )
            p.setOpacity(1.0)
    finally:
        p.restore()


__all__ = [
    "XmasMascot",
    "add_xmas_mascot",
    "paint_splash_decor",
    "sprite_image",
    "sprite_pixmap",
]
