"""크리스마스 시즌 장식: 표시 기간·인사말·도트 그림·움직임 시간표."""

from __future__ import annotations

import random
from datetime import date

import pytest

from bpe.core import seasonal_xmas as sx


def test_period_boundaries() -> None:
    assert not sx.is_xmas_active(date(2026, 12, 19))
    assert sx.is_xmas_active(date(2026, 12, 20))
    assert sx.is_xmas_active(date(2026, 12, 25))
    assert sx.is_xmas_active(date(2026, 12, 26))
    assert not sx.is_xmas_active(date(2026, 12, 27))
    assert not sx.is_xmas_active(date(2027, 12, 25))


def test_sprites_are_rectangular_and_use_known_colors() -> None:
    for name, rows in sx.SPRITES.items():
        assert len({len(r) for r in rows}) == 1, name
        for row in rows:
            for key in row:
                assert key == "." or key in sx.PALETTE, (name, key)


def test_character_tables_cover_all_four() -> None:
    assert sx.CHAR_KEYS == ("deer", "santa", "snowman", "cookie")
    for table in (
        sx.CHAR_PARTS,
        sx.CHAR_BURST_AT,
        sx.CHAR_BURST_SIDES,
        sx.ACTION_MS,
    ):
        assert set(table) == set(sx.CHAR_KEYS)
    for parts in sx.CHAR_PARTS.values():
        for name in parts:
            assert name in sx.SPRITES


@pytest.mark.parametrize("char", sx.CHAR_KEYS)
def test_scene_only_draws_existing_sprites_inside_reach(char: str) -> None:
    moments = [(ms, None) for ms in range(0, 12_000, 50)]
    moments += [(5_000 + act, act) for act in range(0, sx.ACTION_MS[char] + 200, 10)]
    for idle, act in moments:
        sc = sx.scene(char, idle, act, 2)
        assert sc["draws"], (char, idle, act)
        for name, x, y in sc["draws"]:  # type: ignore[union-attr]
            assert name in sx.SPRITES, (char, name)
            # 사이드바(폭 180) 안, 캐릭터 그림에서 위로 48px 안에서만 그린다
            assert -20 <= x <= 120, (char, name, x)
            assert -48 <= y <= 48, (char, name, y)


@pytest.mark.parametrize("char", sx.CHAR_KEYS)
def test_scene_returns_to_idle_after_action(char: str) -> None:
    after = sx.scene(char, 7_000, sx.ACTION_MS[char] + 500, 2)
    idle = sx.scene(char, 7_000, None, 2)
    assert after == idle


@pytest.mark.parametrize("char", sx.CHAR_KEYS)
def test_greetings_are_plain_year_end_lines(char: str) -> None:
    greets = sx.greetings_for(char)
    assert len(greets) == len(set(greets))
    assert set(sx.GREET_COMMON) <= set(greets)
    if char == "cookie":
        assert greets[:2] == ("저 먹으면 안 돼요!", "메리 크리스마스!")
        assert len(greets) == 9
    else:
        assert greets == sx.GREET_COMMON


def test_session_character_is_picked_once(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sx, "_SESSION_CHAR", None)
    first = sx.session_character()
    assert first in sx.CHAR_KEYS
    assert all(sx.session_character() == first for _ in range(20))
    seen = {sx.pick_character(random.Random(i)) for i in range(60)}
    assert seen == set(sx.CHAR_KEYS)


def test_bubble_pose_timeline() -> None:
    for mode in range(len(sx.ENTRANCES)):
        assert sx.bubble_pose(sx.BUBBLE_DELAY_MS - 1, mode) is None
        assert sx.bubble_pose(1_500, mode) == (1, 1, 0, 0, 1)
        assert sx.bubble_pose(sx.BUBBLE_HIDE_MS + sx.BUBBLE_OUT_MS + 1, mode) is None
    for _, dur, frames in sx.ENTRANCES:
        assert dur > 0
        assert frames[0][0] == 0 and frames[-1] == (1, 1, 1, 0, 0, 1)


@pytest.mark.parametrize("char", sx.CHAR_KEYS)
def test_burst_particles_fly_and_fade(char: str) -> None:
    parts = sx.burst(char, 7, 2)
    assert len(parts) == 5
    assert parts == sx.burst(char, 7, 2)  # 같은 씨앗이면 같은 모양
    for part in parts:
        start = part[5]
        assert sx.particle_at(part, start - 1, 2) is None
        assert sx.particle_at(part, start + sx.PARTICLE_MS + 1, 2) is None
        hit = sx.particle_at(part, start + 100, 2)
        assert hit is not None and hit[0] in sx.SPRITES and hit[3] == 1.0


def test_flakes_are_stable_for_a_seed() -> None:
    a = sx.flakes(3_000, 5)
    assert a == sx.flakes(3_000, 5)
    assert len(a) == 6
    assert all(0.0 <= alpha <= 0.85 for _, _, alpha in a)


def test_arc_is_zero_outside_its_window() -> None:
    assert sx.arc(-1, 0, 320, 10) == 0.0
    assert sx.arc(320, 0, 320, 10) == 0.0
    assert sx.arc(160, 0, 320, 10) == pytest.approx(-10.0)
