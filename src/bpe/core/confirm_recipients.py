"""컨펌 노트의 받는 사람(To) 정하기 — 샷그리드 호출 없는 순수 규칙.

팀이 샷그리드에서 버전에 노트를 달 때처럼, To 는 **그 버전을 올린 쪽(Version.user, Artist)** 이다.
외주 샷은 태스크 담당자가 비어 있고 Artist 칸에 업체 그룹이 들어 있어서, 담당자만 보면 To 가
비고 피드백 봇이 노트를 업체 시트로 넘기지 못한다(봇은 To 의 그룹을 보고 Outsourcer Group 을 채움).

- Artist 가 업체 그룹이면: 그 그룹 + 태스크 담당자 중 사람(다른 그룹은 섞지 않음 — 업체는 하나)
- Artist 가 사람이면: 그 사람 + 태스크 담당자 전부(지금까지 받던 사람은 빠지지 않음)
- Artist 가 없거나 ApiUser 면: 태스크 담당자 전부(이전과 같음)
- 아무도 없으면: 빈 To, ``source == "missing"``
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

SOURCE_ARTIST = "artist"
SOURCE_ASSIGNEES = "assignees"
SOURCE_MISSING = "missing"

# 노트 To 에 넣을 수 있는 종류(샷그리드 API 기준)
_ADDRESSABLE = ("HumanUser", "Group")


def _entity(value: Any) -> Optional[Dict[str, Any]]:
    """``{"type", "id", "name"}`` 링크면 정리해서 돌려주고, 아니면 None."""
    if not isinstance(value, dict):
        return None
    kind = str(value.get("type") or "")
    if kind not in _ADDRESSABLE:
        return None
    try:
        ident = int(value["id"])
    except (KeyError, TypeError, ValueError):
        return None
    return {"type": kind, "id": ident, "name": str(value.get("name") or "").strip()}


def pick_artist(artists: Sequence[Any]) -> Optional[Dict[str, Any]]:
    """노트가 붙는 버전(와 그 ``_lut`` 쌍둥이)의 Artist 중 To 로 쓸 하나.

    *artists* 는 붙는 버전의 Artist 를 맨 앞에 둔 목록. 업체 그룹이 하나라도 있으면 그 그룹을 쓴다
    (원본은 업체가, ``_lut`` 는 사내 사람이 올린 경우에도 업체에 가도록). 없으면 앞에서부터 첫 사람.
    """
    found = [e for e in (_entity(a) for a in artists) if e is not None]
    for e in found:
        if e["type"] == "Group":
            return e
    return found[0] if found else None


def pick_confirm_recipients(
    artists: Sequence[Any], assignees: Optional[Sequence[Any]]
) -> Tuple[List[Dict[str, Any]], List[str], str]:
    """컨펌 노트 To → ``(링크 목록, 이름 목록, 어디서 정했는지)``.

    링크는 ``{"type", "id"}`` 만 담아 그대로 노트 To 에 넣을 수 있다.
    """
    people = [e for e in (_entity(a) for a in (assignees or [])) if e is not None]
    artist = pick_artist(artists)
    if artist is not None:
        chosen = [artist]
        if artist["type"] == "Group":  # 업체는 하나만 — 담당 중 사람만 더한다
            chosen += [p for p in people if p["type"] == "HumanUser"]
        else:
            chosen += people
        source = SOURCE_ARTIST
    elif people:
        chosen, source = people, SOURCE_ASSIGNEES
    else:
        return [], [], SOURCE_MISSING
    links: List[Dict[str, Any]] = []
    names: List[str] = []
    seen = set()
    for e in chosen:
        key = (e["type"], e["id"])
        if key in seen:
            continue
        seen.add(key)
        links.append({"type": e["type"], "id": e["id"]})
        names.append(e["name"] or f"{e['type']} {e['id']}")
    return links, names, source


def preview_confirm_recipients(row: Optional[Dict[str, Any]]) -> str:
    """보내기 전 미리보기 문구 — 목록 줄만 보고 만든다(줄에는 Artist id 가 없어 이름·종류만 쓴다).

    실제 To 는 보내는 순간 버전을 다시 읽어 정하므로, 줄에 정보가 없으면 "보낼 때 정함" 으로 둔다.
    """
    r = row or {}
    people = [e for e in (_entity(a) for a in (r.get("task_assignees") or [])) if e is not None]
    kind = str(r.get("uploader_type") or "")
    name = str(r.get("uploader_name") or "").strip()
    if kind in _ADDRESSABLE and name:
        others = [p for p in people if p["name"] != name]
        if kind == "Group":
            others = [p for p in others if p["type"] == "HumanUser"]
        return f"받는 사람: {name}" + (f" 외 {len(others)}명" if others else "")
    if people:
        return f"받는 사람: 담당 {len(people)}명"
    if "uploader_type" in r:
        return "⚠ 받는 사람 없음"
    return "받는 사람: 보낼 때 정함"
