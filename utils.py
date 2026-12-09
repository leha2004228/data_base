# -*- coding: utf-8 -*-
"""Вспомогательные функции."""
from __future__ import annotations

import csv
import os
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Sequence

from PyQt6.QtCore import QDate, QDateTime
from PyQt6.QtWidgets import QMessageBox, QWidget

from .config import ROOT


def format_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Да" if value else "Нет"
    if isinstance(value, datetime):
        return value.strftime("%d.%m.%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float):
        text = f"{value:,.2f}".replace(",", " ").replace(".", ",")
        return text
    return str(value)


def qdate_to_date(value: QDate) -> date:
    return date(value.year(), value.month(), value.day())


def qdatetime_to_datetime(value: QDateTime) -> datetime:
    return value.toPyDateTime()


def to_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, QDate):
        return qdate_to_date(value)
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(str(value), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Некорректная дата: {value}")


def safe_filename(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]+', "_", name)
    return name.strip() or "export"


def ensure_extension(path: str, extension: str) -> str:
    if not path.lower().endswith(extension.lower()):
        return path + extension
    return path


def export_rows(path: str, columns: Sequence[str], rows: Sequence[Sequence[Any]], fmt: str) -> None:
    """Экспорт результата запроса в CSV или XLSX."""
    fmt = fmt.lower()
    if fmt == "csv":
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.writer(fh, delimiter=";")
            writer.writerow(columns)
            for row in rows:
                writer.writerow(["" if v is None else format_value(v) for v in row])
        return
    if fmt in ("xlsx", "excel"):
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter

        wb = Workbook()
        ws = wb.active
        ws.title = "Результат"
        header_fill = PatternFill("solid", fgColor="DBEAFE")
        for col_index, title in enumerate(columns, start=1):
            cell = ws.cell(row=1, column=col_index, value=title)
            cell.font = Font(bold=True)
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for row_index, row in enumerate(rows, start=2):
            for col_index, value in enumerate(row, start=1):
                if isinstance(value, (date, datetime)):
                    value = value.strftime("%d.%m.%Y")
                elif isinstance(value, Decimal):
                    value = float(value)
                ws.cell(row=row_index, column=col_index, value=value)
        for col_index, title in enumerate(columns, start=1):
            width = max(len(str(title)) + 2, 12)
            ws.column_dimensions[get_column_letter(col_index)].width = min(width, 45)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        wb.save(path)
        return
    raise ValueError(f"Неподдерживаемый формат экспорта: {fmt}")


def show_error(parent: QWidget | None, title: str, message: str) -> None:
    QMessageBox.critical(parent, title, message)


def show_info(parent: QWidget | None, title: str, message: str) -> None:
    QMessageBox.information(parent, title, message)


def ask_yes_no(parent: QWidget | None, title: str, message: str) -> bool:
    answer = QMessageBox.question(
        parent, title, message,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return answer == QMessageBox.StandardButton.Yes


def friendly_db_error(exc: Exception) -> str:
    text = str(exc)
    if "duplicate key" in text or "уникальности" in text:
        return "Запись с таким значением уже существует. Проверьте уникальные поля."
    if "foreign key" in text or "внешнего ключа" in text:
        return "Нарушена ссылочная целостность: запись используется в других таблицах."
    if "not-null" in text or "null value" in text or "NULL" in text:
        return "Не заполнены обязательные поля."
    if "check constraint" in text or "ограничение" in text:
        return "Данные не прошли проверку ограничений базы данных."
    if "invalid input syntax" in text:
        return "Некорректный формат введённых данных."
    return text


def project_path(*parts: str) -> Path:
    return ROOT.joinpath(*parts)


def open_path(path: str | Path) -> None:
    os.startfile(str(path))  # type: ignore[attr-defined]
