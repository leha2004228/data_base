# -*- coding: utf-8 -*-
"""Диалоги: смена пароля, настройки, справка, управление пользователями."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QSlider, QSpinBox, QTableWidget,
    QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget, QAbstractItemView,
)

from .auth import AuthError, AuthService, User
from .config import APP_NAME, APP_VERSION, GROUP, ORGANIZATION, STUDENT, TEACHER, YEAR
from .permissions import ALL_ROLES, ROLE_DESCRIPTIONS
from .utils import friendly_db_error, show_error, show_info


class ChangePasswordDialog(QDialog):
    def __init__(self, auth: AuthService, user: User, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.auth = auth
        self.user = user
        self.setWindowTitle("Смена пароля")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        title = QLabel("Смена пароля")
        title.setObjectName("Section")
        layout.addWidget(title)
        hint = QLabel(f"Пользователь: {user.display_name} ({user.login})")
        hint.setObjectName("Subtitle")
        layout.addWidget(hint)

        form = QFormLayout()
        self.old = QLineEdit()
        self.old.setEchoMode(QLineEdit.EchoMode.Password)
        self.new = QLineEdit()
        self.new.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Текущий пароль *", self.old)
        form.addRow("Новый пароль *", self.new)
        form.addRow("Повтор нового пароля *", self.confirm)
        layout.addLayout(form)

        self.hint = QLabel("Пароль: не менее 8 символов, буквы и цифры.")
        self.hint.setObjectName("Subtitle")
        layout.addWidget(self.hint)
        self.error = QLabel("")
        self.error.setObjectName("Error")
        self.error.setWordWrap(True)
        layout.addWidget(self.error)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сменить пароль")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _save(self) -> None:
        if not self.old.text() or not self.new.text() or not self.confirm.text():
            self.error.setText("Заполните все поля.")
            return
        if self.new.text() != self.confirm.text():
            self.error.setText("Новый пароль и его повтор не совпадают.")
            return
        try:
            self.auth.change_password(self.user.id, self.old.text(), self.new.text())
        except AuthError as exc:
            self.error.setText(str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            self.error.setText(friendly_db_error(exc))
            return
        show_info(self, "Готово", "Пароль успешно изменён.")
        self.accept()


class SettingsDialog(QDialog):
    def __init__(self, auth: AuthService, user: User,
                 on_apply: Callable[[str, int], None] | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.auth = auth
        self.user = user
        self.on_apply = on_apply
        self.setWindowTitle("Настройки")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        title = QLabel("Настройки интерфейса")
        title.setObjectName("Section")
        layout.addWidget(title)

        form = QFormLayout()
        self.theme = QComboBox()
        self.theme.addItem("Светлая", "light")
        self.theme.addItem("Тёмная", "dark")
        index = self.theme.findData(user.theme)
        self.theme.setCurrentIndex(index if index >= 0 else 0)
        form.addRow("Тема оформления", self.theme)

        scale_row = QHBoxLayout()
        self.scale = QSlider(Qt.Orientation.Horizontal)
        self.scale.setRange(80, 150)
        self.scale.setSingleStep(5)
        self.scale.setValue(user.font_scale)
        self.scale_label = QLabel(f"{user.font_scale}%")
        self.scale.valueChanged.connect(lambda v: self.scale_label.setText(f"{v}%"))
        scale_row.addWidget(self.scale, 1)
        scale_row.addWidget(self.scale_label)
        form.addRow("Размер шрифта", scale_row)

        self.language = QComboBox()
        self.language.addItem("Русский", "ru")
        self.language.addItem("English (partial)", "en")
        index = self.language.findData(user.language)
        self.language.setCurrentIndex(index if index >= 0 else 0)
        form.addRow("Язык интерфейса", self.language)
        layout.addLayout(form)

        note = QLabel("Настройки сохраняются в профиле пользователя и применяются сразу.")
        note.setObjectName("Subtitle")
        layout.addWidget(note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _save(self) -> None:
        theme = self.theme.currentData()
        scale = self.scale.value()
        language = self.language.currentData()
        try:
            self.auth.save_settings(self.user.id, theme, scale, language)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка сохранения", friendly_db_error(exc))
            return
        self.user.theme = theme
        self.user.font_scale = scale
        self.user.language = language
        if self.on_apply:
            self.on_apply(theme, scale)
        self.accept()


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("О программе")
        self.setFixedSize(520, 430)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 20)
        logo = QLabel("ИС")
        logo.setStyleSheet("font-size: 34pt; font-weight: 800; color: #1d4ed8;")
        layout.addWidget(logo)
        title = QLabel(APP_NAME)
        title.setObjectName("Title")
        layout.addWidget(title)
        version = QLabel(f"Версия {APP_VERSION}")
        version.setObjectName("Subtitle")
        layout.addWidget(version)
        layout.addSpacing(10)
        info = QLabel(
            f"<b>Назначение:</b> учебная информационная система строительной организации.<br><br>"
            f"<b>Дисциплина:</b> «Базы данных»<br>"
            f"<b>Учебное заведение:</b> {ORGANIZATION}<br>"
            f"<b>Студент:</b> {STUDENT}, группа {GROUP}<br>"
            f"<b>Преподаватель:</b> {TEACHER}<br>"
            f"<b>Год:</b> {YEAR}<br><br>"
            f"<b>Технологии:</b> Python 3.10, PyQt6, PostgreSQL 18, psycopg2, "
            f"matplotlib, openpyxl, bcrypt.<br><br>"
            f"<b>Состав:</b> подсистема аутентификации и авторизации, справочники, "
            f"работа с данными, выходные документы, аналитические дашборды, "
            f"журналирование действий."
        )
        info.setWordWrap(True)
        info.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(info, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Закрыть")
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


HELP_HTML = """
<h2>Руководство пользователя</h2>
<h3>1. Вход в систему</h3>
<p>Запустите приложение и введите логин и пароль, выданные администратором.
Флажок «Показать пароль» позволяет проверить введённые символы. При неверных
данных выводится сообщение об ошибке, а попытка входа фиксируется в журнале.</p>
<h3>2. Главное окно</h3>
<p>Слева расположена навигационная панель с разделами: <b>Справочники</b>,
<b>Данные</b>, <b>Документы</b>, <b>Аналитика</b>, <b>Администрирование</b>.
Состав разделов зависит от роли пользователя. В строке состояния отображаются
текущий пользователь, его роль, дата и время.</p>
<h3>3. Работа с таблицами</h3>
<p>Каждая таблица открывается в отдельной странице. Доступны поиск по всем
столбцам, сортировка щелчком по заголовку, добавление, изменение и удаление
записей (при наличии прав), экспорт в CSV и Excel. Внешние ключи отображаются
названиями связанных записей. Двойной щелчок открывает форму редактирования.
Контекстное меню на ячейке-ссылке позволяет перейти к связанной таблице.</p>
<h3>4. Документы</h3>
<p>В разделе «Документы» собраны шаблоны выходных документов: сводка по объектам,
реестр договоров, реестр заявок и состав заявок, ведомость поставок, ведомость
материалов, дорогие стройматериалы, состав бригад, бригады на объектах, техника
на объектах, график работ, кадровый состав и список работниц. Для документов
с параметрами выберите объект и период. SQL-запрос можно отредактировать вручную
и выполнить кнопкой «Выполнить». Результат экспортируется в CSV или Excel.
Шаблон «Свободный SQL-запрос» предназначен для произвольных выборок.</p>
<h3>5. Аналитика</h3>
<p>Раздел содержит пять вкладок: «Обзор», «Материалы», «Работы», «Персонал»,
«Финансы». Фильтры объекта и периода применяются к диаграммам поставок, работ
и стоимости. Фильтры применяются автоматически после изменения; данные обновляются вручную
или автоматически раз в 15 секунд, пока открыт раздел. В каждой панели доступны
масштабирование, перемещение и возврат к исходному виду. Кнопка «Экспорт»
сохраняет диаграмму в PNG или PDF.</p>
<h3>6. Настройки и смена пароля</h3>
<p>В меню «Разное» доступны смена темы оформления, масштаба шрифта и языка,
а также смена пароля с проверкой текущего пароля.</p>
<h3>7. Типовые ошибки</h3>
<ul>
<li><b>Неверный логин или пароль.</b> Проверьте раскладку клавиатуры и регистр.</li>
<li><b>Нарушена ссылочная целостность.</b> Запись используется в других таблицах;
сначала удалите зависимые записи.</li>
<li><b>Не заполнены обязательные поля.</b> Поля со звёздочкой обязательны.</li>
<li><b>Нет прав на операцию.</b> Обратитесь к администратору.</li>
</ul>
<h3>8. Завершение работы</h3>
<p>Меню «Файл → Выйти из профиля» возвращает к окну входа, «Файл → Выход»
закрывает приложение.</p>
"""


class HelpDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Руководство пользователя")
        self.resize(760, 620)
        layout = QVBoxLayout(self)
        browser = QTextBrowser()
        browser.setHtml(HELP_HTML)
        browser.setOpenExternalLinks(True)
        layout.addWidget(browser)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Закрыть")
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class UserEditDialog(QDialog):
    def __init__(self, auth: AuthService, row: dict[str, Any] | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.auth = auth
        self.db = auth.db
        self.row = row
        self.setWindowTitle("Новый пользователь" if row is None else "Изменение пользователя")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        title = QLabel("Учётная запись")
        title.setObjectName("Section")
        layout.addWidget(title)
        form = QFormLayout()
        self.login = QLineEdit()
        self.login.setMaxLength(50)
        form.addRow("Логин *", self.login)
        self.role = QComboBox()
        for role in ALL_ROLES:
            self.role.addItem(role, role)
        form.addRow("Роль *", self.role)
        self.worker = QComboBox()
        self.worker.addItem("— не привязан к сотруднику —", None)
        try:
            workers = self.db.query(
                '''SELECT "ID", "Фамилия" || ' ' || "Имя" || ' ' || "Отчество" AS fio
                   FROM "Работник" ORDER BY "Фамилия"'''
            )
        except Exception:
            workers = []
        for worker in workers:
            self.worker.addItem(worker["fio"], worker["ID"])
        form.addRow("Сотрудник", self.worker)
        self.fio = QLineEdit()
        self.fio.setMaxLength(150)
        self.fio.setPlaceholderText("Отображаемое имя (необязательно)")
        form.addRow("ФИО в системе", self.fio)
        self.active = QCheckBox("Учётная запись активна")
        self.active.setChecked(True)
        form.addRow("", self.active)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Не менее 8 символов, буквы и цифры")
        if row is None:
            form.addRow("Пароль *", self.password)
        layout.addLayout(form)

        self.role_hint = QLabel(ROLE_DESCRIPTIONS.get(ALL_ROLES[0], ""))
        self.role_hint.setObjectName("Subtitle")
        self.role_hint.setWordWrap(True)
        layout.addWidget(self.role_hint)
        self.role.currentIndexChanged.connect(
            lambda: self.role_hint.setText(ROLE_DESCRIPTIONS.get(self.role.currentData(), ""))
        )

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if row:
            self.login.setText(row["Логин"])
            self.login.setEnabled(False)
            index = self.role.findData(row["Роль"])
            self.role.setCurrentIndex(index if index >= 0 else 0)
            idx = self.worker.findData(row["ID_Работник"])
            self.worker.setCurrentIndex(idx if idx >= 0 else 0)
            self.fio.setText(row["ФИО"] or "")
            self.active.setChecked(bool(row["Активен"]))

    def _save(self) -> None:
        login = self.login.text().strip()
        if not login:
            QMessageBox.warning(self, "Проверка", "Укажите логин.")
            return
        if len(login) < 3:
            QMessageBox.warning(self, "Проверка", "Логин должен содержать не менее 3 символов.")
            return
        role = self.role.currentData()
        worker_id = self.worker.currentData()
        fio = self.fio.text().strip() or None
        active = self.active.isChecked()
        try:
            if self.row is None:
                self.auth.create_user(
                    login, self.password.text(), role, worker_id, fio, active
                )
            else:
                self.auth.update_user(self.row["ID"], role, worker_id, fio, active)
        except AuthError as exc:
            QMessageBox.warning(self, "Проверка", str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка сохранения", friendly_db_error(exc))
            return
        self.accept()


class ResetPasswordDialog(QDialog):
    def __init__(self, auth: AuthService, row: dict[str, Any],
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.auth = auth
        self.row = row
        self.setWindowTitle("Сброс пароля")
        self.setMinimumWidth(400)
        layout = QVBoxLayout(self)
        title = QLabel(f"Сброс пароля: {row['Логин']}")
        title.setObjectName("Section")
        layout.addWidget(title)
        form = QFormLayout()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Новый пароль *", self.password)
        form.addRow("Повтор пароля *", self.confirm)
        layout.addLayout(form)
        self.hint = QLabel("Не менее 8 символов, буквы и цифры.")
        self.hint.setObjectName("Subtitle")
        layout.addWidget(self.hint)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сбросить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _save(self) -> None:
        error = AuthService.validate_password(self.password.text())
        if error:
            QMessageBox.warning(self, "Проверка пароля", error)
            return
        if self.password.text() != self.confirm.text():
            QMessageBox.warning(self, "Проверка", "Пароли не совпадают.")
            return
        try:
            self.auth.reset_password(self.row["ID"], self.password.text())
        except AuthError as exc:
            QMessageBox.warning(self, "Проверка пароля", str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка", friendly_db_error(exc))
            return
        show_info(self, "Готово", "Пароль пользователя изменён.")
        self.accept()


class UsersDialog(QDialog):
    def __init__(self, auth: AuthService, current_user: User,
                 audit: Callable[[str, str, str, str], None] | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.auth = auth
        self.db = auth.db
        self.current_user = current_user
        self.audit = audit
        self.setWindowTitle("Управление пользователями")
        self.resize(860, 480)
        layout = QVBoxLayout(self)
        title = QLabel("Пользователи системы")
        title.setObjectName("Section")
        layout.addWidget(title)
        hint = QLabel("Пароли хранятся в виде bcrypt-хешей. Просмотр хеша недоступен.")
        hint.setObjectName("Subtitle")
        layout.addWidget(hint)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Логин", "ФИО", "Роль", "Активен", "Последний вход"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        toolbar = QHBoxLayout()
        self.btn_add = QPushButton("Добавить")
        self.btn_edit = QPushButton("Изменить")
        self.btn_reset = QPushButton("Сбросить пароль")
        self.btn_delete = QPushButton("Удалить")
        self.btn_close = QPushButton("Закрыть")
        for button in (self.btn_edit, self.btn_reset, self.btn_delete, self.btn_close):
            button.setProperty("flat", True)
        self.btn_delete.setProperty("danger", True)
        toolbar.addWidget(self.btn_add)
        toolbar.addWidget(self.btn_edit)
        toolbar.addWidget(self.btn_reset)
        toolbar.addWidget(self.btn_delete)
        toolbar.addStretch(1)
        toolbar.addWidget(self.btn_close)
        layout.addLayout(toolbar)

        self.btn_add.clicked.connect(self._add)
        self.btn_edit.clicked.connect(self._edit)
        self.btn_reset.clicked.connect(self._reset)
        self.btn_delete.clicked.connect(self._delete)
        self.btn_close.clicked.connect(self.accept)
        self.reload()

    def reload(self) -> None:
        rows = self.auth.list_users()
        self.rows = rows
        self.table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            last_login = row["Последний_вход"]
            if isinstance(last_login, str) and last_login:
                try:
                    last_login = datetime.fromisoformat(last_login).strftime("%d.%m.%Y %H:%M")
                except ValueError:
                    pass
            values = [
                row["ID"], row["Логин"], row["ФИО"] or "—", row["Роль"],
                "Да" if row["Активен"] else "Нет",
                last_login or "—",
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row_index, col, item)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)
        self.btn_delete.setEnabled(len(rows) > 0)

    def _current(self) -> dict[str, Any] | None:
        index = self.table.currentRow()
        if index < 0 or index >= len(self.rows):
            return None
        return self.rows[index]

    def _add(self) -> None:
        dialog = UserEditDialog(self.auth, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._record("Создание пользователя")
            self.reload()

    def _edit(self) -> None:
        row = self._current()
        if row is None:
            show_info(self, "Изменение", "Выберите пользователя.")
            return
        dialog = UserEditDialog(self.auth, row=row, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._record("Изменение пользователя")
            self.reload()

    def _reset(self) -> None:
        row = self._current()
        if row is None:
            show_info(self, "Сброс пароля", "Выберите пользователя.")
            return
        dialog = ResetPasswordDialog(self.auth, row, parent=self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._record("Сброс пароля пользователя")

    def _delete(self) -> None:
        row = self._current()
        if row is None:
            return
        if row["ID"] == self.current_user.id:
            show_error(self, "Удаление", "Нельзя удалить собственную учётную запись.")
            return
        answer = QMessageBox.question(
            self, "Подтверждение удаления",
            f"Удалить пользователя «{row['Логин']}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.auth.delete_user(row["ID"])
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка удаления", friendly_db_error(exc))
            return
        self._record("Удаление пользователя")
        self.reload()

    def _record(self, action: str) -> None:
        if self.audit:
            self.audit(action, "Пользователь", "", "OK")


class AuditDialog(QDialog):
    """Просмотр журнала действий, хранящегося в файле app_data/audit.jsonl."""

    def __init__(self, auth: AuthService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.auth = auth
        self.setWindowTitle("Журнал действий")
        self.resize(920, 520)
        layout = QVBoxLayout(self)
        title = QLabel("Журнал действий пользователей")
        title.setObjectName("Section")
        layout.addWidget(title)
        hint = QLabel("Журнал ведётся в локальном файле приложения; в базе данных "
                      "отдельная таблица не создаётся.")
        hint.setObjectName("Subtitle")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["Дата и время", "Пользователь", "Действие", "Объект", "Запись", "Результат"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        toolbar = QHBoxLayout()
        self.btn_refresh = QPushButton("Обновить")
        self.btn_close = QPushButton("Закрыть")
        self.btn_refresh.setProperty("flat", True)
        self.btn_close.setProperty("flat", True)
        toolbar.addWidget(self.btn_refresh)
        toolbar.addStretch(1)
        toolbar.addWidget(self.btn_close)
        layout.addLayout(toolbar)

        self.btn_refresh.clicked.connect(self.reload)
        self.btn_close.clicked.connect(self.accept)
        self.reload()

    def reload(self) -> None:
        users = {row["ID"]: row["Логин"] for row in self.auth.list_users()}
        items = self.auth.read_audit(1000)
        self.table.setRowCount(len(items))
        for row_index, item in enumerate(items):
            values = [
                item.get("at") or "—",
                users.get(item.get("user_id"), "—"),
                item.get("action") or "—",
                item.get("object") or "—",
                item.get("record") or "—",
                item.get("result") or "—",
            ]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row_index, col, cell)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)
