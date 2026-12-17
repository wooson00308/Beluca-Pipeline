"""My Tasks 상태 칸 — 쓰기 직전 다시 확인하고 바꾸는 함수 시험 (가짜 ShotGrid)."""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

from bpe.shotgrid.errors import ShotGridError
from bpe.shotgrid.tasks import (
    STATUS_CHANGE_ALREADY,
    STATUS_CHANGE_CONFLICT,
    STATUS_CHANGE_ERROR,
    STATUS_CHANGE_NOT_MINE,
    STATUS_CHANGE_OK,
    change_my_task_status,
    change_task_status_checked,
    human_assignee_ids,
)
from tests.shotgrid.mock_sg import MockShotgun

_ME = 7
_OTHER = 8


def _hu(uid: int) -> Dict[str, Any]:
    return {"type": "HumanUser", "id": uid}


def _task(sg: MockShotgun, status: str, assignees: List[Dict[str, Any]], tid: int = 100) -> int:
    sg._add_entity(
        "Task",
        {"id": tid, "content": "comp", "sg_status_list": status, "task_assignees": assignees},
    )
    return tid


def _status(sg: MockShotgun, tid: int) -> str:
    row = sg.find_one("Task", [["id", "is", tid]], ["sg_status_list"])
    return str((row or {}).get("sg_status_list") or "")


def _change(sg: MockShotgun, tid: int, new: str, old: str, **kw: Any) -> Dict[str, Any]:
    return change_task_status_checked(
        sg, tid, new, expected_old=old, field_name="sg_status_list", me_user_id=_ME, **kw
    )


class TestChangeTaskStatusChecked:
    def test_changes_when_mine_and_unchanged(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "cts", [_hu(_ME)])
        res = _change(sg, tid, "pub-s", "cts")
        assert res["result"] == STATUS_CHANGE_OK
        assert res["old"] == "cts"
        assert res["current"] == "pub-s"
        assert _status(sg, tid) == "pub-s"

    def test_already_that_value_does_not_write(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "pub-s", [_hu(_ME)])
        calls: List[Any] = []
        orig = sg.update
        sg.update = lambda *a, **k: calls.append(a) or orig(*a, **k)  # type: ignore[method-assign]
        res = _change(sg, tid, "pub-s", "cts")
        assert res["result"] == STATUS_CHANGE_ALREADY
        assert res["current"] == "pub-s"
        assert calls == []

    def test_conflict_when_someone_changed_it(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "retake", [_hu(_ME)])
        res = _change(sg, tid, "pub-s", "cts")
        assert res["result"] == STATUS_CHANGE_CONFLICT
        assert res["current"] == "retake"
        assert _status(sg, tid) == "retake"

    def test_force_overrides_conflict(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "retake", [_hu(_ME)])
        res = _change(sg, tid, "pub-s", "cts", force=True)
        assert res["result"] == STATUS_CHANGE_OK
        assert res["old"] == "retake"
        assert _status(sg, tid) == "pub-s"

    def test_not_mine_is_refused(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "cts", [_hu(_OTHER), {"type": "Group", "id": _ME}])
        res = _change(sg, tid, "pub-s", "cts")
        assert res["result"] == STATUS_CHANGE_NOT_MINE
        assert _status(sg, tid) == "cts"

    def test_unknown_code_raises_and_does_not_write(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "cts", [_hu(_ME)])
        with pytest.raises(ShotGridError):
            _change(sg, tid, "blk", "cts")
        with pytest.raises(ShotGridError):
            _change(sg, tid, "", "cts")
        assert _status(sg, tid) == "cts"

    def test_missing_task_raises(self) -> None:
        sg = MockShotgun()
        with pytest.raises(ShotGridError):
            _change(sg, 999, "pub-s", "cts")

    def test_empty_and_case_insensitive_compare(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "", [_hu(_ME)])
        assert _change(sg, tid, "wip", "")["result"] == STATUS_CHANGE_OK
        tid2 = _task(sg, "CTS", [_hu(_ME)], tid=101)
        assert _change(sg, tid2, "fin", " cts ")["result"] == STATUS_CHANGE_OK


class TestChangeMyTaskStatus:
    def test_write_error_returns_error_with_actual_value(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "cts", [_hu(_ME)])

        def _boom(*_a: Any, **_k: Any) -> Any:
            raise RuntimeError("API update() Permission denied for field sg_status_list")

        sg.update = _boom  # type: ignore[method-assign]
        res = change_my_task_status(
            tid,
            "pub-s",
            expected_old="cts",
            field_name="sg_status_list",
            me_user_id=_ME,
            me_login="me",
            sg=sg,
        )
        assert res["result"] == STATUS_CHANGE_ERROR
        assert "권한" in res["message"]
        assert res["current"] == "cts"

    def test_timeout_message(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "cts", [_hu(_ME)])

        def _slow(*_a: Any, **_k: Any) -> Any:
            raise TimeoutError("The read operation timed out")

        sg.update = _slow  # type: ignore[method-assign]
        res = change_my_task_status(
            tid,
            "pub-s",
            expected_old="cts",
            field_name="sg_status_list",
            me_user_id=_ME,
            me_login="me",
            sg=sg,
        )
        assert res["result"] == STATUS_CHANGE_ERROR
        assert "늦어" in res["message"]

    def test_no_login_never_writes(self) -> None:
        res = change_my_task_status(
            100,
            "pub-s",
            expected_old="cts",
            field_name="sg_status_list",
            me_user_id=_ME,
            me_login="  ",
        )
        assert res["result"] == STATUS_CHANGE_ERROR
        assert res["current"] is None

    def test_ok_passes_through(self) -> None:
        sg = MockShotgun()
        tid = _task(sg, "cts", [_hu(_ME)])
        res = change_my_task_status(
            tid,
            "pub-s",
            expected_old="cts",
            field_name="sg_status_list",
            me_user_id=_ME,
            me_login="me",
            sg=sg,
        )
        assert res["result"] == STATUS_CHANGE_OK


def test_human_assignee_ids_skips_groups_and_junk() -> None:
    raw = [_hu(1), {"type": "Group", "id": 2}, {"type": "HumanUser"}, "x", _hu(3)]
    assert human_assignee_ids(raw) == [1, 3]
    assert human_assignee_ids(None) == []


class _FakeConfig:
    timeout_secs = None


class _FakeSudoSg:
    """sudo 연결 대역: 제한 시간을 넣은 뒤 연결을 닫는지 본다."""

    def __init__(self, inner: MockShotgun) -> None:
        self._inner = inner
        self.config = _FakeConfig()
        self.events: List[Any] = []

    def close(self) -> None:
        self.events.append(("close", self.config.timeout_secs))

    def find_one(self, *a: Any, **k: Any) -> Any:
        self.events.append("find_one")
        return self._inner.find_one(*a, **k)

    def update(self, *a: Any, **k: Any) -> Any:
        return self._inner.update(*a, **k)


def test_change_my_task_status_applies_timeout_by_reopening(monkeypatch) -> None:
    # shotgun_api3 는 처음 만든 연결에 그때의 제한 시간을 박아 둔다 → 30초를 넣고 닫아야
    # 다음 요청이 30초짜리 새 연결로 간다(닫기가 첫 요청보다 먼저)
    import bpe.shotgrid.client as client

    inner = MockShotgun()
    tid = _task(inner, "cts", [_hu(_ME)])
    fake = _FakeSudoSg(inner)
    monkeypatch.setattr(client, "get_shotgun_for_version_mutation", lambda login: fake)
    res = change_my_task_status(
        tid,
        "pub-s",
        expected_old="cts",
        field_name="sg_status_list",
        me_user_id=_ME,
        me_login="someone",
    )
    assert res["result"] == STATUS_CHANGE_OK
    assert fake.events[0] == ("close", 30.0)
    assert "find_one" in fake.events[1:]


def test_human_user_matches_os_login_exact_only(monkeypatch) -> None:
    import bpe.shotgrid.users as users

    monkeypatch.setattr(users, "_os_login_candidates", lambda: ["jkim"])
    m = users.human_user_matches_os_login
    assert m({"login": "jkim"})
    assert m({"login": "JKim"})
    assert m({"login": "jkim@lennon.co.kr"})
    assert m({"login": "other", "email": "jkim@lennon.co.kr"})
    assert not m({"login": "ajkim"})  # '들어 있음' 으로 잡힌 비슷한 계정
    assert not m({"login": "jkim2", "email": "jkim2@x.com"})
    assert not m(None)
    assert not m({})
