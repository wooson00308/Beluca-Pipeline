"""Tests for bpe.core.confirm_recipients — 컨펌 노트 받는 사람(To) 규칙."""

from __future__ import annotations

from bpe.core.confirm_recipients import (
    SOURCE_ARTIST,
    SOURCE_ASSIGNEES,
    SOURCE_MISSING,
    pick_artist,
    pick_confirm_recipients,
    preview_confirm_recipients,
)

WHALE = {"type": "Group", "id": 1985, "name": "웨일"}
LAST = {"type": "Group", "id": 236, "name": "라스트브이에프엑스"}
KIM = {"type": "HumanUser", "id": 11, "name": "김작가"}
LEE = {"type": "HumanUser", "id": 12, "name": "이작가"}
API = {"type": "ApiUser", "id": 3, "name": "belucaAPI 1.0"}


def test_vendor_artist_wins_when_task_has_no_assignee() -> None:
    links, names, src = pick_confirm_recipients([WHALE], [])
    assert links == [{"type": "Group", "id": 1985}] and names == ["웨일"] and src == SOURCE_ARTIST


def test_vendor_artist_adds_people_but_not_other_groups() -> None:
    links, names, _ = pick_confirm_recipients([WHALE], [KIM, LAST])
    assert links == [{"type": "Group", "id": 1985}, {"type": "HumanUser", "id": 11}]
    assert names == ["웨일", "김작가"]


def test_inhouse_artist_keeps_everyone_who_received_before() -> None:
    links, names, src = pick_confirm_recipients([LEE], [KIM, LEE, LAST])
    assert names == ["이작가", "김작가", "라스트브이에프엑스"] and src == SOURCE_ARTIST
    assert len(links) == 3  # 같은 사람은 한 번만


def test_api_or_missing_artist_falls_back_to_assignees() -> None:
    for artists in ([API], [], [None]):
        links, names, src = pick_confirm_recipients(artists, [KIM, LAST])
        assert names == ["김작가", "라스트브이에프엑스"] and src == SOURCE_ASSIGNEES
        assert links == [{"type": "HumanUser", "id": 11}, {"type": "Group", "id": 236}]


def test_nobody_is_missing() -> None:
    assert pick_confirm_recipients([API], None) == ([], [], SOURCE_MISSING)
    assert pick_confirm_recipients([], [API, {"type": "Group"}]) == ([], [], SOURCE_MISSING)


def test_twin_vendor_artist_beats_inhouse_uploader_of_lut() -> None:
    # 원본은 업체가, _lut 는 사내 사람이 올린 쌍 — 어느 쪽에 노트가 붙어도 업체에 간다
    assert pick_artist([KIM, WHALE]) == {"type": "Group", "id": 1985, "name": "웨일"}
    assert pick_artist([KIM, LEE])["id"] == 11
    assert pick_artist([API]) is None


def test_preview_texts() -> None:
    row = {"uploader_type": "Group", "uploader_name": "웨일", "task_assignees": [KIM, LAST]}
    assert preview_confirm_recipients(row) == "받는 사람: 웨일 외 1명"
    row = {"uploader_type": "HumanUser", "uploader_name": "이작가", "task_assignees": [LEE]}
    assert preview_confirm_recipients(row) == "받는 사람: 이작가"
    row = {"uploader_type": "ApiUser", "uploader_name": "belucaAPI", "task_assignees": [KIM]}
    assert preview_confirm_recipients(row) == "받는 사람: 담당 1명"
    assert preview_confirm_recipients({"uploader_type": "", "task_assignees": []}) == (
        "⚠ 받는 사람 없음"
    )
    assert preview_confirm_recipients({"task_assignees": []}) == "받는 사람: 보낼 때 정함"
    assert preview_confirm_recipients(None) == "받는 사람: 보낼 때 정함"
