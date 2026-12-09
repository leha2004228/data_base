# -*- coding: utf-8 -*-
"""Слой доступа к PostgreSQL."""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Iterable, Sequence

import psycopg2
from psycopg2 import sql
from psycopg2.extras import RealDictCursor

from .config import CONFIG_PATH, DB_CONFIG

log = logging.getLogger(__name__)


class DatabaseError(RuntimeError):
    pass


class Database:
    """Тонкая обёртка над psycopg2 с кэшем метаданных."""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config = dict(config or DB_CONFIG)
        self.conn: psycopg2.extensions.connection | None = None
        self._columns_cache: dict[str, list[dict[str, Any]]] = {}
        self._pk_cache: dict[str, list[str]] = {}
        self._fk_cache: dict[str, dict[str, tuple[str, str]]] = {}
        self._enum_cache: dict[str, list[str]] = {}

    # ------------------------------------------------------------------
    def connect(self) -> None:
        if self.conn is not None and not self.conn.closed:
            return
        try:
            self.conn = psycopg2.connect(**self.config)
            self.conn.set_client_encoding("UTF8")
            self.conn.autocommit = False
            log.info("Подключение к БД %s установлено", self.config["dbname"])
        except psycopg2.Error as exc:
            self.conn = None
            raise DatabaseError(
                f"Не удалось подключиться к базе данных «{self.config['dbname']}».\n"
                f"Проверьте, что сервер PostgreSQL запущен и параметры подключения указаны в:\n"
                f"{CONFIG_PATH}\n"
                "Пароль задаётся в этом файле, через переменную CONSTRUCTION_DB_PASSWORD "
                "или в password-файле libpq."
            ) from exc

    def close(self) -> None:
        if self.conn is not None and not self.conn.closed:
            self.conn.close()
        self.conn = None

    def ensure_connection(self) -> None:
        if self.conn is None or self.conn.closed:
            self.connect()
        else:
            try:
                with self.conn.cursor() as cur:
                    cur.execute("SELECT 1")
                self.conn.rollback()
            except psycopg2.Error:
                self.close()
                self.connect()

    @contextmanager
    def cursor(self, dict_rows: bool = False):
        self.ensure_connection()
        assert self.conn is not None
        factory = RealDictCursor if dict_rows else None
        cur = self.conn.cursor(cursor_factory=factory)
        try:
            yield cur
        finally:
            cur.close()

    # ------------------------------------------------------------------
    def query(self, sql_text: str, params: Sequence[Any] | dict[str, Any] | None = None) -> list[dict[str, Any]]:
        with self.cursor(dict_rows=True) as cur:
            try:
                cur.execute(sql_text, params)
                return [dict(row) for row in cur.fetchall()]
            except Exception:
                if self.conn is not None:
                    self.conn.rollback()
                raise

    def query_one(self, sql_text: str, params: Sequence[Any] | dict[str, Any] | None = None) -> dict[str, Any] | None:
        rows = self.query(sql_text, params)
        return rows[0] if rows else None

    def query_rows(self, sql_text: str, params: Sequence[Any] | dict[str, Any] | None = None) -> tuple[list[str], list[tuple]]:
        with self.cursor(dict_rows=False) as cur:
            try:
                cur.execute(sql_text, params)
                columns = [desc[0] for desc in cur.description or []]
                return columns, cur.fetchall()
            except Exception:
                if self.conn is not None:
                    self.conn.rollback()
                raise

    def query_rows_read_only(
        self,
        sql_text: str,
        params: Sequence[Any] | dict[str, Any] | None = None,
    ) -> tuple[list[str], list[tuple]]:
        """Выполняет запрос в транзакции только для чтения.

        Используется свободным SQL-конструктором: даже если пользователь
        попытается выполнить изменяющий запрос, СУБД отклонит его.
        """
        self.ensure_connection()
        assert self.conn is not None
        try:
            # SET TRANSACTION READ ONLY допустим только первым оператором
            # транзакции, поэтому незавершённую транзакцию откатываем.
            self.conn.rollback()
        except Exception:
            pass
        with self.cursor(dict_rows=False) as cur:
            try:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute(sql_text, params)
                columns = [desc[0] for desc in cur.description or []]
                rows = cur.fetchall()
                self.conn.rollback()
                return columns, rows
            except Exception:
                if self.conn is not None:
                    self.conn.rollback()
                raise

    def scalar(self, sql_text: str, params: Sequence[Any] | dict[str, Any] | None = None) -> Any:
        with self.cursor(dict_rows=False) as cur:
            try:
                cur.execute(sql_text, params)
                row = cur.fetchone()
                return row[0] if row else None
            except Exception:
                if self.conn is not None:
                    self.conn.rollback()
                raise

    def execute(self, sql_text: str, params: Sequence[Any] | dict[str, Any] | None = None) -> int:
        self.ensure_connection()
        assert self.conn is not None
        try:
            with self.conn.cursor() as cur:
                cur.execute(sql_text, params)
                count = cur.rowcount
            self.conn.commit()
            return count
        except Exception:
            self.conn.rollback()
            raise

    def execute_returning(self, sql_text: str, params: Sequence[Any] | dict[str, Any] | None = None) -> Any:
        self.ensure_connection()
        assert self.conn is not None
        try:
            with self.conn.cursor() as cur:
                cur.execute(sql_text, params)
                row = cur.fetchone()
            self.conn.commit()
            return row[0] if row else None
        except Exception:
            self.conn.rollback()
            raise

    def execute_many(self, sql_text: str, rows: Iterable[Sequence[Any]]) -> int:
        self.ensure_connection()
        assert self.conn is not None
        try:
            with self.conn.cursor() as cur:
                cur.executemany(sql_text, list(rows))
                count = cur.rowcount
            self.conn.commit()
            return count
        except Exception:
            self.conn.rollback()
            raise

    # ------------------------------------------------------------------
    # Метаданные
    # ------------------------------------------------------------------
    def tables(self) -> list[str]:
        rows = self.query(
            """SELECT table_name
               FROM information_schema.tables
               WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
               ORDER BY table_name"""
        )
        return [r["table_name"] for r in rows]

    def columns(self, table: str) -> list[dict[str, Any]]:
        if table in self._columns_cache:
            return self._columns_cache[table]
        rows = self.query(
            """SELECT column_name, data_type, udt_name, is_nullable,
                      column_default, character_maximum_length, ordinal_position
               FROM information_schema.columns
               WHERE table_schema = 'public' AND table_name = %s
               ORDER BY ordinal_position""",
            (table,),
        )
        self._columns_cache[table] = rows
        return rows

    def primary_key(self, table: str) -> list[str]:
        if table in self._pk_cache:
            return self._pk_cache[table]
        rows = self.query(
            """SELECT a.attname AS column_name
               FROM pg_index i
               JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
               WHERE i.indrelid = %s::regclass AND i.indisprimary
               ORDER BY array_position(i.indkey, a.attnum)""",
            (f'"{table}"',),
        )
        result = [r["column_name"] for r in rows]
        self._pk_cache[table] = result
        return result

    def foreign_keys(self, table: str) -> dict[str, tuple[str, str]]:
        if table in self._fk_cache:
            return self._fk_cache[table]
        rows = self.query(
            """SELECT a.attname AS column_name,
                      ref_cl.relname AS foreign_table,
                      ref_a.attname AS foreign_column
               FROM pg_constraint c
               JOIN pg_class cl ON cl.oid = c.conrelid
               JOIN pg_namespace ns ON ns.oid = cl.relnamespace
               JOIN pg_class ref_cl ON ref_cl.oid = c.confrelid
               JOIN LATERAL unnest(c.conkey, c.confkey)
                    WITH ORDINALITY AS k(attnum, fattnum, ord) ON true
               JOIN pg_attribute a
                    ON a.attrelid = c.conrelid AND a.attnum = k.attnum
               JOIN pg_attribute ref_a
                    ON ref_a.attrelid = c.confrelid AND ref_a.attnum = k.fattnum
               WHERE c.contype = 'f'
                 AND ns.nspname = 'public'
                 AND cl.relname = %s
               ORDER BY c.conname, k.ord""",
            (table,),
        )
        result = {r["column_name"]: (r["foreign_table"], r["foreign_column"]) for r in rows}
        self._fk_cache[table] = result
        return result

    def enum_values(self, type_name: str) -> list[str]:
        if type_name in self._enum_cache:
            return self._enum_cache[type_name]
        rows = self.query(
            """SELECT e.enumlabel
               FROM pg_type t
               JOIN pg_enum e ON e.enumtypid = t.oid
               WHERE t.typname = %s
               ORDER BY e.enumsortorder""",
            (type_name,),
        )
        values = [r["enumlabel"] for r in rows]
        self._enum_cache[type_name] = values
        return values

    def display_expression(self, table: str, alias: str) -> str:
        """SQL-выражение для человекочитаемого представления записи."""
        cols = {c["column_name"] for c in self.columns(table)}
        q = lambda name: f'{alias}."{name}"'
        if "Название" in cols:
            return q("Название")
        if "Наименование" in cols:
            return q("Наименование")
        if "Название_работы" in cols:
            return q("Название_работы")
        if "Фамилия" in cols:
            parts = [q("Фамилия")]
            if "Имя" in cols:
                parts.append(q("Имя"))
            if "Отчество" in cols:
                parts.append(q("Отчество"))
            return " || ' ' || ".join(parts)
        for candidate in ("Номер_договора", "Номер_объекта", "Номер_участка",
                          "Инвентарный_номер", "Логин", "Код_ОКПДТР_2025"):
            if candidate in cols:
                return q(candidate)
        pk = self.primary_key(table)
        if pk:
            return q(pk[0])
        for c in self.columns(table):
            if c["data_type"] in ("character varying", "text", "character"):
                return q(c["column_name"])
        raise DatabaseError(f"Не удалось определить отображаемое поле для таблицы {table}")

    def lookup_options(self, table: str) -> list[tuple[Any, str]]:
        pk = self.primary_key(table)
        if not pk:
            return []
        expr = self.display_expression(table, "t")
        order = ", ".join(f't."{c}"' for c in pk)
        rows = self.query(f'SELECT t."{pk[0]}" AS id, {expr} AS label FROM "{table}" t ORDER BY {order}')
        return [(r["id"], r["label"] or "") for r in rows]

    def table_exists(self, table: str) -> bool:
        return self.scalar(
            """SELECT EXISTS (
                   SELECT 1 FROM information_schema.tables
                   WHERE table_schema='public' AND table_name=%s)""",
            (table,),
        )

    def quote(self, identifier: str) -> str:
        return sql.Identifier(identifier).as_string(self.conn)


db = Database()
