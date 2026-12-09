# -*- coding: utf-8 -*-
"""Конфигурация приложения."""
from __future__ import annotations

import configparser
import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR

# Keep writable state out of the source tree. The PostgreSQL password is never
# supplied by a source-code fallback; it can come from the user's config file,
# the environment, or libpq's password file.
_user_data_root = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
APP_DATA_DIR = (
    Path(_user_data_root) / "NgtuConstruction" if _user_data_root
    else APP_DIR / "app_data"
)
CONFIG_PATH = Path(os.environ.get("CONSTRUCTION_CONFIG_PATH", APP_DATA_DIR / "config.ini"))

_parser = configparser.ConfigParser()
_parser.read(CONFIG_PATH, encoding="utf-8")

DB_CONFIG = {
    "host": _parser.get("db", "host", fallback="localhost"),
    "port": _parser.getint("db", "port", fallback=5432),
    "dbname": _parser.get("db", "dbname", fallback="construction department"),
    "user": _parser.get("db", "user", fallback="construction_app"),
}
_db_password = os.environ.get("CONSTRUCTION_DB_PASSWORD") or _parser.get(
    "db", "password", fallback=""
)
if _db_password:
    DB_CONFIG["password"] = _db_password

APP_NAME = _parser.get("app", "name", fallback="ИС «Строительная организация»")
APP_VERSION = _parser.get("app", "version", fallback="1.0.0")
ORGANIZATION = _parser.get("app", "organization", fallback="НГТУ, кафедра АСУ")
STUDENT = _parser.get("app", "student", fallback="Марков Алексей Андреевич")
GROUP = _parser.get("app", "group", fallback="АВТ-413")
TEACHER = _parser.get("app", "teacher", fallback="ассистент каф. АСУ Антонянц Егор Николаевич")
YEAR = _parser.get("app", "year", fallback="2026")

SCREENSHOTS_DIR = APP_DATA_DIR / "screenshots"
DOCS_DIR = ROOT / "docs"
REPORT_DIR = APP_DATA_DIR / "report"
