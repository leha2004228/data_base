# -*- coding: utf-8 -*-
"""Ролевая модель приложения."""
from __future__ import annotations

from .metadata import ADMIN_TABLES, DIRECTORY_TABLES, HIDDEN_TABLES, MAIN_TABLES

ROLE_ADMIN = "Администратор"
ROLE_DIRECTOR = "Руководитель организации"
ROLE_HR = "Инспектор по кадрам"
ROLE_SU_MANAGER = "Руководитель СУ"
ROLE_SITE_CHIEF = "Начальник участка"
ROLE_FOREMAN = "Прораб"
ROLE_BRIGADIER = "Бригадир"
ROLE_READER = "Читатель"

ALL_ROLES = [
    ROLE_ADMIN, ROLE_DIRECTOR, ROLE_HR, ROLE_SU_MANAGER,
    ROLE_SITE_CHIEF, ROLE_FOREMAN, ROLE_BRIGADIER, ROLE_READER,
]

ROLE_DESCRIPTIONS = {
    ROLE_ADMIN: "Полный доступ к данным, справочникам и управлению пользователями.",
    ROLE_DIRECTOR: "Просмотр информации по всем объектам, персоналу и отчётности.",
    ROLE_HR: "Ведение кадрового учёта: сотрудники, трудовые книжки, справочники.",
    ROLE_SU_MANAGER: "Работа с объектами, договорами, участками, бригадами и техникой.",
    ROLE_SITE_CHIEF: "Работа с участками, объектами, бригадами и назначениями работ.",
    ROLE_FOREMAN: "Работа с заявками на материалы и назначениями ресурсов.",
    ROLE_BRIGADIER: "Просмотр состава бригад, объектов и графика работ.",
    ROLE_READER: "Только просмотр данных и отчётов.",
}

_HR_EDIT = set(DIRECTORY_TABLES) | {
    "Работник", "Трудовая_книжка",
}

_SU_EDIT = {
    "Строительное_управление", "Участок", "Строительный_объект", "Договор",
    "Бригада", "Строительная_техника",
    "Работы_бригад", "Бригады_на_объекте", "Строительные_объекты_на_участке",
    "Участки_у_строительного_управлени",
}

_SITE_EDIT = {
    "Участок", "Строительный_объект", "Бригада",
    "Работы_бригад", "Бригады_на_объекте", "Строительные_объекты_на_участке",
    "Участки_у_строительного_управлени",
}

_FOREMAN_EDIT = {
    "Заявка", "Стройматериалы_для_заявки",
    "Строительная_техника_на_объектах",
}

ALL_TABLES = set(DIRECTORY_TABLES) | set(MAIN_TABLES)

_HR_READ = set(DIRECTORY_TABLES) | {"Работник", "Трудовая_книжка"}
_SU_READ = ALL_TABLES
_SITE_READ = set(DIRECTORY_TABLES) | {
    "Участок", "Строительный_объект", "Договор", "Заказчик", "Поставщик",
    "Стройматериалы", "Поставки_стройматериалов", "Заявка",
    "Стройматериалы_для_заявки", "Бригада", "Работник",
    "Работники_в_бригадах", "Строительная_техника",
    "Строительная_техника_на_объектах", "Работы", "Работы_бригад",
    "Бригады_на_объекте", "Строительные_объекты_на_участке",
    "Участки_у_строительного_управлени",
}
_FOREMAN_READ = set(DIRECTORY_TABLES) | {
    "Строительный_объект", "Договор", "Заказчик", "Поставщик",
    "Стройматериалы", "Поставки_стройматериалов", "Заявка",
    "Стройматериалы_для_заявки", "Бригада", "Работник",
    "Работники_в_бригадах", "Строительная_техника",
    "Строительная_техника_на_объектах", "Работы", "Работы_бригад",
    "Бригады_на_объекте", "Строительные_объекты_на_участке",
}
_BRIGADIER_READ = {
    "Строительный_объект", "Бригада", "Работник", "Работники_в_бригадах",
    "Работы", "Работы_бригад", "Бригады_на_объекте",
    "Строительная_техника_на_объектах",
}

READ_TABLES_BY_ROLE = {
    ROLE_ADMIN: ALL_TABLES,
    ROLE_DIRECTOR: ALL_TABLES,
    ROLE_HR: _HR_READ,
    ROLE_SU_MANAGER: _SU_READ,
    ROLE_SITE_CHIEF: _SITE_READ,
    ROLE_FOREMAN: _FOREMAN_READ,
    ROLE_BRIGADIER: _BRIGADIER_READ,
    ROLE_READER: ALL_TABLES,
}

CRUD_BY_ROLE = {
    ROLE_ADMIN: {"create": ALL_TABLES, "update": ALL_TABLES, "delete": ALL_TABLES},
    ROLE_DIRECTOR: {"create": set(), "update": set(), "delete": set()},
    # Кадровые сведения об уволенных сохраняются; удаление карточек здесь запрещено.
    ROLE_HR: {"create": _HR_EDIT, "update": _HR_EDIT, "delete": set()},
    ROLE_SU_MANAGER: {"create": _SU_EDIT, "update": _SU_EDIT, "delete": _SU_EDIT},
    ROLE_SITE_CHIEF: {"create": _SITE_EDIT, "update": _SITE_EDIT, "delete": _SITE_EDIT},
    # В дампе БД для роли прораба отозван DELETE на заявках и позициях заявок.
    ROLE_FOREMAN: {"create": _FOREMAN_EDIT, "update": _FOREMAN_EDIT, "delete": set()},
    ROLE_BRIGADIER: {"create": set(), "update": set(), "delete": set()},
    ROLE_READER: {"create": set(), "update": set(), "delete": set()},
}

ADMIN_ONLY_TABLES = set(ADMIN_TABLES)


def can(role: str, table: str, operation: str) -> bool:
    """operation: read | create | update | delete."""
    if table in HIDDEN_TABLES:
        return False
    if operation == "read":
        return can_view_table(role, table)
    if table in ADMIN_ONLY_TABLES:
        return role == ROLE_ADMIN
    if operation in ("create", "update", "delete"):
        return table in CRUD_BY_ROLE.get(role, {}).get(operation, set())
    return False


def can_view_table(role: str, table: str) -> bool:
    if table in HIDDEN_TABLES:
        return False
    if table in ADMIN_ONLY_TABLES:
        return role == ROLE_ADMIN
    return table in READ_TABLES_BY_ROLE.get(role, set())


def can_manage_users(role: str) -> bool:
    return role == ROLE_ADMIN


def can_view_analytics(role: str) -> bool:
    # Current dashboard queries aggregate organization-wide data. Until
    # per-unit scope assignments are supplied, only organization-level
    # administrators can open them.
    return role in {ROLE_ADMIN, ROLE_DIRECTOR}


def role_description(role: str) -> str:
    return ROLE_DESCRIPTIONS.get(role, "")
