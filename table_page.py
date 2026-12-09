# -*- coding: utf-8 -*-
"""Универсальная страница просмотра и редактирования таблицы."""
from __future__ import annotations

from typing import Any, Callable

from PyQt6.QtCore import QSortFilterProxyModel, Qt, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMenu, QMessageBox, QPushButton, QTableView, QVBoxLayout, QWidget,
)

from .crud import CrudService
from .db import Database
from .metadata import TableMeta
from .models import QueryTableModel
from .permissions import can
from .record_dialog import RecordDialog
from .utils import export_rows, friendly_db_error, show_error, show_info


class TablePage(QWidget):
    related_requested = pyqtSignal(str)

    def __init__(self, database: Database, meta: TableMeta, role: str,
                 audit: Callable[[str, str, str, str], None] | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = database
        self.meta = meta
        self.role = role
        self.audit = audit
        self.crud = CrudService(database)
        self.model = QueryTableModel(meta)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setSortRole(Qt.ItemDataRole.UserRole)
        self.proxy.setDynamicSortFilter(True)
        self._build_ui()
        self.reload()

    # ------------------------------------------------------------------
    @property
    def can_create(self) -> bool:
        return can(self.role, self.meta.name, "create") and self.meta.can_edit

    @property
    def can_update(self) -> bool:
        return can(self.role, self.meta.name, "update") and self.meta.can_edit

    @property
    def can_delete(self) -> bool:
        return can(self.role, self.meta.name, "delete") and self.meta.can_delete

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel(self.meta.title)
        title.setObjectName("Section")
        header.addWidget(title)
        header.addStretch(1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по всем столбцам…")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(320)
        self.search.textChanged.connect(self._apply_filter)
        header.addWidget(self.search)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        self.btn_add = QPushButton("Добавить")
        self.btn_edit = QPushButton("Изменить")
        self.btn_delete = QPushButton("Удалить")
        self.btn_refresh = QPushButton("Обновить")
        self.btn_csv = QPushButton("Экспорт CSV")
        self.btn_excel = QPushButton("Экспорт Excel")
        for button in (self.btn_edit, self.btn_delete, self.btn_refresh,
                       self.btn_csv, self.btn_excel):
            button.setProperty("flat", True)
        self.btn_delete.setProperty("danger", True)
        toolbar.addWidget(self.btn_add)
        toolbar.addWidget(self.btn_edit)
        toolbar.addWidget(self.btn_delete)
        toolbar.addSpacing(12)
        toolbar.addWidget(self.btn_refresh)
        toolbar.addStretch(1)
        toolbar.addWidget(self.btn_csv)
        toolbar.addWidget(self.btn_excel)
        layout.addLayout(toolbar)

        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.doubleClicked.connect(self._edit_current)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        layout.addWidget(self.table, 1)

        footer = QHBoxLayout()
        self.count_label = QLabel()
        self.count_label.setObjectName("Subtitle")
        footer.addWidget(self.count_label)
        footer.addStretch(1)
        rights = []
        rights.append("добавление" if self.can_create else "добавление запрещено")
        rights.append("изменение" if self.can_update else "изменение запрещено")
        rights.append("удаление" if self.can_delete else "удаление запрещено")
        hint = QLabel("Права: " + ", ".join(rights))
        hint.setObjectName("Subtitle")
        footer.addWidget(hint)
        layout.addLayout(footer)

        self.btn_add.setEnabled(self.can_create)
        self.btn_edit.setEnabled(self.can_update)
        self.btn_delete.setEnabled(self.can_delete)
        self.btn_add.clicked.connect(self._add)
        self.btn_edit.clicked.connect(self._edit_current)
        self.btn_delete.clicked.connect(self._delete_current)
        self.btn_refresh.clicked.connect(self.reload)
        self.btn_csv.clicked.connect(lambda: self._export("csv"))
        self.btn_excel.clicked.connect(lambda: self._export("xlsx"))

    # ------------------------------------------------------------------
    def reload(self) -> None:
        try:
            rows = self.db.query(self.meta.select_sql)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка загрузки", friendly_db_error(exc))
            rows = []
        self.model.set_rows(rows)
        self.proxy.invalidate()
        self._resize_columns()
        self._update_count()

    def _resize_columns(self) -> None:
        self.table.resizeColumnsToContents()
        header = self.table.horizontalHeader()
        for index in range(self.model.columnCount()):
            if header.sectionSize(index) > 260:
                header.resizeSection(index, 260)
            elif header.sectionSize(index) < 70:
                header.resizeSection(index, 70)

    def _update_count(self) -> None:
        total = self.model.rowCount()
        shown = self.proxy.rowCount()
        self.count_label.setText(f"Показано записей: {shown} из {total}")

    def _apply_filter(self, text: str) -> None:
        self.proxy.setFilterFixedString(text)
        self._update_count()

    # ------------------------------------------------------------------
    def _current_source_row(self) -> dict[str, Any] | None:
        index = self.table.currentIndex()
        if not index.isValid():
            return None
        source = self.proxy.mapToSource(index)
        return self.model.raw_row(source.row())

    def _add(self) -> None:
        if not self.can_create:
            return
        dialog = RecordDialog(self.db, self.meta, parent=self)
        if dialog.exec() != RecordDialog.DialogCode.Accepted:
            return
        try:
            values = dialog.collect()
            key = self.crud.insert(self.meta, values)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка добавления", friendly_db_error(exc))
            self._audit("Добавление записи", str(key if 'key' in locals() else ""), "ERROR")
            return
        self._audit("Добавление записи", str(key or ""), "OK")
        self.reload()
        show_info(self, "Готово", "Запись успешно добавлена.")

    def _edit_current(self) -> None:
        if not self.can_update:
            return
        row = self._current_source_row()
        if row is None:
            show_info(self, "Изменение", "Выберите запись в таблице.")
            return
        key = {pk: row.get(pk) for pk in self.meta.pk_columns}
        dialog = RecordDialog(self.db, self.meta, row=row, parent=self)
        if dialog.exec() != RecordDialog.DialogCode.Accepted:
            return
        try:
            values = dialog.collect()
            self.crud.update(self.meta, key, values)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка изменения", friendly_db_error(exc))
            self._audit("Изменение записи", str(list(key.values())), "ERROR")
            return
        self._audit("Изменение записи", str(list(key.values())), "OK")
        self.reload()

    def _delete_current(self) -> None:
        if not self.can_delete:
            return
        row = self._current_source_row()
        if row is None:
            show_info(self, "Удаление", "Выберите запись в таблице.")
            return
        key = {pk: row.get(pk) for pk in self.meta.pk_columns}
        title = self.meta.title
        answer = QMessageBox.question(
            self, "Подтверждение удаления",
            f"Удалить запись из таблицы «{title}»?\n\nКлюч: "
            + ", ".join(f"{pk} = {value}" for pk, value in key.items()),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.crud.delete(self.meta, key)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка удаления", friendly_db_error(exc))
            self._audit("Удаление записи", str(list(key.values())), "ERROR")
            return
        self._audit("Удаление записи", str(list(key.values())), "OK")
        self.reload()

    # ------------------------------------------------------------------
    def _visible_rows(self) -> list[dict[str, Any]]:
        rows = []
        for proxy_row in range(self.proxy.rowCount()):
            source = self.proxy.mapToSource(self.proxy.index(proxy_row, 0))
            rows.append(self.model.raw_row(source.row()))
        return rows

    def _export(self, fmt: str) -> None:
        extension = ".csv" if fmt == "csv" else ".xlsx"
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт данных",
            f"{self.meta.title}{extension}",
            "CSV (*.csv)" if fmt == "csv" else "Excel (*.xlsx)",
        )
        if not path:
            return
        if not path.lower().endswith(extension):
            path += extension
        columns = [c.label for c in self.model.columns]
        rows = []
        for row in self._visible_rows():
            values = []
            for col in self.model.columns:
                value = row.get(col.name)
                if col.kind == "fk" and row.get(f"__fk_{col.name}") not in (None, ""):
                    value = row.get(f"__fk_{col.name}")
                values.append(value)
            rows.append(values)
        try:
            export_rows(path, columns, rows, fmt)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка экспорта", str(exc))
            return
        self._audit("Экспорт данных", self.meta.title, "OK")
        show_info(self, "Экспорт завершён", f"Данные сохранены в файл:\n{path}")

    # ------------------------------------------------------------------
    def _context_menu(self, position) -> None:
        index = self.table.indexAt(position)
        if not index.isValid():
            return
        source_col = self.proxy.mapToSource(index).column()
        col = self.model.columns[source_col]
        menu = QMenu(self)
        if col.kind == "fk" and col.fk_table:
            action = QAction(f"Открыть таблицу «{col.fk_table}»", menu)
            action.triggered.connect(lambda: self.related_requested.emit(col.fk_table))
            menu.addAction(action)
        if self.can_update:
            edit = QAction("Изменить запись", menu)
            edit.triggered.connect(self._edit_current)
            menu.addAction(edit)
        if self.can_delete:
            delete = QAction("Удалить запись", menu)
            delete.triggered.connect(self._delete_current)
            menu.addAction(delete)
        if not menu.isEmpty():
            menu.exec(self.table.viewport().mapToGlobal(position))

    def _audit(self, action: str, record: str, result: str) -> None:
        if self.audit:
            self.audit(action, self.meta.title, record, result)
