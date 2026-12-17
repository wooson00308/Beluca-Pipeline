"""My Tasks 상태 칸 — "상태를 바꾸시겠습니까?" 확인 창.

실수로 바뀌지 않게 하는 것이 이 창의 일이다.
- 처음 선택(엔터)은 「취소」, Esc·창 닫기도 취소.
- 바꾸기 버튼에 바뀔 상태를 적어 눈으로 한 번 더 확인하게 한다.
- 모양은 「Nuke 버전 선택」 창(nukex_version_dialog)과 같은 어두운 창.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bpe.gui import theme
from bpe.shotgrid.tasks import BELUCA_TASK_STATUS_PRESETS

_THUMB_W = 96
_THUMB_H = 64
_BUTTON_MIN_HEIGHT = 36

_STATUS_LABELS = {code: label for code, label in BELUCA_TASK_STATUS_PRESETS}


def status_label(code: str) -> str:
    """상태 코드의 설명(회사 상태 20개 표). 모르면 빈 글."""
    return _STATUS_LABELS.get((code or "").strip(), "")


def _badge(code: str) -> QLabel:
    """상태 색 배지 — 위 줄 코드(굵게), 아래 줄 설명."""
    c = (code or "").strip()
    bg, fg = theme.task_status_badge_colors(c) if c else (theme.PANEL_BG, theme.TEXT_DIM)
    desc = status_label(c) if c else ""
    head = c or "(비어 있음)"
    lbl = QLabel()
    lbl.setTextFormat(Qt.TextFormat.RichText)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setText(
        f"<div style='font-weight:700; font-size:14px;'>{head}</div>"
        + (f"<div style='font-size:{theme.FONT_SIZE_SMALL}px;'>{desc}</div>" if desc else "")
    )
    lbl.setStyleSheet(
        f"QLabel {{ background-color: {bg}; color: {fg}; border: 1px solid {theme.BORDER}; "
        f"border-radius: 4px; padding: 6px 12px; }}"
    )
    lbl.setMinimumWidth(96)
    return lbl


class TaskStatusChangeDialog(QDialog):
    """옛 상태 → 새 상태를 보여 주고 「취소」/「○○ 로 바꾸기」 를 고르게 한다."""

    def __init__(
        self,
        parent: Optional[QWidget],
        *,
        shot_code: str,
        task_content: str,
        old_code: str,
        new_code: str,
        who: str,
        thumb: Optional[QPixmap] = None,
        warning: str = "",
    ) -> None:
        super().__init__(parent)
        self.setObjectName("TaskStatusChangeDialog")
        self.setWindowTitle("상태 바꾸기")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setModal(True)
        self.setMinimumWidth(380)
        self.setStyleSheet(
            f"""
            QDialog#TaskStatusChangeDialog {{
                background-color: {theme.BG};
                border: 1px solid {theme.BORDER};
                border-radius: 10px;
            }}
            QLabel#tsc_title {{
                background: transparent; color: {theme.TEXT};
                font-size: 16px; font-weight: 700;
            }}
            QLabel#tsc_desc, QLabel#tsc_task, QLabel#tsc_who {{
                background: transparent; color: {theme.TEXT_DIM};
                font-size: {theme.FONT_SIZE}px;
            }}
            QLabel#tsc_shot {{
                background: transparent; color: {theme.ACCENT}; font-weight: 700;
            }}
            QLabel#tsc_warn {{
                background: transparent; color: {theme.ERROR};
                font-size: {theme.FONT_SIZE}px; font-weight: 600;
            }}
            QLabel#tsc_arrow {{
                background: transparent; color: {theme.TEXT}; font-size: 18px;
            }}
            """
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 22)
        lay.setSpacing(6)

        title = QLabel("상태를 바꾸시겠습니까?")
        title.setObjectName("tsc_title")
        lay.addWidget(title)
        desc = QLabel("ShotGrid 에 바로 반영됩니다.")
        desc.setObjectName("tsc_desc")
        lay.addWidget(desc)

        if warning:
            warn = QLabel(warning)
            warn.setObjectName("tsc_warn")
            warn.setWordWrap(True)
            lay.addSpacing(4)
            lay.addWidget(warn)

        lay.addSpacing(10)

        # 샷 썸네일 + 샷 이름 + Task
        shot_row = QHBoxLayout()
        shot_row.setSpacing(10)
        if thumb is not None and not thumb.isNull():
            th = QLabel()
            th.setFixedSize(_THUMB_W, _THUMB_H)
            th.setPixmap(
                thumb.scaled(
                    _THUMB_W,
                    _THUMB_H,
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            th.setStyleSheet(f"background-color: {theme.BORDER}; border: none;")
            shot_row.addWidget(th, 0, Qt.AlignmentFlag.AlignVCenter)
        names = QVBoxLayout()
        names.setSpacing(2)
        shot = QLabel(shot_code or "—")
        shot.setObjectName("tsc_shot")
        names.addWidget(shot)
        task = QLabel(f"Task: {task_content or '—'}")
        task.setObjectName("tsc_task")
        names.addWidget(task)
        shot_row.addLayout(names, 1)
        lay.addLayout(shot_row)

        lay.addSpacing(12)

        # 옛 상태 → 새 상태
        badges = QHBoxLayout()
        badges.setSpacing(10)
        self.old_badge = _badge(old_code)
        self.new_badge = _badge(new_code)
        badges.addWidget(self.old_badge)
        arrow = QLabel("→")
        arrow.setObjectName("tsc_arrow")
        badges.addWidget(arrow, 0, Qt.AlignmentFlag.AlignVCenter)
        badges.addWidget(self.new_badge)
        badges.addStretch(1)
        lay.addLayout(badges)

        lay.addSpacing(10)
        who_lbl = QLabel(f"기록 이름: {who}" if who else "기록 이름: —")
        who_lbl.setObjectName("tsc_who")
        lay.addWidget(who_lbl)

        lay.addSpacing(14)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch(1)
        self.cancel_btn = QPushButton("취소")
        self.cancel_btn.setMinimumHeight(_BUTTON_MIN_HEIGHT)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)
        # 실수 막기: 엔터를 치면 「취소」
        self.cancel_btn.setDefault(True)
        self.cancel_btn.setAutoDefault(True)
        btns.addWidget(self.cancel_btn)
        self.ok_btn = QPushButton(f"{(new_code or '').strip()} 로 바꾸기")
        self.ok_btn.setProperty("primary", True)
        self.ok_btn.setMinimumHeight(_BUTTON_MIN_HEIGHT)
        self.ok_btn.setMinimumWidth(130)
        self.ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ok_btn.setAutoDefault(False)
        self.ok_btn.clicked.connect(self.accept)
        btns.addWidget(self.ok_btn)
        lay.addLayout(btns)

        hint = QLabel("엔터·Esc 를 누르면 취소됩니다.")
        hint.setObjectName("tsc_desc")
        hint.setAlignment(Qt.AlignmentFlag.AlignRight)
        lay.addWidget(hint)

    def showEvent(self, event) -> None:  # noqa: N802 (Qt override)
        super().showEvent(event)
        self.cancel_btn.setFocus()


def confirm_task_status_change(
    parent: Optional[QWidget],
    *,
    shot_code: str,
    task_content: str,
    old_code: str,
    new_code: str,
    who: str,
    thumb: Optional[QPixmap] = None,
    warning: str = "",
) -> bool:
    """확인 창을 띄워 「○○ 로 바꾸기」 를 눌렀을 때만 True."""
    dlg = TaskStatusChangeDialog(
        parent,
        shot_code=shot_code,
        task_content=task_content,
        old_code=old_code,
        new_code=new_code,
        who=who,
        thumb=thumb,
        warning=warning,
    )
    return dlg.exec() == QDialog.DialogCode.Accepted
