# -*- coding: utf-8 -*-
"""Раздел «Документы»: шаблонные запросы, свободный SQL и экспорт результатов."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QFileDialog, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
    QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .db import Database
from .permissions import (
    ROLE_ADMIN, ROLE_BRIGADIER, ROLE_DIRECTOR, ROLE_FOREMAN, ROLE_HR,
    ROLE_READER, ROLE_SITE_CHIEF, ROLE_SU_MANAGER,
)
from .utils import export_rows, format_value, friendly_db_error, show_error, show_info


@dataclass
class ReportTemplate:
    code: str
    title: str
    description: str
    sql: str
    needs_object: bool = False
    needs_period: bool = False


REPORTS: list[ReportTemplate] = [
    ReportTemplate(
        "objects", "Сводка по строительным объектам",
        "Перечень объектов с договорами, заказчиками, строительными управлениями, "
        "участками и стоимостью строительства.",
        """SELECT o."Название" AS "Объект", o."Номер_объекта" AS "Номер",
       d."Номер_договора" AS "Договор", z."Название" AS "Заказчик",
       su."Название" AS "Строительное управление", u."Название" AS "Участок",
       o."Площадь", o."Стоимость_строительства" AS "Стоимость"
FROM "Строительный_объект" o
LEFT JOIN "Договор" d ON d."ID" = o."ID_Договор"
LEFT JOIN "Заказчик" z ON z."ID" = d."ID_Заказчик"
LEFT JOIN "Строительное_управление" su ON su."ID" = d."ID_Строительное_управление"
LEFT JOIN "Строительные_объекты_на_участке" ou ON ou."ID_Строительный_объект" = o."ID"
LEFT JOIN "Участок" u ON u."ID" = ou."ID_Участок"
ORDER BY o."Название" """,
    ),
    ReportTemplate(
        "contracts", "Реестр договоров организации",
        "Договоры с заказчиками, строительными управлениями, сроками и стоимостью.",
        """SELECT d."Номер_договора" AS "Договор", z."Название" AS "Заказчик",
       su."Название" AS "Строительное управление",
       d."Дата_заключения" AS "Заключён", d."Дата_начала" AS "Начало",
       d."Дата_окончания" AS "Окончание", d."Стоимость",
       d."Статус"::text AS "Статус", d."Предмет_договора" AS "Предмет"
FROM "Договор" d
JOIN "Заказчик" z ON z."ID" = d."ID_Заказчик"
JOIN "Строительное_управление" su ON su."ID" = d."ID_Строительное_управление"
ORDER BY d."Номер_договора" """,
    ),
    ReportTemplate(
        "requests", "Реестр заявок на материалы",
        "Заявки на материалы за период с указанием объекта и числа позиций.",
        """SELECT z."ID", o."Название" AS "Объект", z."Дата_заявки",
       COUNT(p."ID_Стройматериалы") AS "Позиций",
       COALESCE(SUM(p."Количество"), 0) AS "Всего единиц"
FROM "Заявка" z
JOIN "Строительный_объект" o ON o."ID" = z."ID_Строительный_объект"
LEFT JOIN "Стройматериалы_для_заявки" p ON p."ID_Заявки" = z."ID"
WHERE z."Дата_заявки" BETWEEN %(date_from)s AND %(date_to)s
  AND (%(object_id)s IS NULL OR o."ID" = %(object_id)s)
GROUP BY z."ID", o."Название", z."Дата_заявки"
ORDER BY z."Дата_заявки" DESC, z."ID" """,
        needs_object=True,
        needs_period=True,
    ),
    ReportTemplate(
        "request_items", "Состав заявок на материалы",
        "Позиции заявок: материал, количество и расчётная сумма по текущей цене из справочника.",
        """SELECT z."ID" AS "Заявка", z."Дата_заявки", o."Название" AS "Объект",
       m."Название" AS "Материал", e."Название" AS "Ед. изм.",
       p."Количество", m."Цена" AS "Текущая цена",
       (p."Количество" * m."Цена")::numeric(18,2) AS "Расчётная сумма"
FROM "Стройматериалы_для_заявки" p
JOIN "Заявка" z ON z."ID" = p."ID_Заявки"
JOIN "Строительный_объект" o ON o."ID" = z."ID_Строительный_объект"
JOIN "Стройматериалы" m ON m."ID" = p."ID_Стройматериалы"
JOIN "Единица_измерения" e ON e."ID" = m."ID_Единица_измерения"
WHERE p."Дата" BETWEEN %(date_from)s AND %(date_to)s
  AND (%(object_id)s IS NULL OR o."ID" = %(object_id)s)
ORDER BY z."Дата_заявки" DESC, m."Название" """,
        needs_object=True,
        needs_period=True,
    ),
    ReportTemplate(
        "supplies", "Ведомость поставок стройматериалов",
        "Поступления материалов за период. Сумма рассчитана по текущей цене из справочника, а не по исторической цене поставки.",
        """SELECT p."ID", po."Название" AS "Поставщик", m."Название" AS "Материал",
       e."Название" AS "Ед. изм.", p."Количество", m."Цена" AS "Текущая цена",
       (p."Количество" * m."Цена")::numeric(18,2) AS "Расчётная сумма", p."Дата"
FROM "Поставки_стройматериалов" p
JOIN "Поставщик" po ON po."ID" = p."ID_Поставщик"
JOIN "Стройматериалы" m ON m."ID" = p."ID_Стройматериалы"
JOIN "Единица_измерения" e ON e."ID" = m."ID_Единица_измерения"
WHERE p."Дата" BETWEEN %(date_from)s AND %(date_to)s
ORDER BY p."Дата" DESC, p."ID" """,
        needs_period=True,
    ),
    ReportTemplate(
        "materials", "Ведомость стройматериалов",
        "Справочник материалов с текущей ценой, суммарными поставками и заявленной потребностью.",
        """SELECT m."Название" AS "Материал", e."Название" AS "Ед. изм.", m."Цена",
       COALESCE((SELECT SUM(p."Количество")
                 FROM "Поставки_стройматериалов" p
                 WHERE p."ID_Стройматериалы" = m."ID"), 0) AS "Поставлено",
       COALESCE((SELECT SUM(z."Количество")
                 FROM "Стройматериалы_для_заявки" z
                 WHERE z."ID_Стройматериалы" = m."ID"), 0) AS "Заявлено"
FROM "Стройматериалы" m
JOIN "Единица_измерения" e ON e."ID" = m."ID_Единица_измерения"
ORDER BY m."Название" """,
    ),
    ReportTemplate(
        "expensive", "Дорогие стройматериалы",
        "Материалы стоимостью от 1000 рублей (представление view_дорогие_стройматериалы).",
        """SELECT "Название" AS "Материал", "Цена"
FROM "view_дорогие_стройматериалы"
ORDER BY "Цена" DESC """,
    ),
    ReportTemplate(
        "brigades", "Состав бригад",
        "Списочный состав бригад, бригадиры, должности и трудовой стаж работников.",
        """SELECT b."Название" AS "Бригада",
       br."Фамилия" || ' ' || br."Имя" || ' ' || br."Отчество" AS "Бригадир",
       r."Фамилия" || ' ' || r."Имя" || ' ' || r."Отчество" AS "Работник",
       d."Название" AS "Должность", r."Трудовой_стаж" AS "Стаж"
FROM "Бригада" b
LEFT JOIN "Работник" br ON br."ID" = b."ID_Бригадир"
JOIN "Работники_в_бригадах" rb ON rb."ID_Бригада" = b."ID"
JOIN "Работник" r ON r."ID" = rb."ID_Работник"
JOIN "Должность" d ON d."ID" = r."ID_Должность"
ORDER BY b."Название", r."Фамилия" """,
    ),
    ReportTemplate(
        "brigade_objects", "Бригады на строительных объектах",
        "Закрепление бригад за объектами с указанием бригадиров.",
        """SELECT o."Название" AS "Объект", b."Название" AS "Бригада",
       br."Фамилия" || ' ' || br."Имя" || ' ' || br."Отчество" AS "Бригадир"
FROM "Бригады_на_объекте" bo
JOIN "Строительный_объект" o ON o."ID" = bo."ID_Строительный_объект"
JOIN "Бригада" b ON b."ID" = bo."ID_Бригада"
LEFT JOIN "Работник" br ON br."ID" = b."ID_Бригадир"
ORDER BY o."Название", b."Название" """,
    ),
    ReportTemplate(
        "equipment", "Техника на строительных объектах",
        "Закрепление строительной техники за объектами и управлениями.",
        """SELECT o."Название" AS "Объект", t."Название" AS "Техника",
       t."Инвентарный_номер" AS "Инв. номер", t."Год_выпуска" AS "Год выпуска",
       su."Название" AS "Строительное управление"
FROM "Строительная_техника_на_объектах" ot
JOIN "Строительный_объект" o ON o."ID" = ot."ID_Строительный_объект"
JOIN "Строительная_техника" t ON t."ID" = ot."ID_Строительная_техника"
JOIN "Строительное_управление" su ON su."ID" = t."ID_Строительное_управление"
ORDER BY o."Название", t."Название" """,
    ),
    ReportTemplate(
        "works", "График работ и допуск бригад",
        "Виды работ за период и бригады, допущенные к их выполнению.",
        """SELECT rab."Название_работы" AS "Вид работ", rab."Дата",
       b."Название" AS "Бригада"
FROM "Работы_бригад" rb
JOIN "Работы" rab ON rab."ID" = rb."ID_Работы"
JOIN "Бригада" b ON b."ID" = rb."ID_Бригада"
WHERE rab."Дата" BETWEEN %(date_from)s AND %(date_to)s
ORDER BY rab."Дата" DESC, rab."Название_работы" """,
        needs_period=True,
    ),
    ReportTemplate(
        "staff", "Кадровый состав организации",
        "Сотрудники с должностями, стажем и принадлежностью к бригадам.",
        """SELECT r."ID", r."Фамилия" || ' ' || r."Имя" || ' ' || r."Отчество" AS "Сотрудник",
       r."Пол"::text AS "Пол", r."Дата_рождения" AS "Дата рождения",
       d."Название" AS "Должность", r."Трудовой_стаж" AS "Стаж",
       b."Название" AS "Бригада"
FROM "Работник" r
JOIN "Должность" d ON d."ID" = r."ID_Должность"
LEFT JOIN "Работники_в_бригадах" rb ON rb."ID_Работник" = r."ID"
LEFT JOIN "Бригада" b ON b."ID" = rb."ID_Бригада"
ORDER BY r."Фамилия", r."Имя" """,
    ),
    ReportTemplate(
        "female_workers", "Список работниц",
        "Женский персонал организации по данным таблицы работников.",
        """SELECT "Фамилия" || ' ' || "Имя" || ' ' || "Отчество" AS "Работница"
FROM "Работник"
WHERE "Пол"::text = 'Женский'
ORDER BY "Фамилия", "Имя" """,
    ),
    ReportTemplate(
        "free", "Свободный SQL-запрос",
        "Произвольный SQL-запрос к базе данных. Используйте для исследования данных "
        "и подготовки нестандартных выборок.",
        """SELECT o."Название" AS "Объект", o."Площадь",
       o."Стоимость_строительства" AS "Стоимость", rod."Название" AS "Род объекта"
FROM "Строительный_объект" o
LEFT JOIN "Род_объекта" rod ON rod."ID" = o."ID_Род_объекта"
ORDER BY o."Название"
LIMIT 50""",
    ),
]


REPORTS_BY_ROLE: dict[str, set[str]] = {
    ROLE_ADMIN: {report.code for report in REPORTS},
    ROLE_DIRECTOR: {report.code for report in REPORTS},
    ROLE_HR: {"staff", "female_workers"},
    ROLE_SU_MANAGER: {
        "objects", "contracts", "requests", "request_items", "supplies", "materials",
        "expensive", "brigades", "brigade_objects", "equipment", "works",
    },
    ROLE_SITE_CHIEF: {
        "objects", "requests", "request_items", "supplies", "materials", "expensive",
        "brigades", "brigade_objects", "equipment", "works",
    },
    ROLE_FOREMAN: {
        "objects", "requests", "request_items", "supplies", "materials", "expensive",
        "brigades", "brigade_objects", "equipment", "works",
    },
    ROLE_BRIGADIER: {"brigades", "brigade_objects", "works"},
    ROLE_READER: {"objects", "materials", "expensive", "brigades", "brigade_objects", "works"},
}


class DocumentsPage(QWidget):
    def __init__(self, database: Database, role: str = ROLE_DIRECTOR,
                 parent: QWidget | None = None,
                 audit: Callable[[str, str, str, str], None] | None = None) -> None:
        super().__init__(parent)
        self.db = database
        self.role = role
        self.audit = audit
        allowed = REPORTS_BY_ROLE.get(role, set())
        if role not in {ROLE_ADMIN, ROLE_DIRECTOR}:
            allowed = allowed - {"free"}
        self.available_reports = [report for report in REPORTS if report.code in allowed]
        self.current: ReportTemplate | None = None
        self.columns: list[str] = []
        self.rows: list[tuple] = []
        self._build_ui()
        if self.available_reports:
            self.list.setCurrentRow(0)
        else:
            self.title.setText("Нет доступных документов")
            self.description.setText("Для этой роли не настроены выходные документы.")

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_title = QLabel("Выходные документы")
        left_title.setObjectName("Section")
        left_layout.addWidget(left_title)
        self.list = QListWidget()
        self.list.setMinimumWidth(260)
        self.list.setMaximumWidth(360)
        for report in self.available_reports:
            item = QListWidgetItem(report.title)
            item.setData(Qt.ItemDataRole.UserRole, report)
            item.setToolTip(report.description)
            self.list.addItem(item)
        self.list.currentItemChanged.connect(self._on_select)
        left_layout.addWidget(self.list, 1)
        layout.addWidget(left)

        splitter = QSplitter(Qt.Orientation.Vertical)

        top = QWidget()
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(0, 0, 0, 0)
        self.title = QLabel("Выберите документ")
        self.title.setObjectName("Section")
        top_layout.addWidget(self.title)
        self.description = QLabel("")
        self.description.setObjectName("Subtitle")
        self.description.setWordWrap(True)
        top_layout.addWidget(self.description)

        controls = QHBoxLayout()
        self.label_object = QLabel("Объект:")
        controls.addWidget(self.label_object)
        self.object_combo = QComboBox()
        self.object_combo.setMinimumWidth(240)
        controls.addWidget(self.object_combo)
        controls.addSpacing(10)
        self.label_from = QLabel("Период с:")
        controls.addWidget(self.label_from)
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("dd.MM.yyyy")
        self.date_from.setDate(QDate(2024, 1, 1))
        controls.addWidget(self.date_from)
        self.label_to = QLabel("по:")
        controls.addWidget(self.label_to)
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("dd.MM.yyyy")
        self.date_to.setDate(QDate.currentDate())
        controls.addWidget(self.date_to)
        controls.addStretch(1)
        self.btn_run = QPushButton("Выполнить")
        self.btn_reset = QPushButton("Сбросить")
        self.btn_reset.setProperty("flat", True)
        controls.addWidget(self.btn_reset)
        controls.addWidget(self.btn_run)
        top_layout.addLayout(controls)

        self.sql_edit = QPlainTextEdit()
        self.sql_edit.setFont(QFont("Consolas", 9))
        self.sql_edit.setMinimumHeight(140)
        self.sql_edit.setMaximumHeight(240)
        self.sql_edit.setTabStopDistance(28)
        top_layout.addWidget(self.sql_edit)

        actions = QHBoxLayout()
        self.status = QLabel("")
        self.status.setObjectName("Subtitle")
        actions.addWidget(self.status)
        actions.addStretch(1)
        self.btn_csv = QPushButton("Экспорт CSV")
        self.btn_excel = QPushButton("Экспорт Excel")
        self.btn_csv.setProperty("flat", True)
        self.btn_excel.setProperty("flat", True)
        actions.addWidget(self.btn_csv)
        actions.addWidget(self.btn_excel)
        top_layout.addLayout(actions)

        self.table = QTableWidget()
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setSortingEnabled(True)

        splitter.addWidget(top)
        splitter.addWidget(self.table)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([300, 400])
        layout.addWidget(splitter, 1)

        self.btn_run.clicked.connect(self.run_query)
        self.btn_reset.clicked.connect(self._reset_sql)
        self.btn_csv.clicked.connect(lambda: self._export("csv"))
        self.btn_excel.clicked.connect(lambda: self._export("xlsx"))
        self._load_objects()

    # ------------------------------------------------------------------
    def _load_objects(self) -> None:
        try:
            objects = self.db.query(
                'SELECT "ID", "Название" FROM "Строительный_объект" ORDER BY "Название"'
            )
        except Exception:
            objects = []
        self.object_combo.clear()
        for row in objects:
            self.object_combo.addItem(row["Название"], row["ID"])

    def _on_select(self, current: QListWidgetItem | None, _previous=None) -> None:
        if current is None:
            return
        report = current.data(Qt.ItemDataRole.UserRole)
        self.current = report
        self.title.setText(report.title)
        self.description.setText(report.description)
        self.sql_edit.setPlainText(report.sql)
        self.object_combo.setVisible(report.needs_object)
        self.label_object.setVisible(report.needs_object)
        self.date_from.setVisible(report.needs_period)
        self.date_to.setVisible(report.needs_period)
        self.label_from.setVisible(report.needs_period)
        self.label_to.setVisible(report.needs_period)
        self.table.clear()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        self.status.setText("")
        self.run_query()

    def _reset_sql(self) -> None:
        if self.current:
            self.sql_edit.setPlainText(self.current.sql)

    def _params(self) -> dict[str, Any]:
        return {
            "object_id": self.object_combo.currentData(),
            "date_from": self.date_from.date().toPyDate(),
            "date_to": self.date_to.date().toPyDate(),
        }

    # ------------------------------------------------------------------
    @staticmethod
    def _check_read_only(sql_text: str) -> None:
        """Свободный SQL-конструктор допускает только чтение данных."""
        body = re.sub(r"^\s*(?:--[^\n]*\n|/\*.*?\*/)\s*", "", sql_text,
                      flags=re.S).strip()
        if not re.match(r"(?is)^(select|with|show|explain)\b", body):
            raise ValueError("Разрешены только запросы SELECT, WITH, SHOW и EXPLAIN.")
        core = body.rstrip().rstrip(";")
        if ";" in core:
            raise ValueError("Разрешён только один SQL-запрос за один раз.")

    def run_query(self) -> None:
        if not self.current:
            return
        if self.current.code == "free" and self.role not in {ROLE_ADMIN, ROLE_DIRECTOR}:
            show_error(
                self, "Доступ запрещён",
                "Свободный SQL доступен только руководителю и администратору.",
            )
            return
        if self.current.needs_period and self.date_from.date() > self.date_to.date():
            show_error(
                self, "Проверка периода",
                "Начало периода не может быть позже его окончания.",
            )
            return
        sql_text = self.sql_edit.toPlainText().strip()
        if not sql_text:
            return
        try:
            self._check_read_only(sql_text)
            if "%(" in sql_text:
                columns, rows = self.db.query_rows_read_only(sql_text, self._params())
            else:
                columns, rows = self.db.query_rows_read_only(sql_text)
        except Exception as exc:  # noqa: BLE001
            self.status.setText("Ошибка выполнения запроса")
            if self.audit:
                try:
                    self.audit("Ошибка SQL-запроса", "Документы", self.current.code, "ERROR")
                except Exception:
                    pass
            show_error(self, "Ошибка SQL-запроса", friendly_db_error(exc))
            return
        self.columns = columns
        self.rows = rows
        self._fill_table()
        self.status.setText(f"Строк в результате: {len(rows)}")
        if self.audit:
            try:
                self.audit("Выполнение документа", "Документы", self.current.code, "OK")
            except Exception:
                pass

    def _fill_table(self) -> None:
        self.table.setSortingEnabled(False)
        self.table.clear()
        self.table.setColumnCount(len(self.columns))
        self.table.setHorizontalHeaderLabels(self.columns)
        self.table.setRowCount(len(self.rows))
        for row_index, row in enumerate(self.rows):
            for col_index, value in enumerate(row):
                item = QTableWidgetItem(format_value(value))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if isinstance(value, (int, float)) or hasattr(value, "as_tuple"):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(row_index, col_index, item)
        self.table.resizeColumnsToContents()
        header = self.table.horizontalHeader()
        for index in range(self.table.columnCount()):
            if header.sectionSize(index) > 260:
                header.resizeSection(index, 260)
        self.table.setSortingEnabled(True)

    def _export(self, fmt: str) -> None:
        if not self.rows:
            show_info(self, "Экспорт", "Нет данных для экспорта. Выполните запрос.")
            return
        extension = ".csv" if fmt == "csv" else ".xlsx"
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт результата",
            (self.current.title if self.current else "report") + extension,
            "CSV (*.csv)" if fmt == "csv" else "Excel (*.xlsx)",
        )
        if not path:
            return
        if not path.lower().endswith(extension):
            path += extension
        try:
            export_rows(path, self.columns, self.rows, fmt)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка экспорта", str(exc))
            return
        show_info(self, "Экспорт завершён", f"Документ сохранён в файл:\n{path}")
