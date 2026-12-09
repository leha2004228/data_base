# -*- coding: utf-8 -*-
"""CRUD-операции над таблицами с параметризованными запросами."""
from __future__ import annotations

from typing import Any

from psycopg2 import sql

from .db import Database
from .metadata import TableMeta


class CrudError(RuntimeError):
    pass


class CrudService:
    def __init__(self, database: Database) -> None:
        self.db = database

    # ------------------------------------------------------------------
    @staticmethod
    def _ident(name: str) -> sql.Identifier:
        return sql.Identifier(name)

    def insert(self, meta: TableMeta, values: dict[str, Any]) -> Any:
        # Leave columns with a database default out of INSERT when the form
        # leaves them empty. Passing NULL explicitly would suppress DEFAULT.
        columns = [
            c for c in meta.editable_columns
            if c.name in values
            and not (values[c.name] is None and c.default is not None)
        ]
        if not columns:
            raise CrudError("Нет данных для сохранения.")
        query = sql.SQL('INSERT INTO {table} ({cols}) VALUES ({vals}) RETURNING {pk}').format(
            table=self._ident(meta.name),
            cols=sql.SQL(", ").join(self._ident(c.name) for c in columns),
            vals=sql.SQL(", ").join(sql.Placeholder() for _ in columns),
            pk=sql.SQL(", ").join(self._ident(pk) for pk in meta.pk_columns) if meta.pk_columns else sql.SQL("NULL"),
        )
        params = [values[c.name] for c in columns]
        self.db.ensure_connection()
        assert self.db.conn is not None
        try:
            with self.db.conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone() if meta.pk_columns else None
            self.db.conn.commit()
        except Exception:
            self.db.conn.rollback()
            raise
        return row[0] if row and len(row) == 1 else (tuple(row) if row else None)

    def update(self, meta: TableMeta, key: dict[str, Any], values: dict[str, Any]) -> int:
        columns = [c for c in meta.editable_columns if c.name in values]
        if not columns:
            raise CrudError("Нет данных для сохранения.")
        if not meta.pk_columns:
            raise CrudError("Таблица не имеет первичного ключа.")
        where = sql.SQL(" AND ").join(
            sql.SQL("{} = {}").format(self._ident(pk), sql.Placeholder()) for pk in meta.pk_columns
        )
        query = sql.SQL('UPDATE {table} SET {assignments} WHERE {where}').format(
            table=self._ident(meta.name),
            assignments=sql.SQL(", ").join(
                sql.SQL("{} = {}").format(self._ident(c.name), sql.Placeholder()) for c in columns
            ),
            where=where,
        )
        params = [values[c.name] for c in columns] + [key[pk] for pk in meta.pk_columns]
        self.db.ensure_connection()
        assert self.db.conn is not None
        return self.db.execute(query.as_string(self.db.conn), params)

    def delete(self, meta: TableMeta, key: dict[str, Any]) -> int:
        if not meta.pk_columns:
            raise CrudError("Таблица не имеет первичного ключа.")
        where = sql.SQL(" AND ").join(
            sql.SQL("{} = {}").format(self._ident(pk), sql.Placeholder()) for pk in meta.pk_columns
        )
        query = sql.SQL('DELETE FROM {table} WHERE {where}').format(
            table=self._ident(meta.name), where=where
        )
        params = [key[pk] for pk in meta.pk_columns]
        self.db.ensure_connection()
        assert self.db.conn is not None
        return self.db.execute(query.as_string(self.db.conn), params)
