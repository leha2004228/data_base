# -*- coding: utf-8 -*-
"""Главное окно приложения."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from PyQt6.QtCore import QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QBrush, QCloseEvent, QColor, QFont
from PyQt6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QSizePolicy, QStackedWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
    QMessageBox,
)

from .analytics import AnalyticsPage
from .auth import AuthService, User
from .config import APP_NAME, APP_VERSION, DB_CONFIG
from .db import Database
from .dialogs import (
    AboutDialog, AuditDialog, ChangePasswordDialog, HelpDialog, SettingsDialog, UsersDialog,
)
from .documents import DocumentsPage
from .metadata import (
    ADMIN_TABLES, DIRECTORY_TABLES, HIDDEN_TABLES, MAIN_TABLES, TableMeta, build_metadata,
)
from .permissions import (
    ALL_ROLES, can_manage_users, can_view_analytics, can_view_table, role_description,
)
from .table_page import TablePage
from .theme import apply_theme, palette
from .utils import friendly_db_error, show_error


class StatCard(QFrame):
    def __init__(self, title: str, value: str = "—", accent: str = "#2563eb",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setStyleSheet(
            "#Card { background-color: #ffffff; border: 1px solid #d5dbe5; border-radius: 10px; }"
            "#Card QLabel { background: transparent; border: none; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        self.value = QLabel(value)
        self.value.setStyleSheet(f"font-size: 20pt; font-weight: 800; color: {accent};")
        self.title = QLabel(title)
        self.title.setStyleSheet("font-size: 9pt; color: #6b7280;")
        self.title.setWordWrap(True)
        layout.addWidget(self.value)
        layout.addWidget(self.title)

    def set_value(self, value: Any) -> None:
        self.value.setText(str(value))


class HomePage(QWidget):
    action_requested = pyqtSignal(str)

    def __init__(self, database: Database, user: User, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = database
        self.user = user
        self._build_ui()
        self.refresh_stats()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        greeting = QLabel(f"Здравствуйте, {self.user.display_name}!")
        greeting.setObjectName("Title")
        layout.addWidget(greeting)
        subtitle = QLabel(
            f"Роль: {self.user.role}. {role_description(self.user.role)}"
        )
        subtitle.setObjectName("Subtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        cards = QGridLayout()
        cards.setSpacing(12)
        self.card_objects = StatCard("Строительные объекты", accent="#2563eb")
        self.card_workers = StatCard("Сотрудники", accent="#16a34a")
        self.card_requests = StatCard("Заявки на материалы", accent="#f59e0b")
        self.card_materials = StatCard("Позиции стройматериалов", accent="#8b5cf6")
        self.card_works = StatCard("Виды работ", accent="#0ea5e9")
        self.card_users = StatCard("Бригады", accent="#dc2626")
        for index, card in enumerate((self.card_objects, self.card_workers, self.card_requests,
                                      self.card_materials, self.card_works, self.card_users)):
            cards.addWidget(card, index // 3, index % 3)
        layout.addLayout(cards)

        quick_title = QLabel("Быстрый доступ")
        quick_title.setObjectName("Section")
        layout.addWidget(quick_title)
        quick = QGridLayout()
        quick.setSpacing(10)
        actions = [
            ("Сотрудники", "table:Работник", "кадровый учёт"),
            ("Объекты", "table:Строительный_объект", "договоры и заказчики"),
            ("Заявки", "table:Заявка", "заявки на материалы"),
            ("Бригады", "table:Бригада", "состав и бригадиры"),
            ("Документы", "documents", "отчёты и SQL-запросы"),
            ("Аналитика", "analytics", "дашборды и диаграммы"),
        ]
        for index, (title, key, description) in enumerate(actions):
            if key.startswith("table:") and not can_view_table(self.user.role, key.split(":", 1)[1]):
                continue
            if key == "analytics" and not can_view_analytics(self.user.role):
                continue
            button = QPushButton(f"{title}\n{description}")
            button.setMinimumHeight(66)
            button.setMinimumWidth(160)
            button.setStyleSheet("text-align: left; padding: 10px 14px; font-weight: 600;")
            button.clicked.connect(lambda _checked=False, k=key: self.action_requested.emit(k))
            quick.addWidget(button, index // 3, index % 3)
        layout.addLayout(quick)
        layout.addStretch(1)

        hint = QLabel(
            "Для перехода к остальным таблицам используйте навигационную панель слева "
            "или меню в верхней части окна. Состав пунктов зависит от прав роли."
        )
        hint.setObjectName("Subtitle")
        hint.setWordWrap(True)
        layout.addWidget(hint)

    def refresh_stats(self) -> None:
        if self.user.role not in {"Администратор", "Руководитель организации"}:
            for card in (self.card_objects, self.card_workers, self.card_requests,
                         self.card_materials, self.card_works, self.card_users):
                card.set_value("—")
            return
        queries = {
            self.card_objects: 'SELECT count(*) FROM "Строительный_объект"',
            self.card_workers: 'SELECT count(*) FROM "Работник"',
            self.card_requests: 'SELECT count(*) FROM "Заявка"',
            self.card_materials: 'SELECT count(*) FROM "Стройматериалы"',
            self.card_works: 'SELECT count(*) FROM "Работы"',
            self.card_users: 'SELECT count(*) FROM "Бригада"',
        }
        for card, sql in queries.items():
            try:
                value = self.db.scalar(sql)
                card.set_value(f"{value:,}".replace(",", " ") if isinstance(value, int) else value)
            except Exception:
                card.set_value("—")


class MainWindow(QMainWindow):
    logout_requested = pyqtSignal()
    closed_by_user = pyqtSignal()

    def __init__(self, database: Database, user: User,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = database
        self.user = user
        self.auth = AuthService(database)
        self.meta: dict[str, TableMeta] = build_metadata(database)
        self.pages: dict[str, QWidget] = {}
        self._allow_close = False
        self.setWindowTitle(f"{APP_NAME} — {user.display_name} ({user.role})")
        self.resize(1280, 820)
        self._build_ui()
        self._build_menus()
        self._build_statusbar()
        self._start_clock()
        self._style_chrome(palette(user.theme))

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(292)
        self.sidebar = sidebar
        style = palette(self.user.theme)
        sidebar.setStyleSheet(
            f"#Sidebar {{ background-color: {style['surface']}; "
            f"border-right: 1px solid {style['border']}; }}"
            "#Sidebar QLabel { background: transparent; border: none; }"
        )
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(10, 14, 10, 10)
        side_layout.setSpacing(8)

        brand = QLabel("ИС «Строительная\nорганизация»")
        brand.setStyleSheet("font-size: 14pt; font-weight: 800; color: #1d4ed8;")
        side_layout.addWidget(brand)
        version = QLabel(f"версия {APP_VERSION}")
        version.setObjectName("Subtitle")
        side_layout.addWidget(version)
        side_layout.addSpacing(6)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setAnimated(True)
        self.tree.setFont(QFont("Segoe UI", 10))
        self.tree.setStyleSheet(
            f"QTreeWidget {{ background: transparent; border: none; }}"
            f"QTreeWidget::item {{ padding: 5px 4px; border-radius: 4px; }}"
            f"QTreeWidget::item:selected {{ background-color: {style['selection']}; }}"
        )
        self.tree.itemClicked.connect(self._on_tree_click)
        side_layout.addWidget(self.tree, 1)

        self.btn_logout = QPushButton("Выйти из профиля")
        self.btn_logout.setProperty("flat", True)
        self.btn_logout.clicked.connect(self._logout)
        side_layout.addWidget(self.btn_logout)
        layout.addWidget(sidebar)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("Header")
        self.header = header
        header.setStyleSheet(
            f"#Header {{ background-color: {style['surface']}; "
            f"border-bottom: 1px solid {style['border']}; }}"
        )
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 10, 18, 10)
        self.breadcrumb = QLabel("Главная")
        self.breadcrumb.setStyleSheet("font-size: 12pt; font-weight: 700;")
        header_layout.addWidget(self.breadcrumb)
        header_layout.addStretch(1)
        self.user_badge = QLabel(f"{self.user.display_name} · {self.user.role}")
        header_layout.addWidget(self.user_badge)
        self.btn_settings = QPushButton("Настройки")
        self.btn_settings.setProperty("flat", True)
        self.btn_settings.clicked.connect(self._open_settings)
        header_layout.addWidget(self.btn_settings)
        right_layout.addWidget(header)

        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        right_layout.addWidget(self.stack, 1)
        layout.addWidget(right, 1)

        self.home = HomePage(self.db, self.user)
        self.home.action_requested.connect(self.open_key)
        self.stack.addWidget(self.home)
        self._build_tree()
        self.stack.setCurrentWidget(self.home)

    # ------------------------------------------------------------------
    def _style_chrome(self, style: dict[str, str]) -> None:
        self.sidebar.setStyleSheet(
            f"#Sidebar {{ background-color: {style['surface']}; "
            f"border-right: 1px solid {style['border']}; }}"
            "#Sidebar QLabel { background: transparent; border: none; }"
        )
        self.header.setStyleSheet(
            f"#Header {{ background-color: {style['surface']}; "
            f"border-bottom: 1px solid {style['border']}; }}"
        )
        self.tree.setStyleSheet(
            f"QTreeWidget {{ background: transparent; border: none; color: {style['text']}; }}"
            f"QTreeWidget::item {{ padding: 5px 4px; border-radius: 4px; }}"
            f"QTreeWidget::item:selected {{ background-color: {style['selection']}; }}"
        )
        self.user_badge.setStyleSheet(
            f"background-color: {style['surface2']}; color: {style['text']}; "
            f"border-radius: 12px; padding: 6px 12px;"
        )

    def _build_tree(self) -> None:
        self.tree.clear()
        self._add_tree_item(self.tree, "Главная", "home", icon="home")

        directories = [t for t in DIRECTORY_TABLES
                       if t in self.meta and can_view_table(self.user.role, t)]
        if directories:
            root = self._add_group("Справочники")
            for table in directories:
                self._add_child(root, self.meta[table].title, f"table:{table}")

        main_tables = [t for t in MAIN_TABLES
                       if t in self.meta and can_view_table(self.user.role, t)]
        if main_tables:
            root = self._add_group("Данные")
            for table in main_tables:
                self._add_child(root, self.meta[table].title, f"table:{table}")

        documents = self._add_group("Документы")
        self._add_child(documents, "Выходные документы", "documents")
        if can_view_analytics(self.user.role):
            analytics = self._add_group("Аналитика")
            self._add_child(analytics, "Дашборды", "analytics")

        if can_manage_users(self.user.role) or self.user.role == "Администратор":
            admin = self._add_group("Администрирование")
            self._add_child(admin, "Пользователи", "users")
            self._add_child(admin, "Журнал действий", "audit")

        self.tree.expandAll()

    def _add_group(self, title: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem([title])
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        font = QFont("Segoe UI", 9)
        font.setCapitalization(QFont.Capitalization.AllUppercase)
        font.setBold(True)
        item.setFont(0, font)
        item.setForeground(0, QBrush(QColor("#6b7280")))
        self.tree.addTopLevelItem(item)
        return item

    def _add_tree_item(self, tree: QTreeWidget, title: str, key: str, icon: str = "") -> None:
        item = QTreeWidgetItem([title])
        item.setData(0, Qt.ItemDataRole.UserRole, key)
        tree.addTopLevelItem(item)

    def _add_child(self, parent: QTreeWidgetItem, title: str, key: str) -> None:
        item = QTreeWidgetItem([title])
        item.setData(0, Qt.ItemDataRole.UserRole, key)
        parent.addChild(item)

    def _on_tree_click(self, item: QTreeWidgetItem, _column: int) -> None:
        key = item.data(0, Qt.ItemDataRole.UserRole)
        if key:
            self.open_key(key)

    # ------------------------------------------------------------------
    def _build_menus(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("Файл")
        action_logout = QAction("Выйти из профиля", self)
        action_logout.setShortcut("Ctrl+L")
        action_logout.triggered.connect(self._logout)
        file_menu.addAction(action_logout)
        file_menu.addSeparator()
        action_exit = QAction("Выход", self)
        action_exit.setShortcut("Ctrl+Q")
        action_exit.triggered.connect(self.close)
        file_menu.addAction(action_exit)

        dir_menu = menubar.addMenu("Справочники")
        self._fill_table_menu(dir_menu, DIRECTORY_TABLES)
        data_menu = menubar.addMenu("Данные")
        self._fill_table_menu(data_menu, MAIN_TABLES)

        docs_menu = menubar.addMenu("Документы")
        action_docs = QAction("Все выходные документы", self)
        action_docs.triggered.connect(lambda: self.open_key("documents"))
        docs_menu.addAction(action_docs)

        if can_view_analytics(self.user.role):
            analytics_menu = menubar.addMenu("Аналитика")
            action_dash = QAction("Дашборды", self)
            action_dash.triggered.connect(lambda: self.open_key("analytics"))
            analytics_menu.addAction(action_dash)

        misc_menu = menubar.addMenu("Разное")
        action_settings = QAction("Настройки…", self)
        action_settings.triggered.connect(self._open_settings)
        misc_menu.addAction(action_settings)
        action_password = QAction("Сменить пароль…", self)
        action_password.triggered.connect(self._change_password)
        misc_menu.addAction(action_password)
        if can_manage_users(self.user.role):
            action_users = QAction("Пользователи…", self)
            action_users.triggered.connect(self._open_users)
            misc_menu.addAction(action_users)
            action_audit = QAction("Журнал действий…", self)
            action_audit.triggered.connect(self._open_audit)
            misc_menu.addAction(action_audit)

        help_menu = menubar.addMenu("Справка")
        action_help = QAction("Руководство пользователя", self)
        action_help.setShortcut("F1")
        action_help.triggered.connect(self._open_help)
        help_menu.addAction(action_help)
        action_about = QAction("О программе", self)
        action_about.triggered.connect(self._open_about)
        help_menu.addAction(action_about)

        refresh = QAction("Обновить страницу", self)
        refresh.setShortcut("Ctrl+R")
        refresh.triggered.connect(self._refresh_current)
        self.addAction(refresh)

    def _fill_table_menu(self, menu, tables: list[str]) -> None:
        any_item = False
        for table in tables:
            if table not in self.meta or not can_view_table(self.user.role, table):
                continue
            action = QAction(self.meta[table].title, self)
            action.triggered.connect(lambda _checked=False, t=table: self.open_table(t))
            menu.addAction(action)
            any_item = True
        if not any_item:
            empty = QAction("Нет доступных таблиц", self)
            empty.setEnabled(False)
            menu.addAction(empty)

    # ------------------------------------------------------------------
    def _build_statusbar(self) -> None:
        bar = self.statusBar()
        self.status_user = QLabel(
            f"Пользователь: {self.user.display_name} · {self.user.role}"
        )
        self.status_db = QLabel(f"БД: {DB_CONFIG['dbname']} · PostgreSQL")
        self.status_clock = QLabel(datetime.now().strftime("%d.%m.%Y %H:%M:%S"))
        bar.addWidget(self.status_user)
        bar.addPermanentWidget(self.status_db)
        bar.addPermanentWidget(self.status_clock)

    def _start_clock(self) -> None:
        self.timer = QTimer(self)
        self.timer.timeout.connect(
            lambda: self.status_clock.setText(datetime.now().strftime("%d.%m.%Y %H:%M:%S"))
        )
        self.timer.start(1000)

    # ------------------------------------------------------------------
    def open_key(self, key: str) -> None:
        if key == "home":
            self.home.refresh_stats()
            self.stack.setCurrentWidget(self.home)
            self.breadcrumb.setText("Главная")
            return
        if key.startswith("table:"):
            self.open_table(key.split(":", 1)[1])
            return
        if key == "documents":
            page = self._get_page(
                "documents", lambda: DocumentsPage(self.db, self.user.role, audit=self._audit)
            )
            self.stack.setCurrentWidget(page)
            self.breadcrumb.setText("Документы")
            return
        if key == "analytics":
            if not can_view_analytics(self.user.role):
                show_error(self, "Доступ запрещён", "Аналитика доступна руководителю организации.")
                return
            page = self._get_page(
                "analytics", lambda: AnalyticsPage(self.db, audit=self._audit)
            )
            self.stack.setCurrentWidget(page)
            self.breadcrumb.setText("Аналитика · Дашборды")
            return
        if key == "users":
            self._open_users()
            return
        if key == "audit":
            self._open_audit()

    def _open_audit(self) -> None:
        if not can_manage_users(self.user.role):
            show_error(self, "Доступ запрещён",
                       "Журнал действий доступен только администратору.")
            return
        AuditDialog(self.auth, parent=self).exec()

    def open_table(self, table: str) -> None:
        if table not in self.meta or not can_view_table(self.user.role, table):
            return
        page = self._get_page(
            f"table:{table}",
            lambda: TablePage(self.db, self.meta[table], self.user.role,
                              audit=self._audit),
        )
        page.related_requested.connect(self.open_table)
        self.stack.setCurrentWidget(page)
        self.breadcrumb.setText(self.meta[table].title)

    def _get_page(self, key: str, factory: Callable[[], QWidget]) -> QWidget:
        if key not in self.pages:
            try:
                page = factory()
            except Exception as exc:  # noqa: BLE001
                show_error(self, "Ошибка", friendly_db_error(exc))
                raise
            self.pages[key] = page
            self.stack.addWidget(page)
        return self.pages[key]

    def _refresh_current(self) -> None:
        page = self.stack.currentWidget()
        if hasattr(page, "reload"):
            page.reload()
        elif hasattr(page, "refresh"):
            page.refresh()
        elif page is self.home:
            self.home.refresh_stats()

    # ------------------------------------------------------------------
    def _audit(self, action: str, obj: str, record: str, result: str) -> None:
        self.auth.log_action(self.user.id, action, obj, record, result)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self.auth, self.user, on_apply=self._apply_theme, parent=self)
        if dialog.exec() == SettingsDialog.DialogCode.Accepted:
            self._audit("Изменение настроек", "app_data/users.json", "", "OK")

    def _apply_theme(self, theme: str, scale: int) -> None:
        app = QApplication.instance()
        if app:
            apply_theme(app, theme, scale)
        self._style_chrome(palette(theme))
        self._audit("Изменение настроек", "app_data/users.json",
                    f"тема={theme}, масштаб={scale}", "OK")
        self.repaint()

    def _change_password(self) -> None:
        dialog = ChangePasswordDialog(self.auth, self.user, parent=self)
        if dialog.exec() == ChangePasswordDialog.DialogCode.Accepted:
            self._audit("Смена пароля", "Пользователь", str(self.user.id), "OK")

    def _open_users(self) -> None:
        if not can_manage_users(self.user.role):
            show_error(self, "Доступ запрещён",
                       "Управление пользователями доступно только администратору.")
            return
        dialog = UsersDialog(self.auth, self.user, audit=self._audit, parent=self)
        dialog.exec()

    def _open_help(self) -> None:
        HelpDialog(self).exec()

    def _open_about(self) -> None:
        AboutDialog(self).exec()

    # ------------------------------------------------------------------
    def _logout(self) -> None:
        self._audit("Выход из системы", "Пользователь", str(self.user.id), "OK")
        self.logout_requested.emit()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._allow_close:
            event.accept()
            return
        answer = QMessageBox.question(
            self, "Завершение работы", "Закрыть приложение?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._audit("Выход из приложения", "Пользователь", str(self.user.id), "OK")
            event.accept()
            self.closed_by_user.emit()
        else:
            event.ignore()
