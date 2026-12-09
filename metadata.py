# -*- coding: utf-8 -*-
"""Метаданные таблиц: заголовки, поля, связи, SQL для CRUD."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .config import DB_CONFIG
from .db import Database

# ----------------------------------------------------------------------
# Группы меню
# ----------------------------------------------------------------------
DIRECTORY_TABLES = [
    "Регион", "Город", "Улица", "Единица_измерения", "Банк",
    "Структурное_подразделение", "Место_работы", "Профессия",
    "Специальность", "Классификация", "Род_объекта", "Должность", "Работы",
]

MAIN_TABLES = [
    "Строительное_управление", "Участок", "Строительный_объект", "Договор",
    "Заказчик", "Поставщик", "Стройматериалы", "Поставки_стройматериалов",
    "Заявка", "Стройматериалы_для_заявки", "Бригада", "Работник",
    "Работники_в_бригадах", "Трудовая_книжка", "Строительная_техника",
    "Строительная_техника_на_объектах", "Работы_бригад",
    "Бригады_на_объекте", "Строительные_объекты_на_участке",
    "Участки_у_строительного_управлени",
]

ADMIN_TABLES: list[str] = []
HIDDEN_TABLES: set[str] = set()

TABLE_TITLES = {
    "Регион": "Регионы",
    "Город": "Города",
    "Улица": "Улицы",
    "Единица_измерения": "Единицы измерения",
    "Банк": "Банки",
    "Структурное_подразделение": "Структурные подразделения",
    "Место_работы": "Места работы",
    "Профессия": "Профессии",
    "Специальность": "Специальности",
    "Классификация": "Классификации",
    "Род_объекта": "Роды объектов",
    "Должность": "Должности",
    "Работы": "Виды работ",
    "Строительное_управление": "Строительные управления",
    "Участок": "Участки",
    "Строительный_объект": "Строительные объекты",
    "Договор": "Договоры",
    "Заказчик": "Заказчики",
    "Поставщик": "Поставщики",
    "Стройматериалы": "Стройматериалы",
    "Поставки_стройматериалов": "Поставки материалов",
    "Заявка": "Заявки",
    "Стройматериалы_для_заявки": "Позиции заявок",
    "Бригада": "Бригады",
    "Работник": "Сотрудники",
    "Работники_в_бригадах": "Состав бригад",
    "Трудовая_книжка": "Трудовые книжки",
    "Строительная_техника": "Строительная техника",
    "Строительная_техника_на_объектах": "Техника на объектах",
    "Работы_бригад": "Допуски бригад к работам",
    "Бригады_на_объекте": "Бригады на объектах",
    "Строительные_объекты_на_участке": "Объекты на участках",
    "Участки_у_строительного_управлени": "Участки в составе СУ",
}

COLUMN_LABELS = {
    "ID": "ID",
    "ID_Строительный_объект": "Объект",
    "ID_Строительное_управление": "Строительное управление",
    "ID_Участок": "Участок",
    "ID_Бригада": "Бригада",
    "ID_Работы": "Вид работ",
    "ID_Стройматериалы": "Материал",
    "ID_Поставщик": "Поставщик",
    "ID_Единица_измерения": "Ед. измерения",
    "ID_Должность": "Должность",
    "ID_Регион": "Регион",
    "ID_Город": "Город",
    "ID_Улица": "Улица",
    "ID_Банк": "Банк",
    "ID_Работник": "Сотрудник",
    "ID_Бригадир": "Бригадир",
    "ID_Заказчик": "Заказчик",
    "ID_Договор": "Договор",
    "ID_Род_объекта": "Род объекта",
    "ID_Строительная_техника": "Техника",
    "ID_Заявки": "Заявка",
    "ID_Стройматериала": "Материал",
    "Пароль_хеш": "Пароль (хеш)",
    "Код_ОК_028-2012": "Код ОК 028-2012",
    "Код_ОКПДТР_2025": "Код ОКПДТР 2025",
    "Название_работы": "Название работы",
    "Причина_прекращения_трудового_договора": "Причина прекращения договора",
    "Дата_ввода_в_эксплуатацию": "Дата ввода в эксплуатацию",
}

HIDDEN_COLUMNS: dict[str, set[str]] = {}

READONLY_TABLES: set[str] = set()


def humanize(name: str) -> str:
    text = name.replace("_", " ").strip()
    text = re.sub(r"^ID\s+", "", text)
    text = re.sub(r"\s+", " ", text)
    if not text:
        return name
    return text[0].upper() + text[1:]


@dataclass
class ColumnMeta:
    name: str
    label: str
    data_type: str
    kind: str                    # serial | int | decimal | text | date | datetime | bool | enum | fk
    nullable: bool
    default: Any
    max_length: int | None
    enum_values: list[str] = field(default_factory=list)
    fk_table: str | None = None
    fk_column: str | None = None
    is_pk: bool = False
    readonly: bool = False
    hidden: bool = False
    ordinal: int = 0

    @property
    def required(self) -> bool:
        return (not self.nullable) and (not self.readonly) and (self.default is None or self.kind == "serial")


@dataclass
class TableMeta:
    name: str
    title: str
    group: str
    columns: list[ColumnMeta]
    pk_columns: list[str]
    select_sql: str
    order_by: str

    @property
    def visible_columns(self) -> list[ColumnMeta]:
        return [c for c in self.columns if not c.hidden]

    @property
    def editable_columns(self) -> list[ColumnMeta]:
        return [c for c in self.columns if not c.hidden and not c.readonly]

    @property
    def can_edit(self) -> bool:
        return bool(self.editable_columns) and self.name not in READONLY_TABLES

    @property
    def can_delete(self) -> bool:
        return bool(self.pk_columns) and self.name not in READONLY_TABLES

    def row_key(self, row: dict[str, Any]) -> tuple[Any, ...]:
        return tuple(row.get(pk) for pk in self.pk_columns)


def _parse_default(value: Any) -> Any:
    if value is None:
        return None
    text = str(value)
    if "nextval(" in text:
        return "AUTO"
    if "CURRENT_DATE" in text or "now()" in text:
        return "NOW"
    if text.startswith("true"):
        return True
    if text.startswith("false"):
        return False
    if text.startswith("'") and text.endswith("'::character varying"):
        return text[1:text.rfind("'")]
    if text.startswith("'") and text.endswith("'"):
        return text[1:-1]
    if text.startswith("'") and "::" in text:
        return text[1:text.index("'", 1)]
    try:
        return float(text) if "." in text else int(text)
    except ValueError:
        return None


def build_metadata(database: Database) -> dict[str, TableMeta]:
    """Строит описание всех таблиц по данным information_schema."""
    result: dict[str, TableMeta] = {}
    for table, title in TABLE_TITLES.items():
        if not database.table_exists(table):
            continue
        raw_columns = database.columns(table)
        pk_set = set(database.primary_key(table))
        fks = database.foreign_keys(table)
        hidden = HIDDEN_COLUMNS.get(table, set())
        columns: list[ColumnMeta] = []
        for raw in raw_columns:
            name = raw["column_name"]
            data_type = raw["data_type"]
            default = _parse_default(raw["column_default"])
            is_pk = name in pk_set
            kind = "text"
            enum_values: list[str] = []
            fk_table = fk_column = None
            if name in fks:
                kind = "fk"
                fk_table, fk_column = fks[name]
            elif data_type == "USER-DEFINED":
                kind = "enum"
                enum_values = database.enum_values(raw["udt_name"])
            elif data_type in ("integer", "bigint", "smallint"):
                kind = "int"
            elif data_type in ("numeric", "real", "double precision"):
                kind = "decimal"
            elif data_type == "date":
                kind = "date"
            elif data_type.startswith("timestamp"):
                kind = "datetime"
            elif data_type == "boolean":
                kind = "bool"
            elif data_type in ("character varying", "character", "text"):
                kind = "text"
            readonly = bool(is_pk and default == "AUTO")
            if table in READONLY_TABLES:
                readonly = True
            columns.append(ColumnMeta(
                name=name,
                label=COLUMN_LABELS.get(name, humanize(name)),
                data_type=data_type,
                kind=kind,
                nullable=(raw["is_nullable"] == "YES"),
                default=default,
                max_length=raw.get("character_maximum_length"),
                enum_values=enum_values,
                fk_table=fk_table,
                fk_column=fk_column,
                is_pk=is_pk,
                readonly=readonly,
                hidden=(name in hidden),
                ordinal=raw["ordinal_position"],
            ))

        # SELECT с подстановкой читаемых значений внешних ключей
        select_parts = ["t.*"]
        joins: list[str] = []
        for index, col in enumerate([c for c in columns if c.kind == "fk"]):
            alias = f"fk{index}"
            expr = database.display_expression(col.fk_table, alias)
            select_parts.append(f'{expr} AS "__fk_{col.name}"')
            joins.append(
                f'LEFT JOIN "{col.fk_table}" {alias} '
                f'ON {alias}."{col.fk_column}" = t."{col.name}"'
            )
        pk_columns = [c.name for c in columns if c.is_pk]
        order_parts = [f't."{c}"' for c in pk_columns] or ["1"]
        select_sql = (
            f'SELECT {", ".join(select_parts)} FROM "{table}" t '
            f'{" ".join(joins)} ORDER BY {", ".join(order_parts)}'
        )
        group = ("directories" if table in DIRECTORY_TABLES else
                 "admin" if table in ADMIN_TABLES else "main")
        result[table] = TableMeta(
            name=table, title=title, group=group, columns=columns,
            pk_columns=pk_columns, select_sql=select_sql,
            order_by=", ".join(order_parts),
        )
    return result
