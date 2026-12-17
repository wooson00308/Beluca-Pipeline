"""My Tasks 상태 칸 — 눌러서 상태 바꾸기 (목록 → 확인 창 → ShotGrid 쓰기 → 화면 갱신).

실제 ShotGrid 는 쓰지 않는다: 쓰기 함수·확인 창·목록을 가짜로 바꿔 끼운다.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest
from PySide6.QtWidgets import QDialog, QPushButton

from bpe.gui.tabs import my_tasks_tab as mt
from bpe.gui.widgets import task_status_change_dialog as dlgmod

ME = {"id": 1079, "name": "이영규", "login": "yklee", "type": "HumanUser"}


def _row(tid: int, status: str, shot: str = "ep12_s016_0020", **extra: Any) -> Dict[str, Any]:
    r: Dict[str, Any] = {
        "task_id": tid,
        "task_content": "ai",
        "task_status": status,
        "status_field": "sg_status_list",
        "shot_code": shot,
        "shot_id": tid + 1000,
        "project_code": "MMK_028",
    }
    r.update(extra)
    return r


@pytest.fixture
def tab(qtbot, monkeypatch):
    # ShotGrid·서버를 부르는 것은 전부 끈다(시험은 상태 바꾸기만 본다)
    for name in (
        "_load_projects",
        "_guess_me",
        "_load_thumbnail",
        "_on_shot_card_selected",
        "_load_notes",
        "_load_project_notes",
    ):
        monkeypatch.setattr(mt.MyTasksTab, name, lambda self, *a, **k: None)
    monkeypatch.setattr(mt, "find_server_root_auto", lambda *a, **k: None)
    # 시험 PC 의 윈도우 로그인 이름과 상관없이 ME 를 '이 PC 사용자'로 본다
    monkeypatch.setattr(mt, "human_user_matches_os_login", lambda u: bool(u))
    t = mt.MyTasksTab()
    qtbot.addWidget(t)
    t._me_sg_user = dict(ME)
    t._user_id = ME["id"]
    yield t
    for w in list(t._workers):
        w.wait(3000)


def _load(tab: mt.MyTasksTab, rows: List[Dict[str, Any]]) -> None:
    tab._all_tasks = rows
    tab._build_status_buttons()
    tab._apply_filter_and_sort()


class _Calls:
    def __init__(self) -> None:
        self.change: List[Dict[str, Any]] = []
        self.confirm: List[Dict[str, Any]] = []


def _wire(
    monkeypatch,
    *,
    pick: Optional[str],
    confirm: Any = True,
    result: Optional[Dict[str, Any]] = None,
) -> _Calls:
    calls = _Calls()
    monkeypatch.setattr(mt.MyTasksTab, "_pick_status_from_menu", lambda self, a, c: pick)
    answers = list(confirm) if isinstance(confirm, list) else None

    def _confirm(parent, **kw):
        calls.confirm.append(kw)
        if answers is not None:
            return answers.pop(0)
        return bool(confirm)

    monkeypatch.setattr(mt, "confirm_task_status_change", _confirm)

    def _change(task_id, new_code, **kw):
        calls.change.append({"task_id": task_id, "new": new_code, **kw})
        if result is not None:
            r = dict(result)
            if callable(r.get("_fn")):
                return r["_fn"](len(calls.change), new_code, kw)
            return r
        return {"task_id": task_id, "old": kw["expected_old"], "current": new_code, "result": "ok"}

    monkeypatch.setattr(mt, "change_my_task_status", _change)
    return calls


# ── 상태 칸 모습 ──


def test_status_cell_is_button_and_mine_is_clickable(tab) -> None:
    _load(tab, [_row(1, "cts")])
    card = tab._cards[0]
    assert isinstance(card.status_cell, QPushButton)
    assert card.status_cell.code() == "cts"
    assert card.status_cell.mode() == mt.STATUS_VIEW_NORMAL


def test_status_cell_width_same_in_every_look(tab) -> None:
    # 마우스 올림·바뀐 직후 테두리가 생겨도 칸 폭·옆 칸 위치가 그대로
    _load(tab, [_row(1, "cts")])
    card = tab._cards[0]
    card.resize(900, 110)
    card.show()
    widths = []
    for mode, hover in [
        (mt.STATUS_VIEW_NORMAL, False),
        (mt.STATUS_VIEW_NORMAL, True),
        (mt.STATUS_VIEW_LOCKED, False),
        (mt.STATUS_VIEW_BUSY, False),
        (mt.STATUS_VIEW_DONE, False),
    ]:
        card.status_cell._hover = hover
        card.set_status_view("cts", mode)
        card.layout().activate()
        widths.append(card.status_cell.width())
    assert widths == [mt._STATUS_CELL_W] * 5


def test_other_users_task_is_locked(tab) -> None:
    tab._user_id = 9999  # 남의 이름으로 조회한 목록
    _load(tab, [_row(1, "cts")])
    cell = tab._cards[0].status_cell
    assert cell.mode() == mt.STATUS_VIEW_LOCKED
    assert "내 태스크만" in cell.toolTip()


def test_unknown_me_locks_everything(tab) -> None:
    tab._me_sg_user = None
    _load(tab, [_row(1, "cts")])
    cell = tab._cards[0].status_cell
    assert cell.mode() == mt.STATUS_VIEW_LOCKED
    assert "찾지 못해" in cell.toolTip()


def test_similar_login_is_locked(tab, monkeypatch) -> None:
    # 자동 감지가 비슷한 로그인(jkim → ajkim)을 잡았으면 남의 이름으로 쓰지 않게 잠근다
    monkeypatch.setattr(mt, "human_user_matches_os_login", lambda u: False)
    _load(tab, [_row(1, "cts")])
    cell = tab._cards[0].status_cell
    assert cell.mode() == mt.STATUS_VIEW_LOCKED
    assert "정확히 같지 않아" in cell.toolTip()


def test_assigned_to_mode_uses_assignee_ids(tab) -> None:
    tab._assignee_all_mode = True
    _load(
        tab,
        [
            _row(1, "cts", task_assignee_ids=[ME["id"], 5]),
            _row(2, "cts", shot="ep12_s016_0030", task_assignee_ids=[5]),
            _row(3, "cts", shot="ep12_s016_0040"),  # 담당자 정보 없음 → 잠금
        ],
    )
    modes = {mt._task_id_of(c.task_data): c.status_cell.mode() for c in tab._cards}
    assert modes == {
        1: mt.STATUS_VIEW_NORMAL,
        2: mt.STATUS_VIEW_LOCKED,
        3: mt.STATUS_VIEW_LOCKED,
    }


def test_locked_click_does_not_open_menu(tab, monkeypatch) -> None:
    tab._user_id = 9999
    _load(tab, [_row(1, "cts")])
    calls = _wire(monkeypatch, pick="pub-s")
    opened: List[int] = []
    monkeypatch.setattr(
        mt.MyTasksTab, "_pick_status_from_menu", lambda self, a, c: opened.append(1) or "pub-s"
    )
    tab._cards[0].status_cell.click()
    assert opened == []
    assert calls.change == []


# ── 실수 막기 ──


def test_menu_pick_alone_does_not_change_when_confirm_cancelled(tab, monkeypatch) -> None:
    _load(tab, [_row(1, "cts")])
    calls = _wire(monkeypatch, pick="pub-s", confirm=False)
    tab._cards[0].status_cell.click()
    assert len(calls.confirm) == 1
    assert calls.change == []
    assert tab._cards[0].task_data["task_status"] == "cts"


def test_menu_closed_without_pick_does_nothing(tab, monkeypatch) -> None:
    _load(tab, [_row(1, "cts")])
    calls = _wire(monkeypatch, pick=None)
    tab._cards[0].status_cell.click()
    assert calls.confirm == []
    assert calls.change == []


def test_dialog_default_is_cancel(qtbot) -> None:
    d = dlgmod.TaskStatusChangeDialog(
        None,
        shot_code="ep12_s016_0020",
        task_content="ai",
        old_code="cts",
        new_code="pub-s",
        who="이영규 yklee",
    )
    qtbot.addWidget(d)
    assert d.cancel_btn.isDefault()
    assert not d.ok_btn.isDefault()
    assert d.ok_btn.text() == "pub-s 로 바꾸기"
    d.show()
    qtbot.waitExposed(d)
    assert d.focusWidget() is d.cancel_btn
    d.reject()
    assert d.result() == QDialog.DialogCode.Rejected


# ── 바꾼 뒤 ──


def test_success_updates_card_and_counts_in_place(tab, qtbot, monkeypatch) -> None:
    _load(tab, [_row(1, "cts"), _row(2, "cts", shot="ep12_s016_0030")])
    calls = _wire(monkeypatch, pick="pub-s")
    card = tab._cards[0]
    tab._active_status = "cts"
    tab._build_status_buttons()
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.status_cell.mode() == mt.STATUS_VIEW_DONE, timeout=3000)
    assert calls.change[0]["expected_old"] == "cts"
    assert calls.change[0]["me_login"] == "yklee"
    assert calls.change[0]["force"] is False
    assert card.task_data["task_status"] == "pub-s"
    assert card.status_cell.code() == "pub-s"
    # 걸러 보는 중이어도 카드는 그대로 남는다
    assert card in tab._cards and len(tab._cards) == 2
    counts = tab._count_statuses()
    assert counts == {"cts": 1, "pub-s": 1}
    assert "pub-s" in tab._status_btn_map and "cts" in tab._status_btn_map
    assert "cts → pub-s" in tab._loading_label.text()


def test_active_filter_button_kept_at_zero(tab, qtbot, monkeypatch) -> None:
    _load(tab, [_row(1, "cts")])
    _wire(monkeypatch, pick="pub-s")
    tab._active_status = "cts"
    tab._build_status_buttons()
    card = tab._cards[0]
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "pub-s", timeout=3000)
    assert "cts" in tab._status_btn_map
    assert tab._status_btn_map["cts"].text().endswith("\n0")


def test_assigned_to_counts_plus_minus_one(tab, qtbot, monkeypatch) -> None:
    tab._assignee_all_mode = True
    tab._status_counts_sg = {"cts": 10, "pub-s": 3}
    tab._roster_total = 10
    tab._active_status = "cts"
    _load(tab, [_row(1, "cts", task_assignee_ids=[ME["id"]])])
    _wire(monkeypatch, pick="pub-s")
    card = tab._cards[0]
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "pub-s", timeout=3000)
    assert tab._status_counts_sg == {"cts": 9, "pub-s": 4}
    assert tab._roster_total == 9


def test_assigned_to_roster_total_back_to_filter(tab, qtbot, monkeypatch) -> None:
    # wip 에서 fin 으로 바꿨다가 실수라 다시 wip 으로 → 전체 건수가 원래대로
    tab._assignee_all_mode = True
    tab._status_counts_sg = {"wip": 5}
    tab._roster_total = 5
    tab._active_status = "wip"
    _load(tab, [_row(1, "wip", task_assignee_ids=[ME["id"]])])
    card = tab._cards[0]
    _wire(monkeypatch, pick="fin")
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "fin", timeout=3000)
    assert tab._roster_total == 4
    qtbot.waitUntil(lambda: card.status_cell.mode() == mt.STATUS_VIEW_NORMAL, timeout=3000)
    _wire(monkeypatch, pick="wip")
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "wip", timeout=3000)
    assert tab._roster_total == 5
    assert tab._status_counts_sg == {"wip": 5, "fin": 0}


def test_empty_old_status_does_not_go_negative(tab, qtbot, monkeypatch) -> None:
    tab._assignee_all_mode = True
    tab._status_counts_sg = {"wip": 2}
    _load(tab, [_row(1, "", task_assignee_ids=[ME["id"]])])
    _wire(monkeypatch, pick="wip")
    card = tab._cards[0]
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "wip", timeout=3000)
    assert tab._status_counts_sg == {"wip": 3}


def test_late_reload_keeps_new_value(tab, qtbot, monkeypatch) -> None:
    _load(tab, [_row(1, "cts")])
    _wire(monkeypatch, pick="pub-s")
    card = tab._cards[0]
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "pub-s", timeout=3000)
    # 바꾸기 전에 시작된 조회가 옛 값(cts)을 들고 늦게 도착
    tab._on_tasks_loaded([_row(1, "cts")])
    assert tab._all_tasks[0]["task_status"] == "pub-s"
    assert tab._cards[0].status_cell.code() == "pub-s"


def test_reload_shows_someone_elses_later_change(tab, qtbot, monkeypatch) -> None:
    # 내가 바꾼 뒤 다른 사람이 또 바꿨으면(ctr) 내 값으로 덮지 않고 서버 값을 보여 준다
    _load(tab, [_row(1, "cts")])
    _wire(monkeypatch, pick="pub-s")
    card = tab._cards[0]
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "pub-s", timeout=3000)
    tab._on_tasks_loaded([_row(1, "ctr")])
    assert tab._all_tasks[0]["task_status"] == "ctr"
    assert 1 not in tab._status_recent


def test_card_removed_before_result_does_not_crash(tab, qtbot, monkeypatch) -> None:
    _load(tab, [_row(1, "cts")])
    _wire(monkeypatch, pick="pub-s")
    tab._cards[0].status_cell.click()
    tab._clear_cards()  # 결과가 오기 전에 목록이 다시 그려짐
    qtbot.waitUntil(lambda: 1 not in tab._status_inflight, timeout=3000)
    assert tab._all_tasks[0]["task_status"] == "pub-s"


def test_busy_task_cannot_be_clicked_again(tab, monkeypatch) -> None:
    _load(tab, [_row(1, "cts")])
    calls = _wire(monkeypatch, pick="pub-s")
    tab._status_inflight.add(1)
    tab._refresh_status_views()
    assert tab._cards[0].status_cell.mode() == mt.STATUS_VIEW_BUSY
    tab._cards[0].status_cell.click()
    assert calls.confirm == [] and calls.change == []


# ── ShotGrid 쪽에서 막힌 경우 ──


def test_conflict_asks_again_and_writes_only_if_unchanged(tab, qtbot, monkeypatch) -> None:
    _load(tab, [_row(1, "cts")])

    def _fn(n: int, new: str, kw: Dict[str, Any]) -> Dict[str, Any]:
        if n == 1:
            return {"task_id": 1, "old": "cts", "current": "ctr", "result": "conflict"}
        return {"task_id": 1, "old": "ctr", "current": new, "result": "ok"}

    calls = _wire(monkeypatch, pick="pub-s", confirm=[True, True], result={"_fn": _fn})
    card = tab._cards[0]
    card.status_cell.click()
    qtbot.waitUntil(lambda: len(calls.change) == 2, timeout=3000)
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "pub-s", timeout=3000)
    assert "다른 사람" in calls.confirm[1]["warning"]
    assert calls.confirm[1]["old_code"] == "ctr"
    # 무조건 덮어쓰지 않고 '방금 보여 준 값(ctr) 그대로일 때만' 쓰게 보낸다
    assert calls.change[1]["force"] is False
    assert calls.change[1]["expected_old"] == "ctr"


def test_conflict_twice_asks_twice(tab, qtbot, monkeypatch) -> None:
    # 두 번째 확인 창이 떠 있는 사이 또 바뀌면 알리지 않고 덮어쓰지 않고 다시 묻는다
    _load(tab, [_row(1, "cts")])

    def _fn(n: int, new: str, kw: Dict[str, Any]) -> Dict[str, Any]:
        cur = {1: "ctr", 2: "wip"}.get(n, new)
        if n <= 2:
            return {"task_id": 1, "old": kw["expected_old"], "current": cur, "result": "conflict"}
        return {"task_id": 1, "old": "wip", "current": new, "result": "ok"}

    calls = _wire(monkeypatch, pick="pub-s", confirm=[True, True, False], result={"_fn": _fn})
    card = tab._cards[0]
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "wip", timeout=3000)
    assert len(calls.change) == 2
    assert len(calls.confirm) == 3
    assert calls.confirm[2]["old_code"] == "wip"


def test_conflict_cancel_syncs_card_to_current(tab, qtbot, monkeypatch) -> None:
    _load(tab, [_row(1, "cts")])
    res = {"task_id": 1, "old": "cts", "current": "ctr", "result": "conflict"}
    calls = _wire(monkeypatch, pick="pub-s", confirm=[True, False], result=res)
    card = tab._cards[0]
    card.status_cell.click()
    qtbot.waitUntil(lambda: card.task_data["task_status"] == "ctr", timeout=3000)
    assert len(calls.change) == 1
    assert card.status_cell.code() == "ctr"


def test_error_shows_message_and_syncs_current(tab, qtbot, monkeypatch) -> None:
    shown: List[str] = []
    monkeypatch.setattr(mt.QMessageBox, "warning", staticmethod(lambda *a, **k: shown.append(a[2])))
    _load(tab, [_row(1, "cts")])
    res = {
        "result": "error",
        "message": "ShotGrid 권한이 없어 바꾸지 못했습니다.",
        "current": "cts",
    }
    _wire(monkeypatch, pick="pub-s", result=res)
    tab._cards[0].status_cell.click()
    qtbot.waitUntil(lambda: bool(shown), timeout=3000)
    assert "권한" in shown[0]
    assert tab._cards[0].task_data["task_status"] == "cts"
    assert tab._cards[0].status_cell.mode() == mt.STATUS_VIEW_NORMAL


def test_not_mine_locks_card(tab, qtbot, monkeypatch) -> None:
    shown: List[str] = []
    monkeypatch.setattr(
        mt.QMessageBox, "information", staticmethod(lambda *a, **k: shown.append(a[2]))
    )
    _load(tab, [_row(1, "cts")])
    res = {"task_id": 1, "old": "cts", "current": "cts", "result": "not_mine"}
    _wire(monkeypatch, pick="pub-s", result=res)
    tab._cards[0].status_cell.click()
    qtbot.waitUntil(lambda: bool(shown), timeout=3000)
    assert tab._cards[0].status_cell.mode() == mt.STATUS_VIEW_LOCKED


def test_menu_lists_all_twenty_statuses_with_current_disabled(tab) -> None:
    # 목록을 화면에 띄우지 않고 만들기만 해서 본다
    menu = tab._build_status_menu("cts")
    acts = [(str(a.data()), a.isEnabled(), a.isChecked()) for a in menu.actions()]
    assert [a[0] for a in acts] == [c for c, _l in mt.BELUCA_TASK_STATUS_PRESETS]
    assert len(acts) == 20
    assert [a for a in acts if not a[1]] == [("cts", False, True)]
    menu.deleteLater()
