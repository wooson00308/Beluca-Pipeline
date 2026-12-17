"""Tests for bpe.shotgrid.users."""

from __future__ import annotations

from typing import Any, Dict, List

from bpe.shotgrid.users import (
    list_project_assignees,
    normalize_human_user_search_query,
    search_human_users,
)
from tests.shotgrid.mock_sg import MockShotgun

_PROJ = {"type": "Project", "id": 10}
_OTHER_PROJ = {"type": "Project", "id": 20}


def _hu(uid: int, name: str = "") -> Dict[str, Any]:
    """Task.task_assignees 안의 사람 링크(ShotGrid 처럼 id·type·name 만)."""
    return {"type": "HumanUser", "id": uid, "name": name}


def _add_user(sg: MockShotgun, uid: int, name: str, login: str) -> None:
    sg._add_entity(
        "HumanUser",
        {"id": uid, "name": name, "login": login, "email": f"{login}@ex.com"},
    )


def _add_task(sg: MockShotgun, project: Dict[str, Any], assignees: List[Dict[str, Any]]) -> None:
    sg._add_entity("Task", {"project": project, "task_assignees": assignees})


class TestNormalizeHumanUserSearchQuery:
    def test_empty(self) -> None:
        assert normalize_human_user_search_query("") == ""
        assert normalize_human_user_search_query("   ") == ""

    def test_plain_short_query_unchanged(self) -> None:
        assert normalize_human_user_search_query("yklee") == "yklee"
        assert normalize_human_user_search_query("김작가") == "김작가"

    def test_display_format_yields_email(self) -> None:
        s = "이영규 yklee yklee@lennon.co.kr (yklee@lennon.co.kr)"
        assert normalize_human_user_search_query(s) == "yklee@lennon.co.kr"


class TestSearchHumanUsers:
    def test_finds_by_normalized_email_from_display_string(self) -> None:
        sg = MockShotgun()
        sg._add_entity(
            "HumanUser",
            {
                "id": 1079,
                "name": "이영규 yklee",
                "login": "yklee@lennon.co.kr",
                "email": "yklee@lennon.co.kr",
            },
        )
        q = "이영규 yklee yklee@lennon.co.kr (yklee@lennon.co.kr)"
        hits = search_human_users(sg, q)
        assert len(hits) == 1
        assert hits[0]["id"] == 1079

    def test_name_search_still_works(self) -> None:
        sg = MockShotgun()
        sg._add_entity(
            "HumanUser",
            {
                "id": 1,
                "name": "Alice",
                "login": "alice",
                "email": "a@ex.com",
            },
        )
        hits = search_human_users(sg, "Ali")
        assert len(hits) == 1


class TestListProjectAssignees:
    def test_user_only_on_late_tasks_is_listed(self) -> None:
        """Task 가 2,000개를 넘어도 맨 뒤 Task 에만 배정된 새 사람이 빠지지 않는다."""
        sg = MockShotgun()
        _add_user(sg, 1, "기존 old", "old")
        _add_user(sg, 2, "신입 new", "new")
        for _ in range(2500):
            _add_task(sg, _PROJ, [_hu(1, "기존 old")])
        _add_task(sg, _PROJ, [_hu(2, "신입 new")])

        users = list_project_assignees(sg, 10)

        assert [u["id"] for u in users] == [1, 2]

    def test_skips_tasks_without_assignee_and_groups(self) -> None:
        sg = MockShotgun()
        _add_user(sg, 1, "Alice", "alice")
        _add_task(sg, _PROJ, [])
        _add_task(sg, _PROJ, [{"type": "Group", "id": 7, "name": "업체"}])
        _add_task(sg, _PROJ, [{"type": "Group", "id": 7, "name": "업체"}, _hu(1, "Alice")])

        users = list_project_assignees(sg, 10)

        assert [u["id"] for u in users] == [1]

    def test_dedupes_and_sorts_by_name(self) -> None:
        sg = MockShotgun()
        _add_user(sg, 1, "Charlie", "charlie")
        _add_user(sg, 2, "alice", "alice")
        _add_user(sg, 3, "Bob", "bob")
        _add_task(sg, _PROJ, [_hu(1, "Charlie"), _hu(3, "Bob")])
        _add_task(sg, _PROJ, [_hu(2, "alice"), _hu(1, "Charlie")])
        _add_task(sg, _PROJ, [_hu(3, "Bob")])

        users = list_project_assignees(sg, 10)

        assert [u["name"] for u in users] == ["alice", "Bob", "Charlie"]

    def test_ignores_other_projects(self) -> None:
        sg = MockShotgun()
        _add_user(sg, 1, "Alice", "alice")
        _add_user(sg, 2, "Bob", "bob")
        _add_task(sg, _PROJ, [_hu(1, "Alice")])
        _add_task(sg, _OTHER_PROJ, [_hu(2, "Bob")])

        users = list_project_assignees(sg, 10)

        assert [u["id"] for u in users] == [1]

    def test_fills_login_and_email_from_human_user(self) -> None:
        sg = MockShotgun()
        _add_user(sg, 1, "Alice", "alice")
        _add_task(sg, _PROJ, [_hu(1, "Alice")])

        users = list_project_assignees(sg, 10)

        assert users == [{"id": 1, "name": "Alice", "login": "alice", "email": "alice@ex.com"}]

    def test_empty_project(self) -> None:
        assert list_project_assignees(MockShotgun(), 10) == []
