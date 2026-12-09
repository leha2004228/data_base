# -*- coding: utf-8 -*-
"""Модель таблицы для QTableView с читаемыми внешними ключами и сортировкой."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt

from .metadata import TableMeta
from .utils import format_value


class QueryTableModel(QAbstractTableModel):
    def __init__(self, meta: TableMeta) -> None:
        super().__init__()
        self.meta = meta
        self.columns = meta.visible_columns
        self.rows: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    def set_rows(self, rows: list[dict[str, Any]]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section: int, orientation: Qt.Orientation,  # noqa: N802
                   role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(self.columns):
            col = self.columns[section]
            if role == Qt.ItemDataRole.DisplayRole:
                return col.label
            if role == Qt.ItemDataRole.ToolTipRole:
                return f"{self.columns[section].name}\nТип: {col.data_type}"
        return None

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        col = self.columns[index.column()]
        row = self.rows[index.row()]
        value = row.get(col.name)
        fk_value = row.get(f"__fk_{col.name}")
        display_value = fk_value if (col.kind == "fk" and fk_value not in (None, "")) else value
        if role == Qt.ItemDataRole.DisplayRole:
            return format_value(display_value)
        if role == Qt.ItemDataRole.UserRole:
            return self._sort_key(display_value)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            if col.kind in ("int", "decimal"):
                return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if col.kind in ("date", "datetime", "bool"):
                return int(Qt.AlignmentFlag.AlignCenter)
        if role == Qt.ItemDataRole.ToolTipRole and col.kind == "fk" and fk_value not in (None, ""):
            return f"{col.label}: {fk_value}\nСсылка на таблицу «{col.fk_table}»"
        return None

    @staticmethod
    def _sort_key(value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, datetime):
            return value.isoformat(sep=" ")
        if isinstance(value, date):
            return value.isoformat()
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, (int, float)):
            return value
        return str(value).casefold()

    def raw_row(self, row_index: int) -> dict[str, Any]:
        return self.rows[row_index]
