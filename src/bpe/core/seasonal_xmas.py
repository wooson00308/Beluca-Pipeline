"""시즌 이벤트(크리스마스) 장식 — 표시 기간, 인사말, 도트 그림, 움직임 시간표.

GUI 없이 표준 라이브러리만 사용한다. 화면 쪽은 ``bpe.gui.widgets.xmas_decor``.
여기서는 "몇 ms 에 무엇을 어디에 그릴지"만 계산한다.

캐릭터 4종(빨간 코 순록·산타 할아버지·눈사람·쿠키 인형) 중 하나가 앱을 켤 때마다
무작위로 정해지고, 사이드바와 시작 화면에 같은 캐릭터가 나온다.

기간이 지나면 날짜 판단만으로 장식이 저절로 사라진다. 흔적까지 지우려면 이 파일,
``gui/widgets/xmas_decor.py``, ``tests/core/test_seasonal_xmas.py``,
``tests/gui/test_xmas_decor.py`` 를 지우고 ``main_window.py`` 의 ``add_xmas_mascot``
호출 한 줄(과 import), ``splash.py`` 의 ``_xmas`` 로 시작하는 부분을 빼면 된다.
설정 파일(settings.json)에는 아무것도 저장하지 않는다.
"""

from __future__ import annotations

import math
import random
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

# 표시 기간(양 끝 포함). 12/27 0시가 되면 사라진다.
XMAS_START = date(2026, 12, 20)
XMAS_END = date(2026, 12, 26)

GRID_W, GRID_H = 30, 22

PALETTE: Dict[str, str] = {
    "W": "#FFFFFF",
    "w": "#CFCAD6",
    "P": "#F2A0B8",
    "K": "#2a1d10",
    "R": "#D93A3A",
    "r": "#A3262B",
    "S": "#F6F1E6",
    "s": "#CFC5B3",
    "G": "#3E9A57",
    "g": "#2A6E3D",
    "H": "#7CC98A",
    "Y": "#F5CF4A",
    "y": "#C99A22",
    "h": "#FFF2A8",
    "B": "#8A5A3B",
    "b": "#5E3B22",
    "C": "#BFD8EE",
    "c": "#F1DDBF",
    "O": "#F07A1A",
    "U": "#3C7FD1",
    "u": "#2A5C9E",
    "T": "#B07A4E",
    "t": "#7E5233",
    "F": "#F7CBA6",
    "p": "#E9908A",
    "N": "#FF5A4A",
    "n": "#FFC9A0",
    "J": "#C98A4B",
    "j": "#8E5A2B",
    "M": "#F4F4F8",
    "m": "#B9C3D6",
    "D": "#565B75",
    "d": "#3A3E52",
}

Rows = Tuple[str, ...]


def is_xmas_active(today: date) -> bool:
    """오늘 크리스마스 장식을 보여줄지 여부."""
    return XMAS_START <= today <= XMAS_END


# ── 도트 도우미 ───────────────────────────────────────────────────────
def _pad(rows: Sequence[str]) -> Rows:
    w = max(len(r) for r in rows)
    return tuple(r.ljust(w, ".") for r in rows)


def _swap(rows: Sequence[str], table: Dict[str, str], only: Optional[Sequence[int]] = None) -> Rows:
    out = []
    for i, r in enumerate(rows):
        if only is None or i in only:
            r = "".join(table.get(k, k) for k in r)
        out.append(r)
    return tuple(out)


def _squash(rows: Sequence[str]) -> Rows:
    """한 칸 움츠린 그림: 발 바로 위 한 줄을 빼고 위에 빈 줄을 넣는다."""
    rows = list(rows)
    del rows[-2]
    return tuple(["." * len(rows[0])] + rows)


def _dots(w: int, h: int, pts: Sequence[Tuple[int, int]], key: str) -> Rows:
    g = [["."] * w for _ in range(h)]
    for x, y in pts:
        g[y][x] = key
    return tuple("".join(r) for r in g)


# ── 1. 빨간 코 순록 ───────────────────────────────────────────────────
DEER: Rows = (
    ".B.B......B.B.",
    ".BBB......BBB.",
    "..B.B....B.B..",
    "...BB....BB...",
    "....B....B....",
    ".tt.TTTTTT.tt.",
    "..ttTTTTTTtt..",
    "...TTTTTTTT...",
    "...TKTTTTKT...",
    "...TpTTTTpT...",
    "...TTccccTT...",
    "....ccNNcc....",
    ".....cccc.....",
    "....TTTTTT....",
    "...TTccccTT...",
    "...TTccccTT...",
    "...TT.TT.TT...",
    "...bb.bb.bb...",
)
_DEER_GLOW: List[str] = list(DEER)
_DEER_GLOW[10] = "...TTnccnTT..."
_DEER_GLOW[11] = "....ncNNcn...."
_DEER_GLOW[12] = ".....cnnc....."
SLED: Rows = (
    "..RRR.UUU....",
    "..RYR.UYU.SS.",
    "..RRR.UUU.SS.",
    "RRRRRRRRRRRR.",
    ".rrrrrrrrrrr.",
    "Y..Y.....Y..Y",
    ".YYYYYYYYYYY.",
)
SLED_HOP: Rows = SLED[:3] + (".............",) + SLED[3:]  # 선물이 한 칸 튄 모습

# ── 2. 산타 할아버지 ──────────────────────────────────────────────────
SANTA: Rows = (
    ".........S....",
    "......RRrS....",
    ".....RRRr.....",
    "....RRRRR.....",
    "..SSSSSSSSS...",
    "..FFFFFFFFF...",
    "..FKFFFFKFF...",
    "..FFFFppFFF...",
    ".SSSSSSSSSSS..",
    ".SSSsSSSsSSS..",
    "..SSSSSSSSS...",
    "..RSSSSSSSR...",
    ".RRRSSSSSRRR..",
    ".RRRRRRRRRRR..",
    ".bbbbbYbbbbb..",
    ".RRRRRRRRRRR..",
    "..KKK...KKK...",
)
_SANTA_POM = ("..............", "......RRrSS...") + SANTA[2:]  # 모자 방울이 옆으로
_SANTA_LAUGH: List[str] = list(SANTA)
_SANTA_LAUGH[6] = "..FtFFFFtFF..."  # 웃는 눈
_SANTA_LAUGH[7] = "..FFFpKKpFF..."  # 벌린 입
SACK: Rows = (  # 목을 노란 끈으로 묶고 빨간 천을 덧댄 자루
    "...JJ.JJ...",
    "....JJJ....",
    "....YYY....",
    "...JJJJJ...",
    "..JJJJJJJ..",
    ".JJJRRJJJJ.",
    "JJJJRRJJJJj",
    "JJJJJJJJJjj",
    ".jjjjjjjjj.",
)
GIFT_BLUE: Rows = ("..Y..", "UUYUU", "YYYYY", "UUYUU", "uuYuu")
GIFT_RED: Rows = ("..Y..", "RRYRR", "YYYYY", "RRYRR", "rrYrr")

# ── 3. 눈사람 ─────────────────────────────────────────────────────────
SNOW_HAT: Rows = ("...DDDd...", "...DDDd...", "..DDRRDd..")
SNOW_BODY: Rows = (
    "...SSSS...",
    "..SKSSKS..",
    "..SSSOOS..",
    "..sSSSSs..",
    "..RRRRRRR.",
    ".SSSSSSRr.",
    "SSSSKSSSSs",
    "SSSSSSSSSs",
    "SSSSKSSSSs",
    "sSSSSSSSss",
    ".sssssss..",
)
# 나뭇가지 팔: 칸 좌표는 30x22 그림 기준, 그림은 (1,12) 에서 시작하는 16x6 조각
_ARMS = {
    "up": ((3, 14), (2, 13), (1, 12), (14, 14), (15, 13), (16, 12)),
    "mid": ((3, 15), (2, 15), (1, 15), (14, 15), (15, 15), (16, 15)),
    "down": ((3, 15), (2, 16), (1, 17), (14, 15), (15, 16), (16, 17)),
}
MINI_TREE: Rows = (
    "...Y...",
    "..GGg..",
    ".GRGGg.",
    "..GGg..",
    ".GGYGg.",
    "GGGGGRg",
    "...b...",
)
_TREE_B = (MINI_TREE[0],) + _swap(MINI_TREE[1:], {"R": "Y", "Y": "R"})

# ── 4. 쿠키 인형 ──────────────────────────────────────────────────────
_RIBBON = ("...RRr......", "...SSSSS....")
_COOKIE_MID = (
    "....jjjj....",
    "...jJJJJj...",
    "..jJKJJKJj..",
    "..jJJJJJJj..",
    "..jJMJJMJj..",
    "...jJMMJj...",
    "jjjJJJJJJjjj",
    "JMJJJRJJJJMJ",
    "jJJJJJJJJJJj",
    "...JJJRJJJ..",
    "...JJJJJJJ..",
    "..JJJJ.JJJJ.",
    ".JMJJ...JJMJ",
    ".jjj.....jjj",
)
_COOKIE_UP = (
    "....jjjj..JM",
    "...jJJJJj.JJ",
    "..jJKJJKJjJJ",
    "..jJJJJJJjJ.",
    "..jJMJJMJjJ.",
    "...jJMMJjJ..",
    "jjjJJJJJJJ..",
    "JMJJJRJJJJ..",
    "jJJJJJJJJ...",
    "...JJJRJJJ..",
    "...JJJJJJJ..",
    "..JJJJ.JJJJ.",
    ".JMJJ...JJMJ",
    ".jjj.....jjj",
)
COOKIE: Rows = _RIBBON + _COOKIE_MID
COOKIE_WAVE: Rows = _RIBBON + _COOKIE_UP
MILK: Rows = (  # 입구 선과 닫힌 손잡이가 있는 우유잔
    "mmmmmmm..",
    "mWWWWWm..",
    "mmmmmmmmm",
    "mMMMMMm.m",
    "mMMMMMm.m",
    "mMMMMMmmm",
    ".mmmmm...",
)
PLATE: Rows = ("m" * 13, ".mmmmmmmmmmm.")

# ── 튀는 조각·반짝이 ──────────────────────────────────────────────────
SNOWFLAKE: Rows = ("..C..", "C.h.C", ".hCh.", "C.h.C", "..C..")
P_STAR: Rows = _pad(("..Y..", ".YhY.", "YYhYY", ".YYY."))
P_COOKIE: Rows = (".JJJ.", "JJjJJ", "JJJJJ", "JjJJJ", ".JJJ.")  # 초코칩 쿠키
P_BELL: Rows = ("..b..", ".YYY.", "YYhYY", "yyyyy")
P_DROP: Rows = (".M.", "MMM", "mMm")
TWINKLE_A: Rows = ("..h..", "..h..", "hhWhh", "..h..", "..h..")
TWINKLE_B: Rows = (".....", "..h..", ".hWh.", "..h..", ".....")

# 말풍선·시작 화면 장식
HOLLY: Rows = (
    "GG...GG",
    "GGG.GGG",
    ".GgRgG.",
    "..RRR..",
    "...R...",
)
LETTER_HAT: Rows = (  # 글자 B 에 씌우는 산타 모자 (살짝 기운 모양으로 그려 둠)
    "......rSS.",
    "....RRRSS.",
    "...RRRRr..",
    "..RRRRRr..",
    ".RRRRRRRr.",
    "SSSSSSSSS.",
    ".sSSSSSSSs",
)

SPRITES: Dict[str, Rows] = {
    "deer": DEER,
    "deer_blink": _swap(DEER, {"K": "t"}, only=(8,)),
    "deer_glow": tuple(_DEER_GLOW),
    "deer_squash": _squash(tuple(_DEER_GLOW)),
    "sled": SLED,
    "sled_hop": SLED_HOP,
    "santa": SANTA,
    "santa_blink": _swap(SANTA, {"K": "t"}, only=(6,)),
    "santa_pom": _SANTA_POM,
    "santa_laugh": tuple(_SANTA_LAUGH),
    "santa_laugh_pom": _SANTA_POM[:2] + tuple(_SANTA_LAUGH)[2:],
    "santa_squash": _squash(SANTA),
    "sack": SACK,
    "gift_blue": GIFT_BLUE,
    "gift_red": GIFT_RED,
    "snow_hat": SNOW_HAT,
    "snow_body": SNOW_BODY,
    "snow_body_blink": _swap(SNOW_BODY, {"K": "s"}, only=(1,)),
    "arms_up": _dots(16, 6, [(x - 1, y - 12) for x, y in _ARMS["up"]], "b"),
    "arms_mid": _dots(16, 6, [(x - 1, y - 12) for x, y in _ARMS["mid"]], "b"),
    "arms_down": _dots(16, 6, [(x - 1, y - 12) for x, y in _ARMS["down"]], "b"),
    "tree": MINI_TREE,
    "tree_b": _TREE_B,
    "ground": ("C" * 30,),
    "cookie": COOKIE,
    "cookie_blink": _swap(COOKIE, {"K": "j"}, only=(4,)),
    "cookie_wave": COOKIE_WAVE,
    "cookie_squash": _squash(COOKIE),
    "milk": MILK,
    "plate": PLATE,
    "pt_snow": SNOWFLAKE,
    "pt_star": P_STAR,
    "pt_cookie": P_COOKIE,
    "pt_bell": P_BELL,
    "pt_drop": P_DROP,
    "twinkle_a": TWINKLE_A,
    "twinkle_b": TWINKLE_B,
    "holly": HOLLY,
    "letter_hat": LETTER_HAT,
}

# ── 대사 ──────────────────────────────────────────────────────────────
GREET_COMMON: Tuple[str, ...] = (
    "메리 크리스마스!",
    "따뜻한 연말 보내세요",
    "올 한 해 정말 수고 많으셨어요",
    "연말 마감, 조금만 더 힘내요!",
    "렌더 걸어 두고 케이크 한 조각 어때요?",
    "새해엔 리테이크 없이 한 번에 통과!",
    "내년에도 같이 좋은 그림 만들어요",
    "감기 조심하세요, 따뜻하게 입고요",
)
GREET_BY_CHAR: Dict[str, Tuple[str, ...]] = {
    "deer": ("제 코 반짝이는 거 보셨어요?", "썰매 끌 준비 끝!", "오늘 밤 하늘길 안 막히길"),
    "santa": (
        "올해 착한 어른이었죠? 선물 받아요!",
        "자루 속은 비밀이에요",
        "굴뚝 대신 사이드바로 왔어요",
    ),
    "snowman": (
        "여기 따뜻해서 조금 녹을 것 같아요",
        "눈 오면 같이 놀아요",
        "당근 코, 오늘도 멀쩡해요",
    ),
    "cookie": ("저 먹으면 안 돼요!", "우유 옆이 제일 편해요", "오늘 하루도 바삭하게!"),
}

CHAR_KEYS: Tuple[str, ...] = ("deer", "santa", "snowman", "cookie")
CHAR_PARTS: Dict[str, Tuple[str, ...]] = {
    "deer": ("pt_snow", "pt_bell", "pt_star"),
    "santa": ("pt_star", "pt_snow", "pt_star"),
    "snowman": ("pt_snow", "pt_star", "pt_snow"),
    "cookie": ("pt_cookie", "pt_drop", "pt_star"),
}
# 조각이 튀어나오는 자리 (칸). 머리·소품 위에서 시작해 몸 바깥쪽으로만 튄다.
CHAR_BURST_AT: Dict[str, Tuple[int, int]] = {
    "deer": (6, 1),
    "santa": (21, 8),
    "snowman": (7, 3),
    "cookie": (19, 8),
}
# 조각 5개가 튀는 방향 (-1 왼쪽, 1 오른쪽). 소품에서 튀는 캐릭터는 몸 반대쪽으로만.
CHAR_BURST_SIDES: Dict[str, Tuple[int, ...]] = {
    "deer": (-1, 1, 1, -1, 1),
    "santa": (1, 1, 1, 1, 1),
    "snowman": (-1, 1, 1, -1, 1),
    "cookie": (1, 1, 1, 1, 1),
}
ACTION_MS: Dict[str, int] = {"deer": 900, "santa": 1150, "snowman": 900, "cookie": 1050}


def greetings_for(char: str) -> Tuple[str, ...]:
    """그 캐릭터 대사와 공통 대사를 번갈아 섞은 순서."""
    own, common = GREET_BY_CHAR[char], GREET_COMMON
    out: List[str] = []
    for i in range(max(len(own), len(common))):
        if i < len(own):
            out.append(own[i])
        if i < len(common):
            out.append(common[i])
    return tuple(out)


def pick_character(rng: Optional[random.Random] = None) -> str:
    """캐릭터 4종 중 하나를 무작위로 고른다."""
    return (rng or random).choice(CHAR_KEYS)


_SESSION_CHAR: Optional[str] = None


def session_character() -> str:
    """이번 실행에서 쓸 캐릭터. 처음 부를 때 한 번 정하고 앱을 끌 때까지 같다."""
    global _SESSION_CHAR
    if _SESSION_CHAR is None:
        _SESSION_CHAR = pick_character()
    return _SESSION_CHAR


# ── 움직임 ────────────────────────────────────────────────────────────
Draw = Tuple[str, int, int]  # (그림 이름, x px, y px) — 도트 1칸 = scale px


def arc(ms: float, start: float, dur: float, height: float) -> float:
    """뛰어오르는 높이(px, 위가 음수). 구간 밖이면 0."""
    if not start <= ms < start + dur:
        return 0.0
    u = (ms - start) / dur
    return -height * 4 * u * (1 - u)


def _in(ms: float, a: float, b: float) -> bool:
    return a <= ms < b


def _blink(idle_ms: int) -> bool:
    c = idle_ms % 3100
    if _in(c, 2200, 2330):
        return True
    return (idle_ms // 3100) % 3 == 2 and _in(c, 2470, 2570)


def _breath(idle_ms: int) -> int:
    return -1 if (idle_ms % 2000) < 900 else 0


def scene(char: str, idle_ms: int, act_ms: Optional[int], scale: int = 2) -> Dict[str, object]:
    """한 순간의 그림 목록.

    idle_ms: 앱을 켠 뒤 흐른 시간. act_ms: 누른 뒤 흐른 시간(누르지 않았으면 None).
    돌려주는 값: {"draws": [(이름, x, y)...], "shadow": (x, y, w) 또는 None}
    좌표는 30x22 그림 왼쪽 위에서 잰 px.
    """
    s = scale
    a = act_ms if act_ms is not None and 0 <= act_ms < ACTION_MS[char] else None
    draws: List[Draw] = []
    shadow: Optional[Tuple[int, int, int]] = None

    if char == "deer":
        sled = "sled"
        sled_dy = 0
        if a is None:
            body = "deer_blink" if _blink(idle_ms) else "deer"
            if _in(idle_ms % 4200, 3000, 3350):
                body = "deer_glow"
            dy = _breath(idle_ms)
        else:
            body = "deer_glow"
            dy = 0
            if _in(a, 0, 70) or _in(a, 370, 440) or _in(a, 660, 730):
                body = "deer_squash"
            dy += round(arc(a, 70, 300, 5 * s) + arc(a, 440, 220, 2.5 * s))
            if _in(a, 390, 480) or _in(a, 680, 760):
                sled, sled_dy = "sled_hop", -1 * s
        lift = max(0, -dy)
        shadow = (2 * s + lift // 2, 22 * s, 12 * s - lift)
        draws.append((sled, 15 * s, 14 * s + sled_dy))
        draws.append((body, 1 * s, 4 * s + dy))
        if body in ("deer_glow", "deer_squash") and (idle_ms // 90) % 2 == 0:
            draws.append(("twinkle_a" if (idle_ms // 180) % 2 else "twinkle_b", 9 * s, 12 * s + dy))

    elif char == "santa":
        sack_dy = 0
        gifts: List[Draw] = []
        if a is None:
            body = "santa_blink" if _blink(idle_ms) else "santa"
            if _in(idle_ms % 3600, 1800, 2250):
                body = "santa_pom"
            dy = _breath(idle_ms)
        else:
            dy = 0
            if _in(a, 0, 60):
                body = "santa_squash"
            elif _in(a, 60, 560):
                k = int((a - 60) // 80)
                body = "santa_laugh_pom" if k % 2 else "santa_laugh"
                dy = -1 * s if k % 2 == 0 else 0
            else:
                body = "santa_laugh" if a < 900 else "santa"
            if _in(a, 170, 250) or _in(a, 400, 470):
                sack_dy = 1
            if _in(a, 200, 760):
                u = (a - 200) / 560
                gifts.append(
                    ("gift_blue", round((18 + 3 * u) * s), 9 * s + round(arc(a, 200, 560, 9 * s)))
                )
            if _in(a, 430, 1080):
                u = (a - 430) / 650
                gifts.append(
                    ("gift_red", round((21 + 4 * u) * s), 9 * s + round(arc(a, 430, 650, 12 * s)))
                )
        shadow = (1 * s, 22 * s, 13 * s)
        draws.extend(gifts)
        draws.append(("sack", 17 * s, 12 * s + sack_dy))
        draws.append((body, 1 * s, 5 * s + dy))

    elif char == "snowman":
        fast = a is not None
        tree = "tree_b" if (idle_ms // (110 if fast else 700)) % 2 else "tree"
        hat_dy, wob, body_dy = 0, 0, 0
        if a is None:
            arms = "arms_up" if _in(idle_ms % 5000, 4000, 4350) else "arms_mid"
            body = "snow_body_blink" if _blink(idle_ms) else "snow_body"
        else:
            body = "snow_body"
            arms = "arms_up" if int(a // 130) % 2 == 0 else "arms_down"
            wob = (1 if int(a // 130) % 2 == 0 else -1) if a < 780 else 0
            hat_dy = round(arc(a, 0, 520, 9 * s))
            if _in(a, 520, 600):
                body_dy = 1
        draws.append(("ground", 0, 21 * s))
        draws.append((tree, 19 * s, 14 * s))
        draws.append((arms, 1 * s + wob, 13 * s + body_dy))
        draws.append((body, 4 * s + wob, 10 * s + body_dy))
        draws.append(("snow_hat", 4 * s + wob, 7 * s + hat_dy + body_dy))

    elif char == "cookie":
        milk_dy = 0
        if a is None:
            body = "cookie_blink" if _blink(idle_ms) else "cookie"
            c = idle_ms % 5200
            if _in(c, 4200, 4760) and int((c - 4200) // 140) % 2 == 0:
                body = "cookie_wave"
            dy = _breath(idle_ms)
        else:
            body, dy = "cookie_wave", 0
            if _in(a, 0, 70) or _in(a, 330, 400) or _in(a, 620, 690):
                body = "cookie_squash"
            elif a >= 690:
                body = "cookie_wave" if int((a - 690) // 110) % 2 == 0 else "cookie"
            dy += round(arc(a, 70, 260, 4 * s) + arc(a, 400, 220, 3 * s))
            if _in(a, 340, 430) or _in(a, 630, 700):
                milk_dy = -1 * s
        draws.append(("plate", 0, 20 * s))
        draws.append(("milk", 17 * s, 13 * s + milk_dy))
        draws.append((body, 0, 4 * s + dy))

    return {"draws": draws, "shadow": shadow}


# ── 가만히 있을 때 내리는 눈 ──────────────────────────────────────────
def flakes(idle_ms: int, seed: int, count: int = 6, scale: int = 2) -> List[Tuple[int, int, float]]:
    """(x px, y px, 불투명도) 목록. 그림 왼쪽 위 기준, 도트 칸에 맞춰 떨어진다."""
    rng = random.Random(seed)
    out: List[Tuple[int, int, float]] = []
    for _ in range(count):
        x0 = rng.uniform(-2, GRID_W + 4)
        period = rng.uniform(5200, 8600)
        phase = rng.uniform(0, 1)
        sway = rng.uniform(0.8, 2.2)
        u = ((idle_ms / period) + phase) % 1.0
        y = -14 + u * (GRID_H + 14)
        x = x0 + math.sin(u * math.tau * 1.5 + phase * 6) * sway
        alpha = min(1.0, u / 0.12, (1 - u) / 0.12)
        out.append((int(x) * scale, int(y) * scale, max(0.0, alpha) * 0.85))
    return out


# ── 눌렀을 때 튀는 조각 ───────────────────────────────────────────────
PARTICLE_MS = 520


def burst(
    char: str, seed: int, scale: int = 2
) -> List[Tuple[str, float, float, float, float, int]]:
    """(그림 이름, x0, y0, vx, vy, 시작 ms). 속도는 px/ms."""
    rng = random.Random(seed)
    parts = CHAR_PARTS[char]
    bx, by = CHAR_BURST_AT[char]
    out = []
    sides = CHAR_BURST_SIDES[char]
    one_way = min(sides) == max(sides)
    for i in range(5):
        lo, hi = (0.02, 0.1) if one_way else (0.055, 0.1)
        out.append(
            (
                parts[i % len(parts)],
                bx * scale + rng.uniform(-2, 2),
                by * scale + rng.uniform(-2, 2),
                sides[i] * rng.uniform(lo, hi) * scale / 2,
                rng.uniform(-0.2, -0.13) * scale / 2,
                (60 if i < 3 else 400),
            )
        )
    return out


def particle_at(p: Tuple[str, float, float, float, float, int], act_ms: int, scale: int = 2):
    """조각 하나의 지금 위치. 사라졌으면 None. 돌려주는 값: (이름, x, y, 불투명도)"""
    name, x0, y0, vx, vy, start = p
    t = act_ms - start
    if not 0 <= t <= PARTICLE_MS:
        return None
    g = 0.00062 * scale / 2
    x = x0 + vx * t
    y = y0 + vy * t + 0.5 * g * t * t
    u = t / PARTICLE_MS
    alpha = 1.0 if u < 0.45 else max(0.0, 1 - (u - 0.45) / 0.55)
    return name, int(round(x)), int(round(y)), alpha


# ── 말풍선 ────────────────────────────────────────────────────────────
# 눈 쌓인 말풍선 색 (크림 바탕, 빨간 테두리, 위에 흰 눈)
BUBBLE_BG = "#FFF7EC"
BUBBLE_BORDER = "#D24646"
BUBBLE_TEXT = "#6E1E1E"
BUBBLE_SNOW = "#FFFFFF"
BUBBLE_SNOW_SHADE = "#CFE0F0"

# 시작 화면 아래 전구 4개 색과 전선·소켓 색
SPLASH_BULB_COLORS: Tuple[str, ...] = ("#E0483F", "#F5CF4A", "#49B36A", "#4D8FE0")
SPLASH_WIRE = "#4a4a4d"
SPLASH_SOCKET = "#6a6a6e"

# 등장 방식: (이름, 길이 ms, 키프레임[(진행률, 가로배율, 세로배율, 위아래 px, 회전°, 불투명도)])
Frame = Tuple[float, float, float, float, float, float]
ENTRANCES: Tuple[Tuple[str, int, Tuple[Frame, ...]], ...] = (
    (
        "눈처럼 톡",
        420,
        (
            (0, 0.9, 0.9, -22, 0, 0),
            (0.5, 1.06, 0.92, 2, 0, 1),
            (0.72, 0.97, 1.05, -3, 0, 1),
            (0.88, 1.01, 0.99, 1, 0, 1),
            (1, 1, 1, 0, 0, 1),
        ),
    ),
    (
        "종처럼 딸랑",
        520,
        (
            (0, 0.5, 0.5, 0, -4, 0),
            (0.22, 1.05, 1.05, 0, 3.5, 1),
            (0.44, 1, 1, 0, -2.5, 1),
            (0.64, 1, 1, 0, 1.5, 1),
            (0.82, 1, 1, 0, -0.8, 1),
            (1, 1, 1, 0, 0, 1),
        ),
    ),
    (
        "선물 뚜껑 팡",
        340,
        (
            (0, 0.2, 0.2, 6, 0, 0),
            (0.55, 1.14, 1.14, -4, 0, 1),
            (0.8, 0.96, 0.96, 0, 0, 1),
            (1, 1, 1, 0, 0, 1),
        ),
    ),
    (
        "마시멜로 쫀득",
        380,
        (
            (0, 1.28, 0.66, 0, 0, 0),
            (0.42, 0.9, 1.13, 0, 0, 1),
            (0.72, 1.05, 0.96, 0, 0, 1),
            (1, 1, 1, 0, 0, 1),
        ),
    ),
    (
        "굴뚝에서 쏙",
        400,
        ((0, 0.82, 0.82, 16, 0, 0), (0.65, 1.02, 1.02, -3, 0, 1), (1, 1, 1, 0, 0, 1)),
    ),
)
BUBBLE_DELAY_MS = 230
BUBBLE_HIDE_MS = 2600
BUBBLE_OUT_MS = 180


def ease(t: float) -> float:
    return t * t * (3 - 2 * t)


def sample(frames: Sequence[Frame], p: float) -> Frame:
    """키프레임 사이 값을 진행률 p(0~1)로 보간."""
    if p <= frames[0][0]:
        return frames[0]
    for a, b in zip(frames, frames[1:]):
        if p <= b[0]:
            t = ease((p - a[0]) / max(1e-6, b[0] - a[0]))
            return tuple(a[i] + (b[i] - a[i]) * t for i in range(6))  # type: ignore[return-value]
    return frames[-1]


def bubble_pose(act_ms: int, mode: int) -> Optional[Tuple[float, float, float, float, float]]:
    """말풍선의 (가로배율, 세로배율, 위아래 px, 회전°, 불투명도). 안 보이면 None."""
    if act_ms < BUBBLE_DELAY_MS or act_ms > BUBBLE_HIDE_MS + BUBBLE_OUT_MS:
        return None
    if act_ms < BUBBLE_HIDE_MS:
        _, dur, frames = ENTRANCES[mode % len(ENTRANCES)]
        return sample(frames, min(1.0, (act_ms - BUBBLE_DELAY_MS) / dur))[1:]
    t = min(1.0, (act_ms - BUBBLE_HIDE_MS) / BUBBLE_OUT_MS)
    sc = max(0.0, 1.0 - t * t)
    op = 1.0 if t < 0.6 else 1.0 - (t - 0.6) / 0.4
    if sc <= 0 or op <= 0:
        return None
    return sc, sc, 0.0, 0.0, op
