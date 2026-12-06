"""Weekly study analytics, CSV/Markdown export, and photo audit gallery."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPaintEvent, QPen, QPixmap, QShowEvent
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from faceclock.core.controller import StudyController, format_duration
from faceclock.storage.database import DailyStudyStat, StudySnapshotRecord
from faceclock.ui.glass_theme import UITheme, enable_windows_acrylic, get_theme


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
                grad = QLinearGradient(0, y, 0, pad_t + plot_h)
                grad.setColorAt(0.0, QColor(self._theme.accent_light))
                grad.setColorAt(1.0, QColor(self._theme.accent_dark))
                painter.setBrush(QBrush(grad))
            else:
                painter.setBrush(grid_color)
            painter.drawRoundedRect(x, y, bar_w, max(3, bar_h), 4, 4)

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
        self.title_lbl = QLabel("Insights & Study Audit")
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
        self.tabs.addTab(self._build_snapshots_tab(), "Study Photo Audit")
        if 0 <= current_idx < self.tabs.count():
            self.tabs.setCurrentIndex(current_idx)

    def _build_analytics_tab(self) -> QWidget:
        th = self._theme
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(14)

        stats = self.controller.db.get_daily_stats(days=7)
        total_week = sum(s.active_seconds for s in stats)
        avg_day = total_week / 7.0
        streak = self.controller.db.get_streak_days(self.controller.config.streak_minimum_minutes * 60.0)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        for title, val in (
            ("Last 7 Days", format_duration(total_week)),
            ("Daily Average", format_duration(avg_day)),
            ("Current Streak", f"{streak} day{'s' if streak != 1 else ''}"),
        ):
            card = QFrame()
            card.setStyleSheet(f"QFrame {{ background-color: {th.well_bg}; border: none; border-radius: 12px; }}")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(14, 12, 14, 12)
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

        chart_card = QFrame()
        chart_card.setStyleSheet(f"QFrame {{ background-color: {th.well_bg}; border: none; border-radius: 12px; }}")
        ch_lay = QVBoxLayout(chart_card)
        ch_lay.setContentsMargins(14, 12, 14, 12)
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

    def _build_snapshots_tab(self) -> QWidget:
        th = self._theme
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        top_bar = QHBoxLayout()
        info = QLabel(
            "Local snapshots (off by default). Enable in Preferences -> Pause-only or periodic audit."
        )
        info.setWordWrap(True)
        info.setStyleSheet(f"font-size: 11px; color: {th.text_secondary};")
        del_btn = QPushButton("Delete All Audit Data")
        del_btn.setAutoDefault(False)
        del_btn.clicked.connect(self._delete_all_snapshots)
        top_bar.addWidget(info, stretch=1)
        top_bar.addWidget(del_btn)
        outer.addLayout(top_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        grid = QGridLayout(container)
        grid.setSpacing(10)

        snapshots: list[StudySnapshotRecord] = self.controller.get_recent_snapshots()
        if not snapshots:
            empty = QLabel(
                "No study photos captured yet. Enable Study Audit Photos in Preferences to capture periodic frames."
            )
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(f"color: {th.text_secondary}; padding: 30px;")
            grid.addWidget(empty, 0, 0)
        else:
            for idx, snap in enumerate(snapshots):
                grid.addWidget(self._make_snapshot_card(snap), idx // 3, idx % 3)

        scroll.setWidget(container)
        outer.addWidget(scroll)
        return page

    def _make_snapshot_card(self, snap: StudySnapshotRecord) -> QFrame:
        th = self._theme
        card = QFrame()
        card.setStyleSheet(f"QFrame {{ background-color: {th.well_bg}; border: none; border-radius: 12px; }}")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(5)

        img_lbl = QLabel()
        img_lbl.setFixedSize(185, 120)
        img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        img_lbl.setStyleSheet("border: none; background-color: rgba(0, 0, 0, 0.25); border-radius: 8px;")
        p = Path(snap.image_path)
        if p.exists():
            pix = QPixmap(str(p)).scaled(
                img_lbl.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            img_lbl.setPixmap(pix)
        else:
            img_lbl.setText("Image deleted")

        color = (
            "#34D399" if snap.state == "studying" else (
                "#FBBF24" if snap.state == "paused_away" else "#FB7185"
            )
        )
        state_lbl = QLabel(f"{snap.captured_at.replace('T', ' ')}  •  {snap.state.upper()}")
        state_lbl.setStyleSheet(f"font-size: 9px; font-weight: 700; color: {color}; border: none;")

        reason_lbl = QLabel(snap.reason)
        reason_lbl.setWordWrap(True)
        reason_lbl.setStyleSheet(f"font-size: 10px; color: {th.text_secondary}; border: none;")

        lay.addWidget(img_lbl)
        lay.addWidget(state_lbl)
        lay.addWidget(reason_lbl)
        return card

    def _delete_all_snapshots(self) -> None:
        reply = QMessageBox.question(
            self,
            "Delete All Audit Data",
            "Delete all locally stored study audit photos and records?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            removed = self.controller.db.delete_all_snapshots()
            self.refresh()
            QMessageBox.information(self, "Deleted", f"Removed {removed} audit snapshot(s).")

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
        self.setWindowTitle("FaceClock Insights & Study Audit")
        self.resize(700, 560)
        self.setStyleSheet(
            f"""
            QDialog {{ background-color: {t.win_bg}; color: {t.text_primary}; font-family: 'Segoe UI', sans-serif; }}
            QTabWidget::pane {{ background-color: {t.card_top}; border: 1px solid {t.card_border}; border-radius: 12px; }}
            QTabBar::tab {{
                background-color: {t.well_bg}; color: {t.text_secondary};
                padding: 8px 16px; border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 4px; font-weight: 600;
            }}
            QTabBar::tab:selected {{ background-color: {t.accent_tint_bg}; color: {t.accent_light}; border: 1px solid {t.accent_tint_border}; }}
            QPushButton {{
                background-color: {t.btn_bg}; color: {t.text_primary}; border: 1px solid {t.btn_border};
                border-radius: 10px; padding: 7px 14px; font-weight: 600;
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
