"""Weekly study analytics and CSV/Markdown export."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPaintEvent, QPen, QShowEvent
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from faceclock.core.controller import StudyController, format_duration
from faceclock.storage.database import DailyStudyStat
from faceclock.ui.glass_theme import UITheme, enable_windows_acrylic, get_theme
from faceclock.ui.widgets import StageCard


class WeeklyBarChart(QWidget):
    """Lightweight native QPainter 7-day study bar chart with gradient & goal line."""

    def __init__(
        self,
        stats: list[DailyStudyStat],
        goal_minutes: float = 120.0,
        theme: UITheme | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._stats = stats
        self._goal_minutes = max(0.0, goal_minutes)
        self._theme = theme or get_theme("Midnight Glass")
        self.setMinimumHeight(210)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        pad_l, pad_r, pad_t, pad_b = 42, 16, 20, 30
        plot_w = max(1, w - pad_l - pad_r)
        plot_h = max(1, h - pad_t - pad_b)

        max_mins = max([s.active_seconds / 60.0 for s in self._stats] + [self._goal_minutes, 30.0])

        grid_color = QColor(148, 163, 184, 52) if self._theme.is_dark else QColor(15, 23, 42, 34)
        grid_pen = QPen(grid_color, 1)
        text_pen = QPen(QColor(self._theme.text_secondary))
        for frac in (0.0, 0.5, 1.0):
            y = int(pad_t + plot_h * (1.0 - frac))
            painter.setPen(grid_pen)
            painter.drawLine(pad_l, y, w - pad_r, y)
            painter.setPen(text_pen)
            painter.drawText(4, y + 4, f"{int(max_mins * frac)}m")

        if self._goal_minutes > 0:
            goal_y = int(pad_t + plot_h * (1.0 - min(1.0, self._goal_minutes / max_mins)))
            pen_goal = QPen(QColor(self._theme.accent_light), 1, Qt.PenStyle.DashLine)
            painter.setPen(pen_goal)
            painter.drawLine(pad_l, goal_y, w - pad_r, goal_y)

        if not self._stats:
            return

        slot_w = plot_w / len(self._stats)
        bar_w = max(14, min(38, int(slot_w * 0.52)))

        for idx, stat in enumerate(self._stats):
            mins = stat.active_seconds / 60.0
            bar_h = int((mins / max_mins) * plot_h) if max_mins > 0 else 0
            x = int(pad_l + idx * slot_w + (slot_w - bar_w) / 2)
            y = max(pad_t, pad_t + plot_h - bar_h)

            painter.setPen(Qt.PenStyle.NoPen)
            if mins > 0:
                painter.setBrush(QBrush(QColor(self._theme.accent_light)))
            else:
                painter.setBrush(grid_color)
            painter.drawRect(x, y, bar_w, max(3, bar_h))

            painter.setPen(text_pen)
            day_label = stat.date_str[5:]
            painter.drawText(x - 6, h - 22, bar_w + 12, 18, Qt.AlignmentFlag.AlignCenter, day_label)


class InsightsView(QWidget):
    """Embeddable Insights & Study Audit view."""

    def __init__(self, controller: StudyController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._theme = get_theme(controller.config.theme)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        self.title_lbl = QLabel("Insights & Streaks")
        self.title_lbl.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {self._theme.text_primary};")
        hdr.addWidget(self.title_lbl)
        hdr.addStretch()
        self.csv_btn = QPushButton("Export CSV...")
        self.csv_btn.setAutoDefault(False)
        self.csv_btn.clicked.connect(self._export_csv)
        self.md_btn = QPushButton("Export Markdown...")
        self.md_btn.setAutoDefault(False)
        self.md_btn.clicked.connect(self._export_md)
        hdr.addWidget(self.csv_btn)
        hdr.addWidget(self.md_btn)
        root.addLayout(hdr)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, stretch=1)
        self.refresh()

    def apply_theme(self, theme_name: str) -> None:
        self._theme = get_theme(theme_name)
        self.title_lbl.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {self._theme.text_primary};")
        self.refresh()

    def refresh(self) -> None:
        current_idx = self.tabs.currentIndex() if self.tabs.count() else 0
        while self.tabs.count():
            w = self.tabs.widget(0)
            self.tabs.removeTab(0)
            if w is not None:
                w.deleteLater()
        self.tabs.addTab(self._build_analytics_tab(), "Weekly Dashboard")
        if 0 <= current_idx < self.tabs.count():
            self.tabs.setCurrentIndex(current_idx)

    def _build_analytics_tab(self) -> QWidget:
        th = self._theme
        page = QWidget()
        page.setObjectName("transPage")
        page.setStyleSheet("QWidget#transPage { background: transparent; }")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(14)

        stats = self.controller.db.get_daily_stats(days=7)
        total_week = sum(s.active_seconds for s in stats)
        avg_day = total_week / 7.0
        streak = self.controller.db.get_streak_days(self.controller.config.streak_minimum_minutes * 60.0)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        freezes = streak // 7
        for title, val in (
            ("Last 7 Days", format_duration(total_week)),
            ("Daily Average", format_duration(avg_day)),
            ("Current Streak", f"{streak} day{'s' if streak != 1 else ''}"),
            ("Streak Freezes", f"{freezes} earned"),
        ):
            card = StageCard(th)
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(16, 14, 20, 18)
            t = QLabel(title)
            t.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {th.text_secondary}; border: none;")
            v = QLabel(val)
            v.setStyleSheet(
                "font-family: 'JetBrains Mono', 'Consolas', monospace;"
                f"font-size: 20px; font-weight: 700; color: {th.accent_light}; border: none;"
            )
            c_lay.addWidget(t)
            c_lay.addWidget(v)
            kpi_row.addWidget(card)
        lay.addLayout(kpi_row)

        chart_card = StageCard(th)
        ch_lay = QVBoxLayout(chart_card)
        ch_lay.setContentsMargins(16, 14, 20, 18)
        ch_hdr = QLabel("Active Study Minutes (Last 7 Days)")
        ch_hdr.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {th.text_secondary}; border: none;")
        ch_lay.addWidget(ch_hdr)
        ch_lay.addWidget(
            WeeklyBarChart(
                stats,
                goal_minutes=float(self.controller.config.daily_goal_minutes),
                theme=th,
            ),
            stretch=1,
        )
        lay.addWidget(chart_card, stretch=1)
        return page

    def _export_csv(self) -> None:
        default_name = f"faceclock_sessions_{datetime.now().strftime('%Y%m%d')}.csv"
        path_str, _ = QFileDialog.getSaveFileName(self, "Export CSV", default_name, "CSV (*.csv)")
        if path_str:
            count = self.controller.db.export_csv(Path(path_str))
            QMessageBox.information(self, "Export Complete", f"Exported {count} sessions to CSV.")

    def _export_md(self) -> None:
        default_name = f"faceclock_sessions_{datetime.now().strftime('%Y%m%d')}.md"
        path_str, _ = QFileDialog.getSaveFileName(
            self, "Export Markdown", default_name, "Markdown (*.md)"
        )
        if path_str:
            count = self.controller.db.export_markdown(Path(path_str))
            QMessageBox.information(self, "Export Complete", f"Exported {count} sessions to Markdown.")


class InsightsDialog(QDialog):
    """Standalone dialog wrapper around InsightsView."""

    def __init__(self, controller: StudyController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        t = get_theme(controller.config.theme)
        self._theme = t
        self.setWindowTitle("FaceClock Insights & Streaks")
        self.resize(700, 560)
        self.setStyleSheet(
            f"""
            QDialog {{ background-color: {t.win_bg}; color: {t.text_primary}; font-family: 'Bahnschrift', 'Segoe UI', sans-serif; }}
            QTabWidget::pane {{ background-color: {t.card_top}; border: 1px solid {t.card_border}; border-radius: 4px; }}
            QTabBar::tab {{
                background-color: {t.well_bg}; color: {t.text_secondary};
                padding: 8px 14px; border-radius: 3px; margin-right: 4px; font-weight: 600;
            }}
            QTabBar::tab:selected {{ background-color: {t.accent_tint_bg}; color: {t.accent_light}; border: 1px solid {t.accent_tint_border}; }}
            QPushButton {{
                background-color: {t.btn_bg}; color: {t.text_primary}; border: 1px solid {t.btn_border};
                border-radius: 3px; padding: 7px 14px; font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {t.btn_hover}; }}
            """
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)
        self.view = InsightsView(controller, self)
        lay.addWidget(self.view, stretch=1)

        foot = QHBoxLayout()
        foot.addStretch()
        done_btn = QPushButton("Done")
        done_btn.setAutoDefault(False)
        done_btn.setStyleSheet(
            f"background-color: {t.accent_dark}; color: {t.accent_btn_text}; border: 1px solid {t.accent_border}; font-weight: 700;"
        )
        done_btn.clicked.connect(self.accept)
        foot.addWidget(done_btn)
        lay.addLayout(foot)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        enable_windows_acrylic(int(self.winId()), is_dark=self._theme.is_dark)
