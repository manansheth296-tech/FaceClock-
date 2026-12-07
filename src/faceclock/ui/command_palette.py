"""Keyboard-first Ctrl+K Command Palette for FaceClock."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from faceclock.ui.glass_theme import UITheme


@dataclass(frozen=True)
class PaletteCommand:
    """Single executable entry in the Ctrl+K command palette."""

    label: str
    shortcut: str
    callback: Callable[[], None]


class CommandPaletteDialog(QDialog):
    """Fast keyboard-driven command launcher (Ctrl+K)."""

    def __init__(
        self,
        commands: list[PaletteCommand],
        theme: UITheme,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._commands = commands
        self._filtered: list[PaletteCommand] = list(commands)
        self._theme = theme

        self.setWindowTitle("Command Palette")
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.resize(460, 320)
        self.setStyleSheet(
            f"""
            QDialog {{
                background-color: {theme.card_top};
                border: 1px solid {theme.accent_border};
                border-radius: 4px;
            }}
            QLineEdit {{
                background-color: {theme.well_bg};
                color: {theme.text_primary};
                border: 1px solid {theme.card_border};
                border-radius: 2px;
                padding: 8px 10px;
                font-family: 'JetBrains Mono', 'Consolas', monospace;
                font-size: 12px;
            }}
            QListWidget {{
                background-color: {theme.card_top};
                border: none;
                color: {theme.text_primary};
                outline: none;
            }}
            QListWidget::item {{
                padding: 0px;
                border-radius: 2px;
            }}
            QListWidget::item:selected {{
                background-color: {theme.nav_active_bg};
                color: {theme.accent_light};
            }}
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Type a command (e.g. Start, Calibration, Phone, Theme)...")
        self.search_edit.textChanged.connect(self._on_filter)
        self.search_edit.returnPressed.connect(self._execute_selected)
        root.addWidget(self.search_edit)

        self.list_widget = QListWidget()
        self.list_widget.itemActivated.connect(lambda _item: self._execute_selected())
        root.addWidget(self.list_widget, stretch=1)

        hint = QLabel("ENTER run   •   ↑/↓ navigate   •   ESC close")
        hint.setStyleSheet(
            "font-family: 'JetBrains Mono', 'Consolas', monospace;"
            f"font-size: 10px; color: {theme.text_secondary};"
        )
        root.addWidget(hint)

        self._populate("")
        self.search_edit.setFocus()

    def _populate(self, query: str) -> None:
        q = query.strip().lower()
        self._filtered = [c for c in self._commands if q in c.label.lower()] if q else list(self._commands)
        self.list_widget.clear()
        for cmd in self._filtered:
            item = QListWidgetItem()
            row = QWidget()
            row.setStyleSheet("background: transparent;")
            row.setMinimumHeight(32)
            lay = QHBoxLayout(row)
            lay.setContentsMargins(10, 6, 10, 6)
            lbl = QLabel(cmd.label)
            lbl.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {self._theme.text_primary};")
            sc = QLabel(cmd.shortcut)
            sc.setStyleSheet(
                "font-family: 'JetBrains Mono', 'Consolas', monospace;"
                f"font-size: 10px; color: {self._theme.text_secondary};"
            )
            lay.addWidget(lbl)
            lay.addStretch()
            lay.addWidget(sc)
            item.setSizeHint(QSize(0, 32))
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, row)
        if self._filtered:
            self.list_widget.setCurrentRow(0)

    def _on_filter(self, text: str) -> None:
        self._populate(text)

    def _execute_selected(self) -> None:
        row = self.list_widget.currentRow()
        if 0 <= row < len(self._filtered):
            cb = self._filtered[row].callback
            self.accept()
            cb()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Down:
            nxt = min(self.list_widget.count() - 1, self.list_widget.currentRow() + 1)
            self.list_widget.setCurrentRow(nxt)
            return
        if event.key() == Qt.Key.Key_Up:
            prv = max(0, self.list_widget.currentRow() - 1)
            self.list_widget.setCurrentRow(prv)
            return
        super().keyPressEvent(event)
