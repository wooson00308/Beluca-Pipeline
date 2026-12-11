"""컨펌 창 재생 구간(I·O) 계산."""

from __future__ import annotations

from bpe.core.confirm_play_range import bounds, mark_in, mark_out, next_index, start_index


def test_without_range_plays_whole_clip_like_before() -> None:
    assert bounds(10, None, None) == (0, 9)
    assert next_index(3, 10, True, None, None) == 4
    assert next_index(9, 10, True, None, None) == 0  # 반복이면 처음으로
    assert next_index(9, 10, False, None, None) is None  # 반복이 꺼져 있으면 멈춤
    assert start_index(9, 10, None, None) == 0  # 끝에서 누르면 처음부터
    assert start_index(4, 10, None, None) == 4


def test_range_loops_between_in_and_out() -> None:
    assert next_index(5, 20, True, 3, 6) == 6
    assert next_index(6, 20, True, 3, 6) == 3
    assert next_index(6, 20, False, 3, 6) is None
    assert next_index(12, 20, True, 3, 6) == 3  # 구간 밖이면 시작점으로
    assert start_index(12, 20, 3, 6) == 3
    assert start_index(6, 20, 3, 6) == 3  # 끝점에 서 있으면 시작점부터
    assert start_index(4, 20, 3, 6) == 4


def test_only_one_side_set() -> None:
    assert bounds(20, 5, None) == (5, 19)
    assert bounds(20, None, 8) == (0, 8)
    assert next_index(19, 20, True, 5, None) == 5
    assert next_index(8, 20, True, None, 8) == 0


def test_new_point_wins_when_points_cross() -> None:
    assert mark_in(4, None, 10) == (4, 10)
    assert mark_in(12, 2, 10) == (12, None)  # 끝점보다 뒤에 시작점 → 끝점 지움
    assert mark_out(8, 2, None) == (2, 8)
    assert mark_out(1, 2, 10) == (None, 1)  # 시작점보다 앞에 끝점 → 시작점 지움


def test_out_of_clip_points_are_clamped() -> None:
    assert bounds(6, 2, 50) == (2, 5)
    assert bounds(0, None, None) == (0, 0)
    assert next_index(0, 0, True, None, None) is None


def test_pressing_again_on_the_same_frame_clears_that_point() -> None:
    assert mark_in(4, 4, 10) == (None, 10)
    assert mark_out(10, 4, 10) == (4, None)
