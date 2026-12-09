# -*- coding: utf-8 -*-
"""Темы оформления и масштабирование интерфейса."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication

LIGHT = {
    "bg": "#f3f5f9",
    "surface": "#ffffff",
    "surface2": "#eef2f7",
    "text": "#1f2937",
    "muted": "#6b7280",
    "accent": "#2563eb",
    "accent_hover": "#1d4ed8",
    "border": "#d5dbe5",
    "header": "#e8edf5",
    "selection": "#dbeafe",
    "danger": "#dc2626",
    "success": "#16a34a",
}

DARK = {
    "bg": "#111827",
    "surface": "#1f2937",
    "surface2": "#273244",
    "text": "#e5e7eb",
    "muted": "#9ca3af",
    "accent": "#60a5fa",
    "accent_hover": "#3b82f6",
    "border": "#374151",
    "header": "#374151",
    "selection": "#1e3a5f",
    "danger": "#f87171",
    "success": "#4ade80",
}


def palette(theme: str) -> dict[str, str]:
    return DARK if theme == "dark" else LIGHT


def stylesheet(theme: str) -> str:
    c = palette(theme)
    return f"""
    QWidget {{
        background-color: {c['bg']};
        color: {c['text']};
        selection-background-color: {c['selection']};
        selection-color: {c['text']};
    }}
    QMainWindow, QDialog {{ background-color: {c['bg']}; }}
    QMenuBar {{
        background-color: {c['surface']};
        border-bottom: 1px solid {c['border']};
        padding: 2px;
    }}
    QMenuBar::item {{ padding: 6px 12px; border-radius: 4px; }}
    QMenuBar::item:selected {{ background-color: {c['selection']}; }}
    QMenu {{
        background-color: {c['surface']};
        border: 1px solid {c['border']};
        padding: 4px;
    }}
    QMenu::item {{ padding: 6px 24px 6px 12px; border-radius: 4px; }}
    QMenu::item:selected {{ background-color: {c['selection']}; }}
    QToolBar {{
        background-color: {c['surface']};
        border-bottom: 1px solid {c['border']};
        spacing: 6px;
        padding: 4px;
    }}
    QStatusBar {{ background-color: {c['surface']}; color: {c['muted']}; }}
    QPushButton {{
        background-color: {c['accent']};
        color: white;
        border: none;
        border-radius: 6px;
        padding: 7px 14px;
        font-weight: 600;
    }}
    QPushButton:hover {{ background-color: {c['accent_hover']}; }}
    QPushButton:disabled {{ background-color: {c['border']}; color: {c['muted']}; }}
    QPushButton[flat="true"] {{
        background-color: transparent;
        color: {c['text']};
        border: 1px solid {c['border']};
    }}
    QPushButton[flat="true"]:hover {{ background-color: {c['surface2']}; }}
    QPushButton[danger="true"] {{ background-color: {c['danger']}; }}
    QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QDateEdit, QDateTimeEdit,
    QSpinBox, QDoubleSpinBox {{
        background-color: {c['surface']};
        color: {c['text']};
        border: 1px solid {c['border']};
        border-radius: 6px;
        padding: 5px 8px;
    }}
    QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus,
    QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid {c['accent']}; }}
    QComboBox QAbstractItemView {{
        background-color: {c['surface']};
        border: 1px solid {c['border']};
        selection-background-color: {c['selection']};
    }}
    QTableView, QTableWidget, QTreeView, QListWidget {{
        background-color: {c['surface']};
        alternate-background-color: {c['surface2']};
        border: 1px solid {c['border']};
        border-radius: 6px;
        gridline-color: {c['border']};
    }}
    QHeaderView::section {{
        background-color: {c['header']};
        color: {c['text']};
        border: none;
        border-right: 1px solid {c['border']};
        border-bottom: 1px solid {c['border']};
        padding: 6px;
        font-weight: 600;
    }}
    QTableView::item {{ padding: 4px; }}
    QTabWidget::pane {{
        border: 1px solid {c['border']};
        border-radius: 6px;
        background-color: {c['surface']};
    }}
    QTabBar::tab {{
        background-color: {c['surface2']};
        color: {c['muted']};
        padding: 8px 16px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        margin-right: 2px;
    }}
    QTabBar::tab:selected {{
        background-color: {c['surface']};
        color: {c['text']};
        border-bottom: 2px solid {c['accent']};
    }}
    QGroupBox {{
        border: 1px solid {c['border']};
        border-radius: 8px;
        margin-top: 12px;
        padding-top: 10px;
        font-weight: 600;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 4px;
    }}
    QLabel#Title {{ font-size: 22pt; font-weight: 700; color: {c['text']}; }}
    QLabel#Subtitle {{ font-size: 11pt; color: {c['muted']}; }}
    QLabel#Section {{ font-size: 14pt; font-weight: 700; color: {c['text']}; }}
    QLabel#Card {{ background-color: {c['surface']}; border: 1px solid {c['border']};
                   border-radius: 10px; padding: 14px; }}
    QLabel#Error {{ color: {c['danger']}; font-weight: 600; }}
    QLabel#Success {{ color: {c['success']}; font-weight: 600; }}
    QScrollArea {{ border: none; }}
    QToolTip {{
        background-color: {c['surface']};
        color: {c['text']};
        border: 1px solid {c['border']};
        padding: 4px;
    }}
    """


def apply_theme(app: QApplication, theme: str = "light", font_scale: int = 100) -> None:
    app.setStyle("Fusion")
    base_size = max(8, round(10 * font_scale / 100))
    font = QFont("Segoe UI", base_size)
    app.setFont(font)
    app.setStyleSheet(stylesheet(theme))
    app.setProperty("theme", theme)
    app.setProperty("font_scale", font_scale)
