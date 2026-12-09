# -*- coding: utf-8 -*-
"""Аутентификация, авторизация и журналирование действий.

Учётные записи, настройки интерфейса и журнал действий хранятся в локальных
файлах каталога ``app_data`` (JSON и JSONL).  Таблицы ``Пользователь``,
``Настройки_пользователя`` и ``Журнал_действий`` в базе данных не создаются:
схема БД соответствует лабораторным работам ЛР3–ЛР5.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import os
import tempfile

import bcrypt

from .config import APP_DATA_DIR
from .db import Database
from .permissions import ALL_ROLES, ROLE_ADMIN, ROLE_READER

DATA_DIR = APP_DATA_DIR
USERS_PATH = DATA_DIR / "users.json"
AUDIT_PATH = DATA_DIR / "audit.jsonl"


class AuthError(RuntimeError):
    pass


@dataclass
class User:
    id: int
    login: str
    role: str
    worker_id: int | None
    full_name: str
    active: bool = True
    theme: str = "light"
    font_scale: int = 100
    language: str = "ru"
    last_login: object | None = None
    extra: dict = field(default_factory=dict)

    @property
    def display_name(self) -> str:
        return self.full_name or self.login


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


class AuthService:
    """Работа с локальным хранилищем учётных записей и журналом."""

    def __init__(self, database: Database | None = None) -> None:
        self.db = database
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._users: list[dict] = []
        self._load()

    # ------------------------------------------------------------------
    #  Хранилище
    # ------------------------------------------------------------------
    def _load(self) -> None:
        if not USERS_PATH.exists():
            self._users = []
            self._save()
            return
        try:
            payload = json.loads(USERS_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise AuthError(f"Не удалось прочитать файл пользователей: {exc}") from exc
        self._users = list(payload.get("users", []))
        self._normalise()

    def _normalise(self) -> None:
        changed = False
        normalised: list[dict] = []
        for user in self._users:
            if not isinstance(user, dict):
                changed = True
                continue
            user.setdefault("id", 0)
            user.setdefault("login", "")
            user.setdefault("password_hash", "")
            if user.get("role") not in ALL_ROLES:
                user["role"] = ROLE_READER
                changed = True
            user.setdefault("worker_id", None)
            user.setdefault("full_name", "")
            user.setdefault("active", True)
            user.setdefault("created_at", _now())
            user.setdefault("last_login", None)
            settings = user.setdefault("settings", {})
            settings.setdefault("theme", "light")
            settings.setdefault("font_scale", 100)
            settings.setdefault("language", "ru")
            if not isinstance(settings.get("font_scale"), int):
                settings["font_scale"] = 100
                changed = True
            normalised.append(user)
        if len(normalised) != len(self._users):
            changed = True
        self._users = normalised
        if changed:
            self._save()

    def _save(self) -> None:
        payload = {"users": self._users}
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix="users-", suffix=".tmp", dir=DATA_DIR)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            os.replace(temp_name, USERS_PATH)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def _find(self, user_id: int) -> dict | None:
        for user in self._users:
            if int(user.get("id", 0)) == int(user_id):
                return user
        return None

    def _find_login(self, login: str) -> dict | None:
        login_lower = (login or "").strip().lower()
        for user in self._users:
            if str(user.get("login", "")).lower() == login_lower:
                return user
        return None

    def _next_id(self) -> int:
        return max((int(u.get("id", 0)) for u in self._users), default=0) + 1

    def _active_admin_count(self, excluding_id: int | None = None) -> int:
        return sum(
            1 for user in self._users
            if user.get("role") == ROLE_ADMIN
            and bool(user.get("active", True))
            and int(user.get("id", 0)) != excluding_id
        )

    def _make_user(self, record: dict) -> User:
        settings = record.get("settings") or {}
        full_name = record.get("full_name") or ""
        if not full_name and record.get("worker_id") and self.db is not None:
            try:
                row = self.db.query_one(
                    '''SELECT "Фамилия" || ' ' || "Имя" || ' ' || "Отчество" AS fio
                       FROM "Работник" WHERE "ID" = %s''',
                    (record["worker_id"],),
                )
                if row:
                    full_name = row["fio"]
            except Exception:  # noqa: BLE001
                full_name = ""
        return User(
            id=int(record.get("id", 0)),
            login=record.get("login", ""),
            role=record.get("role", "Читатель"),
            worker_id=record.get("worker_id"),
            full_name=full_name or record.get("login", ""),
            active=bool(record.get("active", True)),
            theme=settings.get("theme", "light"),
            font_scale=int(settings.get("font_scale", 100) or 100),
            language=settings.get("language", "ru"),
            last_login=record.get("last_login"),
        )

    # ------------------------------------------------------------------
    #  Вход и пароли
    # ------------------------------------------------------------------
    def login(self, login: str, password: str) -> User:
        login = (login or "").strip()
        if not login or not password:
            self.log_action(None, "Неудачная попытка входа", "Пользователь", "пустые поля", "ERROR")
            raise AuthError("Введите логин и пароль.")
        record = self._find_login(login)
        if record is None:
            self.log_action(None, "Неудачный вход", "Пользователь", login, "ERROR")
            raise AuthError("Неверный логин или пароль.")
        if not record.get("active", True):
            self.log_action(record.get("id"), "Вход в заблокированную учётную запись",
                            "Пользователь", login, "ERROR")
            raise AuthError("Учётная запись заблокирована. Обратитесь к администратору.")
        if not verify_password(password, record.get("password_hash", "")):
            self.log_action(record.get("id"), "Неудачный вход", "Пользователь", login, "ERROR")
            raise AuthError("Неверный логин или пароль.")
        record["last_login"] = _now()
        self._save()
        self.log_action(record.get("id"), "Вход в систему", "Пользователь", login, "OK")
        return self._make_user(record)

    @staticmethod
    def validate_password(password: str) -> str | None:
        if len(password) < 8:
            return "Пароль должен содержать не менее 8 символов."
        if len(password.encode("utf-8")) > 72:
            return "Пароль не должен превышать 72 байта в кодировке UTF-8."
        if not re.search(r"[A-Za-zА-Яа-яЁё]", password):
            return "Пароль должен содержать хотя бы одну букву."
        if not re.search(r"\d", password):
            return "Пароль должен содержать хотя бы одну цифру."
        if password.lower() in {"password", "qwerty123", "12345678"}:
            return "Пароль слишком простой. Выберите другой."
        return None

    def change_password(self, user_id: int, old_password: str, new_password: str) -> None:
        try:
            record = self._find(user_id)
            if record is None:
                raise AuthError("Пользователь не найден.")
            if not verify_password(old_password, record.get("password_hash", "")):
                raise AuthError("Текущий пароль указан неверно.")
            error = self.validate_password(new_password)
            if error:
                raise AuthError(error)
            if old_password == new_password:
                raise AuthError("Новый пароль должен отличаться от текущего.")
            record["password_hash"] = hash_password(new_password)
            self._save()
        except Exception:
            self.log_action(user_id, "Ошибка смены пароля", "Пользователь", str(user_id), "ERROR")
            raise
        self.log_action(user_id, "Смена пароля", "Пользователь", str(user_id), "OK")

    def reset_password(self, user_id: int, new_password: str) -> None:
        error = self.validate_password(new_password)
        if error:
            raise AuthError(error)
        record = self._find(user_id)
        if record is None:
            raise AuthError("Пользователь не найден.")
        record["password_hash"] = hash_password(new_password)
        self._save()

    # ------------------------------------------------------------------
    #  Управление пользователями
    # ------------------------------------------------------------------
    def list_users(self) -> list[dict]:
        result = []
        for record in sorted(self._users, key=lambda u: int(u.get("id", 0))):
            settings = record.get("settings") or {}
            result.append({
                "ID": int(record.get("id", 0)),
                "Логин": record.get("login", ""),
                "ФИО": record.get("full_name", ""),
                "Роль": record.get("role", "Читатель"),
                "Активен": bool(record.get("active", True)),
                "Последний_вход": record.get("last_login"),
                "ID_Работник": record.get("worker_id"),
                "Тема": settings.get("theme", "light"),
                "Масштаб_шрифта": settings.get("font_scale", 100),
                "Язык": settings.get("language", "ru"),
            })
        return result

    def count_users(self) -> int:
        return len(self._users)

    def create_user(self, login: str, password: str, role: str,
                    worker_id: int | None = None, full_name: str | None = None,
                    active: bool = True) -> int:
        login = (login or "").strip()
        if not login:
            raise AuthError("Укажите логин.")
        if len(login) < 3:
            raise AuthError("Логин должен содержать не менее 3 символов.")
        if self._find_login(login) is not None:
            raise AuthError("Пользователь с таким логином уже существует.")
        if role not in ALL_ROLES:
            raise AuthError("Выбрана неизвестная роль пользователя.")
        error = self.validate_password(password)
        if error:
            raise AuthError(error)
        user_id = self._next_id()
        self._users.append({
            "id": user_id,
            "login": login,
            "password_hash": hash_password(password),
            "role": role,
            "worker_id": worker_id,
            "full_name": full_name or "",
            "active": active,
            "created_at": _now(),
            "last_login": None,
            "settings": {"theme": "light", "font_scale": 100, "language": "ru"},
        })
        self._save()
        return user_id

    def update_user(self, user_id: int, role: str, worker_id: int | None,
                    full_name: str | None, active: bool) -> None:
        record = self._find(user_id)
        if record is None:
            raise AuthError("Пользователь не найден.")
        if role not in ALL_ROLES:
            raise AuthError("Выбрана неизвестная роль пользователя.")
        if (record.get("role") == ROLE_ADMIN and record.get("active", True)
                and (role != ROLE_ADMIN or not active)
                and self._active_admin_count(excluding_id=user_id) == 0):
            raise AuthError("Нельзя отключить или понизить последнего активного администратора.")
        record["role"] = role
        record["worker_id"] = worker_id
        record["full_name"] = full_name or ""
        record["active"] = active
        self._save()

    def delete_user(self, user_id: int) -> None:
        record = self._find(user_id)
        if record is None:
            raise AuthError("Пользователь не найден.")
        if (record.get("role") == ROLE_ADMIN and record.get("active", True)
                and self._active_admin_count(excluding_id=user_id) == 0):
            raise AuthError("Нельзя удалить последнего активного администратора.")
        self._users.remove(record)
        self._save()

    # ------------------------------------------------------------------
    #  Настройки профиля
    # ------------------------------------------------------------------
    def get_settings(self, user_id: int) -> dict:
        record = self._find(user_id)
        settings = (record or {}).get("settings") or {}
        return {
            "Тема": settings.get("theme", "light"),
            "Масштаб_шрифта": settings.get("font_scale", 100),
            "Язык": settings.get("language", "ru"),
        }

    def save_settings(self, user_id: int, theme: str, font_scale: int,
                      language: str = "ru") -> None:
        record = self._find(user_id)
        if record is None:
            raise AuthError("Пользователь не найден.")
        record["settings"] = {
            "theme": theme,
            "font_scale": int(font_scale),
            "language": language,
        }
        self._save()
        self.log_action(user_id, "Изменение настроек", "app_data/users.json",
                        str(user_id), "OK")

    # ------------------------------------------------------------------
    #  Журнал действий
    # ------------------------------------------------------------------
    def log_action(self, user_id: int | None, action: str, obj: str | None = None,
                   record_id: str | None = None, result: str = "OK") -> None:
        item = {
            "at": _now(),
            "user_id": user_id,
            "action": action,
            "object": obj,
            "record": record_id,
            "result": result,
        }
        try:
            with AUDIT_PATH.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(item, ensure_ascii=False) + "\n")
        except OSError:
            # Журналирование не должно блокировать работу приложения.
            pass

    def read_audit(self, limit: int = 500) -> list[dict]:
        if not AUDIT_PATH.exists():
            return []
        lines = AUDIT_PATH.read_text(encoding="utf-8").splitlines()
        items: list[dict] = []
        for line in lines[-limit:]:
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        items.reverse()
        return items
