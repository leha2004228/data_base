# -*- coding: utf-8 -*-
"""Точка входа приложения."""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from app.auth import AuthService  # noqa: E402
from app.config import APP_NAME, APP_VERSION  # noqa: E402
from app.db import Database, DatabaseError  # noqa: E402
from app.login import InitialAdminDialog, LoginDialog  # noqa: E402
from app.main_window import MainWindow  # noqa: E402
from app.theme import apply_theme  # noqa: E402


class ApplicationController:
    def __init__(self, app: QApplication, database: Database) -> None:
        self.app = app
        self.db = database
        self.auth = AuthService(database)
        self.login: LoginDialog | None = None
        self.window: MainWindow | None = None

    def start(self) -> bool:
        try:
            self.db.connect()
        except DatabaseError as exc:
            QMessageBox.critical(None, "Ошибка подключения к базе данных", str(exc))
            return False
        if self.auth.count_users() == 0:
            setup = InitialAdminDialog(self.auth)
            if setup.exec() != InitialAdminDialog.DialogCode.Accepted:
                return False
        self.show_login()
        return True

    # ------------------------------------------------------------------
    def show_login(self) -> None:
        self.login = LoginDialog(self.db, self.auth)
        self.login.accepted.connect(self._on_login)
        self.login.rejected.connect(self._quit)
        self.login.show()
        self.login.raise_()
        self.login.activateWindow()

    def _on_login(self) -> None:
        assert self.login is not None and self.login.user is not None
        user = self.login.user
        apply_theme(self.app, user.theme, user.font_scale)
        window = MainWindow(self.db, user)
        window.logout_requested.connect(self._on_logout)
        window.closed_by_user.connect(self._quit)
        self.window = window
        window.show()
        window.raise_()
        login = self.login
        self.login = None
        login.close()
        login.deleteLater()

    def _on_logout(self) -> None:
        assert self.window is not None
        window = self.window
        window._allow_close = True  # noqa: SLF001
        apply_theme(self.app, "light", 100)
        self.window = None
        self.show_login()
        window.close()
        window.deleteLater()

    def _quit(self) -> None:
        if self.window is not None:
            self.window._allow_close = True  # noqa: SLF001
            self.window.close()
        self.app.quit()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("НГТУ, кафедра АСУ")
    apply_theme(app, "light", 100)

    database = Database()
    controller = ApplicationController(app, database)
    if not controller.start():
        return 1
    app.aboutToQuit.connect(database.close)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
