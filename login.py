# -*- coding: utf-8 -*-
"""Окно аутентификации пользователя."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from .auth import AuthError, AuthService, User
from .config import APP_NAME, APP_VERSION, GROUP, STUDENT
from .db import Database, DatabaseError
from .permissions import ROLE_ADMIN


class InitialAdminDialog(QDialog):
    """Создание первой локальной учётной записи администратора."""

    def __init__(self, auth: AuthService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.auth = auth
        self.setWindowTitle("Первоначальная настройка")
        self.setFixedSize(480, 390)
        layout = QVBoxLayout(self)
        title = QLabel("Создание администратора")
        title.setObjectName("Title")
        layout.addWidget(title)
        hint = QLabel(
            "Создайте первую учётную запись приложения. Пароль будет сохранён "
            "в локальном файле в виде bcrypt-хеша."
        )
        hint.setObjectName("Subtitle")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addSpacing(10)

        form = QVBoxLayout()
        self.login_edit = QLineEdit()
        self.login_edit.setPlaceholderText("Например, director")
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Отображаемое имя")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("Не менее 8 символов, буквы и цифры")
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_edit.setPlaceholderText("Повторите пароль")
        for label, widget in (
            ("Логин", self.login_edit),
            ("Имя", self.name_edit),
            ("Пароль", self.password_edit),
            ("Повтор пароля", self.confirm_edit),
        ):
            form.addWidget(QLabel(label))
            widget.setMinimumHeight(34)
            form.addWidget(widget)
        layout.addLayout(form)

        self.error_label = QLabel("")
        self.error_label.setObjectName("Error")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.btn_cancel = QPushButton("Отмена")
        self.btn_create = QPushButton("Создать администратора")
        self.btn_create.setDefault(True)
        buttons.addWidget(self.btn_cancel)
        buttons.addWidget(self.btn_create)
        layout.addLayout(buttons)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_create.clicked.connect(self._create)
        self.confirm_edit.returnPressed.connect(self._create)

    def _create(self) -> None:
        login = self.login_edit.text().strip()
        password = self.password_edit.text()
        if len(login) < 3:
            self.error_label.setText("Логин должен содержать не менее 3 символов.")
            return
        error = AuthService.validate_password(password)
        if error:
            self.error_label.setText(error)
            return
        if password != self.confirm_edit.text():
            self.error_label.setText("Пароли не совпадают.")
            return
        try:
            self.auth.create_user(
                login, password, ROLE_ADMIN, full_name=self.name_edit.text().strip() or login
            )
        except AuthError as exc:
            self.error_label.setText(str(exc))
            return
        self.accept()


class LoginDialog(QDialog):
    def __init__(self, database: Database, auth: AuthService | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = database
        self.auth = auth or AuthService(database)
        self.user: User | None = None
        self.setWindowTitle("Вход в систему")
        self.setFixedSize(820, 480)
        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        brand = QFrame()
        brand.setObjectName("BrandPanel")
        brand.setStyleSheet(
            "#BrandPanel { background-color: #1e3a8a; }"
            "#BrandPanel QLabel { color: #e5edff; background: transparent; }"
        )
        brand_layout = QVBoxLayout(brand)
        brand_layout.setContentsMargins(36, 40, 36, 40)
        brand_layout.addStretch(1)
        logo = QLabel("ИС")
        logo.setStyleSheet("font-size: 42pt; font-weight: 800; color: #ffffff;")
        brand_layout.addWidget(logo)
        title = QLabel("Строительная\nорганизация")
        title.setStyleSheet("font-size: 24pt; font-weight: 700; color: #ffffff;")
        brand_layout.addWidget(title)
        subtitle = QLabel("Информационная система учёта объектов, персонала,\n"
                          "материалов и назначений работ")
        subtitle.setStyleSheet("font-size: 11pt; color: #c7d2fe;")
        subtitle.setWordWrap(True)
        brand_layout.addWidget(subtitle)
        brand_layout.addSpacing(24)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #3b5bdb;")
        brand_layout.addWidget(line)
        brand_layout.addSpacing(12)
        brand_layout.addWidget(QLabel(f"Курсовая работа по дисциплине «Базы данных»"))
        brand_layout.addWidget(QLabel(f"{STUDENT}, гр. {GROUP}"))
        brand_layout.addWidget(QLabel(f"НГТУ, кафедра АСУ · {APP_VERSION}"))
        brand_layout.addStretch(1)
        root.addWidget(brand, 5)

        panel = QWidget()
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(48, 44, 48, 32)
        panel_layout.setSpacing(12)
        heading = QLabel("Вход в систему")
        heading.setObjectName("Title")
        panel_layout.addWidget(heading)
        hint = QLabel("Введите учётные данные, выданные администратором.")
        hint.setObjectName("Subtitle")
        panel_layout.addWidget(hint)
        panel_layout.addSpacing(20)

        panel_layout.addWidget(QLabel("Логин"))
        self.login_edit = QLineEdit()
        self.login_edit.setPlaceholderText("например, admin")
        self.login_edit.setMinimumHeight(38)
        panel_layout.addWidget(self.login_edit)

        panel_layout.addWidget(QLabel("Пароль"))
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("••••••••")
        self.password_edit.setMinimumHeight(38)
        self.password_edit.returnPressed.connect(self._submit)
        panel_layout.addWidget(self.password_edit)

        row = QHBoxLayout()
        self.show_password = QCheckBox("Показать пароль")
        self.show_password.toggled.connect(self._toggle_password)
        row.addWidget(self.show_password)
        row.addStretch(1)
        panel_layout.addLayout(row)

        self.error_label = QLabel("")
        self.error_label.setObjectName("Error")
        self.error_label.setWordWrap(True)
        panel_layout.addWidget(self.error_label)
        panel_layout.addStretch(1)

        self.btn_login = QPushButton("Войти")
        self.btn_login.setMinimumHeight(42)
        self.btn_login.clicked.connect(self._submit)
        panel_layout.addWidget(self.btn_login)
        self.btn_exit = QPushButton("Выход")
        self.btn_exit.setProperty("flat", True)
        self.btn_exit.setMinimumHeight(36)
        self.btn_exit.clicked.connect(self.reject)
        panel_layout.addWidget(self.btn_exit)

        note = QLabel("Если это первый запуск, сначала создайте администратора.")
        note.setObjectName("Subtitle")
        note.setWordWrap(True)
        note.setStyleSheet("font-size: 8pt;")
        panel_layout.addWidget(note)
        root.addWidget(panel, 6)

    # ------------------------------------------------------------------
    def _toggle_password(self, checked: bool) -> None:
        self.password_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        )

    def _submit(self) -> None:
        self.error_label.setText("")
        try:
            self.user = self.auth.login(self.login_edit.text(), self.password_edit.text())
        except AuthError as exc:
            self.error_label.setText(str(exc))
            self.password_edit.selectAll()
            self.password_edit.setFocus()
            return
        except DatabaseError as exc:
            self.error_label.setText(str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            self.error_label.setText(f"Ошибка входа: {exc}")
            return
        self.accept()
