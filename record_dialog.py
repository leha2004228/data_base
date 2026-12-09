# -*- coding: utf-8 -*-
"""Универсальная форма добавления и редактирования записи."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from PyQt6.QtCore import QDate, QDateTime, Qt
from PyQt6.QtGui import QDoubleValidator, QIntValidator
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDateEdit, QDateTimeEdit, QDialog, QDialogButtonBox,
    QFormLayout, QLabel, QLineEdit, QMessageBox, QScrollArea, QTextEdit, QVBoxLayout,
    QWidget,
)

from .db import Database
from .metadata import ColumnMeta, TableMeta
from .utils import format_value


class NullableDateEdit(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from PyQt6.QtWidgets import QHBoxLayout

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.check = QCheckBox("указана")
        self.edit = QDateEdit()
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("dd.MM.yyyy")
        self.edit.setDate(QDate.currentDate())
        self.check.toggled.connect(self.edit.setEnabled)
        layout.addWidget(self.check)
        layout.addWidget(self.edit, 1)
        self.edit.setEnabled(False)

    def set_date(self, value: date | datetime | None) -> None:
        if value is None:
            self.check.setChecked(False)
            return
        self.check.setChecked(True)
        if isinstance(value, datetime):
            value = value.date()
        self.edit.setDate(QDate(value.year, value.month, value.day))

    def value(self) -> date | None:
        if not self.check.isChecked():
            return None
        qd = self.edit.date()
        return date(qd.year(), qd.month(), qd.day())


class NullableDateTimeEdit(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from PyQt6.QtWidgets import QHBoxLayout

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.check = QCheckBox("указана")
        self.edit = QDateTimeEdit()
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("dd.MM.yyyy HH:mm")
        self.edit.setDateTime(QDateTime.currentDateTime())
        self.check.toggled.connect(self.edit.setEnabled)
        layout.addWidget(self.check)
        layout.addWidget(self.edit, 1)
        self.edit.setEnabled(False)

    def set_value(self, value: datetime | None) -> None:
        if value is None:
            self.check.setChecked(False)
            return
        self.check.setChecked(True)
        qdt = QDateTime(value.year, value.month, value.day,
                        value.hour, value.minute, value.second)
        self.edit.setDateTime(qdt)

    def value(self) -> datetime | None:
        if not self.check.isChecked():
            return None
        return self.edit.dateTime().toPyDateTime()


class RecordDialog(QDialog):
    """Диалог создания/изменения записи, построенный по метаданным таблицы."""

    def __init__(self, database: Database, meta: TableMeta, row: dict[str, Any] | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = database
        self.meta = meta
        self.row = row
        self.widgets: dict[str, QWidget] = {}
        self.columns = [c for c in meta.columns if not c.hidden and not c.readonly]

        self.setWindowTitle(("Изменение записи — " if row else "Новая запись — ") + meta.title)
        self.setMinimumWidth(560)
        self._build_ui()
        if row:
            self._load_values(row)
        else:
            self._load_defaults()

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        header = QLabel(self.meta.title)
        header.setObjectName("Section")
        outer.addWidget(header)
        if self.row and self.meta.pk_columns:
            key_text = ", ".join(f'{pk} = {format_value(self.row.get(pk))}'
                                 for pk in self.meta.pk_columns)
            hint = QLabel(f"Ключ записи: {key_text}")
            hint.setObjectName("Subtitle")
            outer.addWidget(hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        self.form = QFormLayout(container)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        scroll.setWidget(container)
        outer.addWidget(scroll, 1)

        for col in self.columns:
            widget = self._create_widget(col)
            self.widgets[col.name] = widget
            label = col.label + (" *" if col.required else "")
            self.form.addRow(label, widget)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    # ------------------------------------------------------------------
    def _create_widget(self, col: ColumnMeta) -> QWidget:
        if col.kind == "fk":
            combo = QComboBox()
            combo.setEditable(False)
            if col.nullable:
                combo.addItem("— не выбрано —", None)
            try:
                options = self.db.lookup_options(col.fk_table)  # type: ignore[arg-type]
            except Exception:
                options = []
            for value, label in options:
                combo.addItem(f"{label} (ID {value})", value)
            return combo
        if col.kind == "enum":
            combo = QComboBox()
            if col.nullable:
                combo.addItem("— не выбрано —", None)
            for value in col.enum_values:
                combo.addItem(value, value)
            return combo
        if col.kind == "bool":
            check = QCheckBox()
            return check
        if col.kind == "date":
            return NullableDateEdit()
        if col.kind == "datetime":
            return NullableDateTimeEdit()
        if col.kind == "int":
            edit = QLineEdit()
            edit.setValidator(QIntValidator(-2_147_483_648, 2_147_483_647, edit))
            edit.setPlaceholderText("не задано" if col.nullable else "целое число")
            return edit
        if col.kind == "decimal":
            edit = QLineEdit()
            validator = QDoubleValidator(-1e12, 1e12, 2, edit)
            validator.setNotation(QDoubleValidator.Notation.StandardNotation)
            edit.setValidator(validator)
            edit.setPlaceholderText("0,00")
            return edit
        multiline = (col.max_length or 0) > 200 or any(
            word in col.name for word in ("Комментарий", "Описание", "Причина")
        )
        if multiline:
            text = QTextEdit()
            text.setFixedHeight(80)
            if col.max_length:
                text.setPlaceholderText(f"не более {col.max_length} символов")
            return text
        edit = QLineEdit()
        if col.max_length:
            edit.setMaxLength(col.max_length)
        return edit

    # ------------------------------------------------------------------
    def _load_defaults(self) -> None:
        today = date.today()
        for col in self.columns:
            widget = self.widgets[col.name]
            default = col.default
            if col.kind == "fk":
                combo = widget  # type: ignore[assignment]
                if default is not None:
                    index = combo.findData(default)
                    if index >= 0:
                        combo.setCurrentIndex(index)
                continue
            if col.kind == "enum":
                combo = widget  # type: ignore[assignment]
                if default and combo.findData(default) >= 0:
                    combo.setCurrentIndex(combo.findData(default))
                elif combo.count():
                    combo.setCurrentIndex(0)
            elif col.kind == "bool":
                widget.setChecked(bool(default))  # type: ignore[attr-defined]
            elif col.kind == "date":
                value = today if default == "NOW" else None
                if isinstance(default, str) and default not in ("NOW", "AUTO"):
                    try:
                        value = date.fromisoformat(default)
                    except ValueError:
                        value = None
                if value is None and col.required:
                    value = today
                widget.set_date(value)  # type: ignore[attr-defined]
            elif col.kind == "datetime":
                value = datetime.now() if default == "NOW" or col.required else None
                widget.set_value(value)  # type: ignore[attr-defined]
            elif col.kind == "int":
                widget.setText("" if default in (None, "AUTO", "NOW") else str(default))  # type: ignore[attr-defined]
            elif col.kind == "decimal":
                widget.setText("" if default in (None, "AUTO", "NOW") else str(default))
            else:
                text = "" if default in (None, "AUTO", "NOW") else str(default)
                if isinstance(widget, QTextEdit):
                    widget.setPlainText(text)
                else:
                    widget.setText(text)

    def _load_values(self, row: dict[str, Any]) -> None:
        for col in self.columns:
            widget = self.widgets[col.name]
            value = row.get(col.name)
            if col.kind == "fk":
                combo = widget  # type: ignore[assignment]
                index = combo.findData(value)
                combo.setCurrentIndex(index if index >= 0 else (0 if col.nullable else -1))
            elif col.kind == "enum":
                combo = widget  # type: ignore[assignment]
                index = combo.findData(value)
                combo.setCurrentIndex(index if index >= 0 else 0)
            elif col.kind == "bool":
                widget.setChecked(bool(value))  # type: ignore[attr-defined]
            elif col.kind == "date":
                widget.set_date(value)  # type: ignore[attr-defined]
            elif col.kind == "datetime":
                widget.set_value(value)  # type: ignore[attr-defined]
            elif col.kind == "int":
                widget.setText("" if value is None else str(value))  # type: ignore[attr-defined]
            elif col.kind == "decimal":
                widget.setText("" if value is None else str(value).replace(".", ","))
            else:
                text = "" if value is None else str(value)
                if isinstance(widget, QTextEdit):
                    widget.setPlainText(text)
                else:
                    widget.setText(text)

    # ------------------------------------------------------------------
    def collect(self) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for col in self.columns:
            widget = self.widgets[col.name]
            if col.kind == "fk":
                values[col.name] = widget.currentData()  # type: ignore[attr-defined]
            elif col.kind == "enum":
                values[col.name] = widget.currentData()  # type: ignore[attr-defined]
            elif col.kind == "bool":
                values[col.name] = widget.isChecked()  # type: ignore[attr-defined]
            elif col.kind in ("date", "datetime"):
                values[col.name] = widget.value()  # type: ignore[attr-defined]
            elif col.kind == "int":
                text = widget.text().strip()  # type: ignore[attr-defined]
                values[col.name] = int(text) if text else None
            elif col.kind == "decimal":
                text = widget.text().strip().replace(",", ".")  # type: ignore[attr-defined]
                values[col.name] = Decimal(text) if text else None
            else:
                if isinstance(widget, QTextEdit):
                    text = widget.toPlainText().strip()
                else:
                    text = widget.text().strip()  # type: ignore[attr-defined]
                values[col.name] = text if text != "" else None
        return values

    def validate(self) -> list[str]:
        errors: list[str] = []
        for col in self.columns:
            widget = self.widgets[col.name]
            empty = False
            if col.kind == "fk":
                empty = widget.currentData() is None  # type: ignore[attr-defined]
            elif col.kind == "enum":
                empty = widget.currentData() is None  # type: ignore[attr-defined]
            elif col.kind == "date":
                empty = widget.value() is None  # type: ignore[attr-defined]
            elif col.kind == "datetime":
                empty = widget.value() is None  # type: ignore[attr-defined]
            elif col.kind == "int":
                empty = not widget.text().strip()  # type: ignore[attr-defined]
            elif col.kind == "decimal":
                empty = not widget.text().strip()  # type: ignore[attr-defined]
            elif col.kind == "text":
                text = (widget.toPlainText() if isinstance(widget, QTextEdit)
                        else widget.text())  # type: ignore[attr-defined]
                empty = not text.strip()
            if col.required and empty:
                errors.append(f"Поле «{col.label}» обязательно для заполнения.")
                continue
            if col.kind == "text":
                text = (widget.toPlainText() if isinstance(widget, QTextEdit)
                        else widget.text())  # type: ignore[attr-defined]
                if col.max_length and len(text) > col.max_length:
                    errors.append(f"Поле «{col.label}» длиннее {col.max_length} символов.")
            if col.kind == "decimal":
                text = widget.text().strip().replace(",", ".")  # type: ignore[attr-defined]
                if text:
                    try:
                        Decimal(text)
                    except InvalidOperation:
                        errors.append(f"Поле «{col.label}»: некорректное число.")
            if col.kind == "int":
                text = widget.text().strip()  # type: ignore[attr-defined]
                if text:
                    try:
                        int(text)
                    except ValueError:
                        errors.append(f"Поле «{col.label}»: некорректное целое число.")
        return errors

    def accept(self) -> None:  # noqa: D401
        errors = self.validate()
        if errors:
            QMessageBox.warning(self, "Проверка данных", "\n".join(errors))
            return
        super().accept()
