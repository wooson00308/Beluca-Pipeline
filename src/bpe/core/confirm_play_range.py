"""컨펌 창 재생 구간(누크의 In·Out) 계산 — 순수 함수.

번호는 모두 0부터 세는 프레임 번호(현재버전 기준)다. 구간이 없으면 ``None``.
"""

from __future__ import annotations

from typing import Optional, Tuple

Range = Tuple[Optional[int], Optional[int]]


def bounds(count: int, in_idx: Optional[int], out_idx: Optional[int]) -> Tuple[int, int]:
    """재생할 첫·끝 번호. 구간이 없으면 영상 처음·끝."""
    last = max(0, int(count) - 1)
    lo = 0 if in_idx is None else max(0, min(last, int(in_idx)))
    hi = last if out_idx is None else max(0, min(last, int(out_idx)))
    if hi < lo:
        return 0, last
    return lo, hi


def mark_in(index: int, in_idx: Optional[int], out_idx: Optional[int]) -> Range:
    """지금 프레임을 시작점으로. 끝점보다 뒤면 끝점을 지운다(누크처럼 새 점이 이긴다).

    이미 시작점인 프레임에서 한 번 더 누르면 시작점을 지운다.
    """
    if in_idx is not None and int(index) == in_idx:
        return None, out_idx
    if out_idx is not None and index > out_idx:
        out_idx = None
    return int(index), out_idx


def mark_out(index: int, in_idx: Optional[int], out_idx: Optional[int]) -> Range:
    """지금 프레임을 끝점으로. 시작점보다 앞이면 시작점을 지운다.

    이미 끝점인 프레임에서 한 번 더 누르면 끝점을 지운다.
    """
    if out_idx is not None and int(index) == out_idx:
        return in_idx, None
    if in_idx is not None and index < in_idx:
        in_idx = None
    return in_idx, int(index)


def next_index(
    index: int, count: int, loop: bool, in_idx: Optional[int], out_idx: Optional[int]
) -> Optional[int]:
    """재생 중 다음 프레임. 끝(또는 끝점)에 닿으면 반복이면 처음(또는 시작점), 아니면 ``None``."""
    if count <= 0:
        return None
    lo, hi = bounds(count, in_idx, out_idx)
    if index < lo or index > hi:  # 구간 밖에 있으면 구간 처음으로
        return lo
    if index >= hi:
        return lo if loop else None
    return index + 1


def start_index(index: int, count: int, in_idx: Optional[int], out_idx: Optional[int]) -> int:
    """재생을 누를 때 시작할 프레임. 구간 밖이거나 끝에 서 있으면 처음(시작점)부터."""
    lo, hi = bounds(count, in_idx, out_idx)
    if index < lo or index >= hi:
        return lo
    return index
