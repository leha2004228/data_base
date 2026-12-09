# -*- coding: utf-8 -*-
"""Раздел «Аналитика»: дашборды с диаграммами на matplotlib."""
from __future__ import annotations

import csv

from datetime import date
from typing import Any, Callable, Sequence

import matplotlib

matplotlib.use("QtAgg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from PyQt6.QtCore import QDate, QTimer, Qt  # noqa: E402
from PyQt6.QtWidgets import (  # noqa: E402
    QComboBox, QDateEdit, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QSizePolicy, QTabWidget, QVBoxLayout, QWidget,
)

from .db import Database  # noqa: E402
from .utils import show_error, show_info  # noqa: E402

plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.unicode_minus"] = False

ACCENT = "#2563eb"
ACCENT2 = "#16a34a"
ACCENT3 = "#f59e0b"
ACCENT4 = "#dc2626"
PALETTE = ["#2563eb", "#16a34a", "#f59e0b", "#dc2626", "#8b5cf6",
           "#0ea5e9", "#84cc16", "#f97316", "#14b8a6", "#64748b"]


def fmt_num(value: float) -> str:
    value = float(value or 0)
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f} млн"
    if abs(value) >= 1_000:
        return f"{value:,.0f}".replace(",", " ")
    if abs(value) >= 1:
        return f"{value:.0f}"
    return f"{value:.2f}"


def fmt_money(value: float) -> str:
    text = f"{float(value or 0):,.0f}".replace(",", " ")
    return text + " ₽"


class ChartPanel(QFrame):
    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setStyleSheet(
            "#Card { background-color: #ffffff; border: 1px solid #d5dbe5; border-radius: 10px; }"
            "#Card QLabel { background: transparent; border: none; }"
            "#Card QPushButton { padding: 4px 10px; font-size: 8pt; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 8, 8)
        header = QHBoxLayout()
        self.title = QLabel(title)
        self.title.setStyleSheet("font-weight: 700; font-size: 10pt; color: #1f2937;")
        header.addWidget(self.title)
        header.addStretch(1)
        self.btn_export = QPushButton("Экспорт")
        self.btn_export.setProperty("flat", True)
        self.btn_export.setToolTip("Сохранить диаграмму в PNG или PDF")
        self.btn_export.clicked.connect(self.export_chart)
        header.addWidget(self.btn_export)
        layout.addLayout(header)
        self.figure = Figure(figsize=(4.6, 2.9), dpi=100, facecolor="#ffffff")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumSize(280, 180)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.ax = self.figure.add_subplot(111)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)
        self.toolbar.setMaximumHeight(30)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas, 1)
        self._empty()

    # ------------------------------------------------------------------
    def _prepare(self, title: str) -> None:
        self.ax.clear()
        self.ax.set_facecolor("#ffffff")
        self.ax.set_title(title, fontsize=10, fontweight="bold", color="#1f2937", pad=8)
        self.ax.tick_params(axis="both", labelsize=8, colors="#374151")
        for spine in ("top", "right"):
            self.ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            self.ax.spines[spine].set_color("#cbd5e1")

    def _empty(self) -> None:
        self.ax.clear()
        self.ax.set_axis_off()
        self.ax.text(0.5, 0.5, "Нет данных", ha="center", va="center",
                     fontsize=11, color="#9ca3af", transform=self.ax.transAxes)
        self.canvas.draw_idle()

    def draw_barh(self, items: Sequence[tuple[str, float]], title: str,
                  color: str = ACCENT) -> None:
        items = [(str(label), float(value or 0)) for label, value in items if value is not None]
        if not items:
            self._empty()
            return
        self._prepare(title)
        labels = [item[0] for item in items]
        values = [item[1] for item in items]
        bars = self.ax.barh(labels, values, color=color, height=0.65)
        self.ax.invert_yaxis()
        self.ax.set_xlabel("Значение метрики")
        self.ax.set_ylabel("Категория")
        self.ax.grid(axis="x", color="#e5e7eb", linewidth=0.8)
        self.ax.set_axisbelow(True)
        self.ax.bar_label(bars, labels=[fmt_num(v) for v in values], padding=3, fontsize=7)
        self.figure.tight_layout()
        self.canvas.draw_idle()

    def draw_bar(self, items: Sequence[tuple[str, float]], title: str,
                 color: str = ACCENT, rotate: int = 30) -> None:
        items = [(str(label), float(value or 0)) for label, value in items if value is not None]
        if not items:
            self._empty()
            return
        self._prepare(title)
        labels = [item[0] for item in items]
        values = [item[1] for item in items]
        bars = self.ax.bar(labels, values, color=color, width=0.6)
        self.ax.set_xlabel("Категория")
        self.ax.set_ylabel("Значение метрики")
        self.ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)
        self.ax.set_axisbelow(True)
        self.ax.tick_params(axis="x", rotation=rotate)
        self.ax.bar_label(bars, labels=[fmt_num(v) for v in values], padding=2, fontsize=7)
        self.figure.tight_layout()
        self.canvas.draw_idle()

    def draw_pie(self, items: Sequence[tuple[str, float]], title: str) -> None:
        items = [(str(label), float(value or 0)) for label, value in items if value]
        if not items:
            self._empty()
            return
        self._prepare(title)
        labels = [item[0] for item in items]
        values = [item[1] for item in items]
        wedges, _texts, autotexts = self.ax.pie(
            values, autopct="%1.0f%%", startangle=90,
            colors=PALETTE[: len(values)], textprops={"fontsize": 8, "color": "#1f2937"},
            wedgeprops={"edgecolor": "white", "linewidth": 1.5},
        )
        for text in autotexts:
            text.set_fontsize(7)
        self.ax.legend(wedges, labels, loc="center left", bbox_to_anchor=(0.96, 0.5),
                       fontsize=7, frameon=False)
        self.ax.set_aspect("equal")
        self.figure.tight_layout()
        self.canvas.draw_idle()

    def draw_line(self, labels: Sequence[str], values: Sequence[float], title: str,
                  color: str = ACCENT2) -> None:
        if not values:
            self._empty()
            return
        self._prepare(title)
        self.ax.plot(list(labels), [float(v or 0) for v in values], marker="o",
                     color=color, linewidth=2, markersize=4)
        self.ax.fill_between(range(len(values)), [float(v or 0) for v in values],
                             color=color, alpha=0.12)
        self.ax.set_xticks(range(len(labels)))
        self.ax.set_xticklabels(list(labels), rotation=30, ha="right")
        self.ax.set_xlabel("Период")
        self.ax.set_ylabel("Значение метрики")
        self.ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)
        self.ax.set_axisbelow(True)
        self.figure.tight_layout()
        self.canvas.draw_idle()

    def draw_grouped(self, labels: Sequence[str], series: dict[str, list[float]],
                     title: str) -> None:
        if not labels:
            self._empty()
            return
        self._prepare(title)
        count = len(series)
        width = 0.8 / max(count, 1)
        positions = list(range(len(labels)))
        colors = [ACCENT, ACCENT3, ACCENT2, ACCENT4]
        for index, (name, values) in enumerate(series.items()):
            offset = (index - (count - 1) / 2) * width
            bars = self.ax.bar([p + offset for p in positions],
                               [float(v or 0) for v in values],
                               width=width, label=name, color=colors[index % len(colors)])
            self.ax.bar_label(bars, labels=[fmt_num(v) for v in values], padding=1, fontsize=6)
        self.ax.set_xticks(positions)
        self.ax.set_xticklabels(list(labels), rotation=25, ha="right")
        self.ax.set_xlabel("Категория")
        self.ax.set_ylabel("Значение метрики")
        self.ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)
        self.ax.set_axisbelow(True)
        self.ax.legend(fontsize=7, frameon=False, loc="upper right")
        self.figure.tight_layout()
        self.canvas.draw_idle()

    def export_chart(self) -> None:
        path, selected_filter = QFileDialog.getSaveFileName(
            self, "Экспорт диаграммы", f"{self.title.text()}.png",
            "PNG (*.png);;PDF (*.pdf)"
        )
        if not path:
            return
        suffix = ".pdf" if "PDF" in selected_filter else ".png"
        if not path.lower().endswith((".png", ".pdf")):
            path += suffix
        try:
            self.figure.savefig(path, dpi=160, bbox_inches="tight", facecolor="#ffffff")
        except Exception as exc:  # noqa: BLE001
            show_error(self, "Ошибка экспорта", str(exc))
            return
        show_info(self, "Экспорт", f"Диаграмма сохранена:\n{path}")


class KpiCard(QFrame):
    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setStyleSheet(
            "#Card { background-color: #ffffff; border: 1px solid #d5dbe5; border-radius: 10px; }"
            "#Card QLabel { background: transparent; border: none; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        self.value_label = QLabel("—")
        self.value_label.setStyleSheet("font-size: 19pt; font-weight: 800; color: #1d4ed8;")
        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("font-size: 8.5pt; color: #6b7280;")
        self.title_label.setWordWrap(True)
        layout.addWidget(self.value_label)
        layout.addWidget(self.title_label)

    def set_value(self, value: Any) -> None:
        self.value_label.setText(str(value))


class AnalyticsPage(QWidget):
    def __init__(self, database: Database, parent: QWidget | None = None,
                 audit: Callable[[str, str, str, str], None] | None = None) -> None:
        super().__init__(parent)
        self.db = database
        self.audit = audit
        self.tabs = QTabWidget()
        self._responsive_grids = []
        self._compact_columns = None
        self._kpi_grid = None
        self._kpi_cards = []
        self._header_grid = None
        self._build_ui()
        self.object_combo.currentIndexChanged.connect(lambda _index: self._schedule_filter_refresh())
        self.date_from.dateChanged.connect(lambda _date: self._schedule_filter_refresh())
        self.date_to.dateChanged.connect(lambda _date: self._schedule_filter_refresh())
        self.filter_refresh_timer = QTimer(self)
        self.filter_refresh_timer.setSingleShot(True)
        self.filter_refresh_timer.timeout.connect(self._refresh_automatically)
        self.live_refresh_timer = QTimer(self)
        self.live_refresh_timer.setInterval(15_000)
        self.live_refresh_timer.timeout.connect(self._refresh_automatically)
        self.refresh()
        self._has_been_shown = False

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self._header_grid = QGridLayout()
        self.header_title = QLabel("Аналитика и дашборды")
        self.header_title.setObjectName("Section")
        self.object_label = QLabel("Объект:")
        self.object_combo = QComboBox()
        self.object_combo.setMinimumWidth(220)
        self.date_from_label = QLabel("с:")
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("dd.MM.yyyy")
        self.date_from.setDate(QDate(2024, 1, 1))
        self.date_to_label = QLabel("по:")
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("dd.MM.yyyy")
        self.date_to.setDate(QDate.currentDate())
        self.btn_refresh = QPushButton("Обновить")
        self._layout_header(compact=False)
        layout.addLayout(self._header_grid)

        hint = QLabel(
            "Период используется в сводках заявок, поступлений и записей работ. "
            "Фильтр объекта применяется к строительным объектам и заявкам на материалы. "
            "Поступления показаны по организации: схема БД не связывает их с объектом. "
            "Фактические объёмы выполненных работ в текущей схеме не хранятся. "
            "Кнопка «Экспорт» сохраняет диаграмму в PNG или PDF. Дашборд обновляется автоматически раз в 15 секунд; фильтры применяются после изменения."
        )
        hint.setObjectName("Subtitle")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.status_label = QLabel("")
        self.status_label.setObjectName("Subtitle")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        layout.addWidget(self.tabs, 1)
        self.btn_refresh.clicked.connect(lambda _checked=False: self.refresh(show_errors=True))

        # --- Обзор ----------------------------------------------------
        overview = QWidget()
        overview_layout = QVBoxLayout(overview)
        self._kpi_grid = QGridLayout()
        self.kpi_objects = KpiCard("Строительные объекты")
        self.kpi_workers = KpiCard("Сотрудники")
        self.kpi_contracts = KpiCard("Сумма договоров")
        self.kpi_materials = KpiCard("Оценка поставок по текущим ценам")
        self.kpi_overdue = KpiCard("Завершены позже планового срока")
        self.kpi_supplies = KpiCard("Поставки за период")
        self._kpi_cards = [self.kpi_objects, self.kpi_workers, self.kpi_contracts,
                           self.kpi_materials, self.kpi_overdue, self.kpi_supplies]
        self._layout_kpis(compact=False)
        overview_layout.addLayout(self._kpi_grid)
        grid = QGridLayout()
        self.panel_contracts = ChartPanel("Стоимость строительства объектов")
        self.panel_rods = ChartPanel("Распределение объектов по родам")
        self._register_chart_grid(grid, [self.panel_contracts, self.panel_rods])
        overview_layout.addLayout(grid, 1)
        self.tabs.addTab(self._scrolled(overview), "Обзор")

        # --- Материалы ------------------------------------------------
        materials = QWidget()
        m_layout = QGridLayout(materials)
        self.panel_top_materials = ChartPanel("Топ-10 материалов по стоимости поставок")
        self.panel_plan_fact = ChartPanel("Заявки по объекту и общие поступления")
        self.panel_stock = ChartPanel("Поступления материалов по месяцам")
        self._register_chart_grid(m_layout, [self.panel_top_materials, self.panel_plan_fact, self.panel_stock])
        self.tabs.addTab(self._scrolled(materials), "Материалы")

        # --- Работы ---------------------------------------------------
        works = QWidget()
        w_layout = QGridLayout(works)
        self.panel_works_month = ChartPanel("Записи работ по месяцам")
        self.panel_work_types = ChartPanel("Записи работ по видам")
        self.panel_brigades = ChartPanel("Виды работ, назначенные бригадам")
        self._register_chart_grid(w_layout, [self.panel_works_month, self.panel_work_types, self.panel_brigades])
        self.tabs.addTab(self._scrolled(works), "Работы")

        # --- Персонал -------------------------------------------------
        staff = QWidget()
        s_layout = QGridLayout(staff)
        self.panel_positions = ChartPanel("Сотрудники по должностям")
        self.panel_sex = ChartPanel("Распределение сотрудников по полу")
        self.panel_brigade_size = ChartPanel("Численность бригад")
        self._register_chart_grid(s_layout, [self.panel_positions, self.panel_sex, self.panel_brigade_size])
        self.tabs.addTab(self._scrolled(staff), "Персонал")

        # --- Финансы --------------------------------------------------
        finance = QWidget()
        f_layout = QGridLayout(finance)
        self.panel_finance = ChartPanel("Стоимость договоров и строительства по объектам")
        self.panel_supplies_month = ChartPanel("Стоимость поставок по месяцам")
        self._register_chart_grid(f_layout, [self.panel_finance, self.panel_supplies_month])
        self.tabs.addTab(self._scrolled(finance), "Финансы")

    @staticmethod
    def _clear_layout(layout) -> None:
        while layout.count():
            layout.takeAt(0)

    def _layout_header(self, compact: bool) -> None:
        if self._header_grid is None:
            return
        self._clear_layout(self._header_grid)
        if compact:
            self.object_combo.setMinimumWidth(140)
            self._header_grid.addWidget(self.header_title, 0, 0, 1, 7)
            self._header_grid.addWidget(self.object_label, 1, 0)
            self._header_grid.addWidget(self.object_combo, 1, 1, 1, 2)
            self._header_grid.addWidget(self.date_from_label, 1, 3)
            self._header_grid.addWidget(self.date_from, 1, 4)
            self._header_grid.addWidget(self.date_to_label, 1, 5)
            self._header_grid.addWidget(self.date_to, 1, 6)
            self._header_grid.addWidget(self.btn_refresh, 2, 0, 1, 7, Qt.AlignmentFlag.AlignRight)
        else:
            self.object_combo.setMinimumWidth(220)
            self._header_grid.addWidget(self.header_title, 0, 0)
            self._header_grid.setColumnStretch(1, 1)
            self._header_grid.addWidget(self.object_label, 0, 2)
            self._header_grid.addWidget(self.object_combo, 0, 3)
            self._header_grid.addWidget(self.date_from_label, 0, 4)
            self._header_grid.addWidget(self.date_from, 0, 5)
            self._header_grid.addWidget(self.date_to_label, 0, 6)
            self._header_grid.addWidget(self.date_to, 0, 7)
            self._header_grid.addWidget(self.btn_refresh, 0, 8)

    def _layout_kpis(self, compact: bool) -> None:
        if self._kpi_grid is None:
            return
        self._clear_layout(self._kpi_grid)
        columns = 3 if compact else 6
        for index, card in enumerate(self._kpi_cards):
            self._kpi_grid.addWidget(card, index // columns, index % columns)

    def _register_chart_grid(self, grid: QGridLayout, panels: list[ChartPanel]) -> None:
        self._responsive_grids.append((grid, panels))
        self._place_chart_grid(grid, panels, compact=False)

    @staticmethod
    def _place_chart_grid(grid: QGridLayout, panels: list[ChartPanel], compact: bool) -> None:
        while grid.count():
            grid.takeAt(0)
        if compact:
            for row, panel in enumerate(panels):
                grid.addWidget(panel, row, 0, 1, 2)
            return
        for index, panel in enumerate(panels):
            row, column = divmod(index, 2)
            span = 2 if index == len(panels) - 1 and len(panels) % 2 else 1
            grid.addWidget(panel, row, column, 1, span)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        compact = self.width() < 800
        if compact != self._compact_columns:
            self._compact_columns = compact
            self._layout_header(compact)
            self._layout_kpis(compact)
            for grid, panels in self._responsive_grids:
                self._place_chart_grid(grid, panels, compact)

    @staticmethod
    def _scrolled(widget: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        return scroll

    # ------------------------------------------------------------------
    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.live_refresh_timer.start()
        if self._has_been_shown:
            self._refresh_automatically()
        self._has_been_shown = True

    def hideEvent(self, event) -> None:  # noqa: N802
        self.live_refresh_timer.stop()
        super().hideEvent(event)

    def _schedule_filter_refresh(self) -> None:
        # Debounce rapid date edits to avoid issuing several database queries per change.
        if hasattr(self, "filter_refresh_timer"):
            self.filter_refresh_timer.start(400)

    def _load_objects(self) -> None:
        current = self.object_combo.currentData()
        rows = self.db.query(
            'SELECT "ID", "Название" FROM "Строительный_объект" ORDER BY "Название"'
        )
        self.object_combo.blockSignals(True)
        self.object_combo.clear()
        self.object_combo.addItem("Все объекты", None)
        for row in rows:
            self.object_combo.addItem(row["Название"], row["ID"])
        index = self.object_combo.findData(current)
        self.object_combo.setCurrentIndex(index if index >= 0 else 0)
        self.object_combo.blockSignals(False)

    def _params(self) -> dict[str, Any]:
        return {
            "object_id": self.object_combo.currentData(),
            "date_from": self.date_from.date().toPyDate(),
            "date_to": self.date_to.date().toPyDate(),
        }

    # ------------------------------------------------------------------
    def _refresh_automatically(self) -> None:
        self.refresh(show_errors=False)

    def refresh(self, show_errors: bool = True) -> None:
        self.status_label.clear()
        if self.date_from.date() > self.date_to.date():
            message = "Начало периода не может быть позже его окончания."
            self.status_label.setText(message)
            if show_errors:
                show_error(self, "Проверка периода", message)
            return
        try:
            self._load_objects()
            params = self._params()
            self._refresh_overview(params)
            self._refresh_materials(params)
            self._refresh_works(params)
            self._refresh_staff(params)
            self._refresh_finance(params)
        except Exception as exc:  # noqa: BLE001
            message = f"Не удалось обновить аналитику: {exc}"
            self.status_label.setText(message)
            if show_errors:
                if self.audit:
                    try:
                        self.audit("Ошибка обновления аналитики", "Аналитика", "Дашборд", "ERROR")
                    except Exception:
                        pass
                show_error(self, "Ошибка аналитики", message)

    def _scalar(self, sql: str, params: dict[str, Any]) -> Any:
        row = self.db.query_one(sql, params)
        if not row:
            return 0
        return list(row.values())[0]

    def _refresh_overview(self, params: dict[str, Any]) -> None:
        objects = self._scalar('SELECT count(*) AS c FROM "Строительный_объект"', params)
        workers = self._scalar('SELECT count(*) AS c FROM "Работник"', params)
        contracts = self._scalar('SELECT COALESCE(SUM("Стоимость"),0) AS c FROM "Договор"', params)
        materials = self._scalar(
            '''SELECT COALESCE(SUM(p."Количество" * m."Цена"),0) AS c
               FROM "Поставки_стройматериалов" p
               JOIN "Стройматериалы" m ON m."ID" = p."ID_Стройматериалы"
               WHERE p."Дата" BETWEEN %(date_from)s AND %(date_to)s''',
            params,
        )
        overdue = self._scalar(
            '''SELECT count(*) AS c FROM "Строительный_объект"
               WHERE "Фактическая_дата_окончания" IS NOT NULL
                 AND "Плановая_дата_окончания" IS NOT NULL
                 AND "Фактическая_дата_окончания" > "Плановая_дата_окончания"
                 AND (%(object_id)s IS NULL OR "ID" = %(object_id)s)''',
            params,
        )
        supplies = self._scalar(
            '''SELECT count(*) AS c FROM "Поставки_стройматериалов"
               WHERE "Дата" BETWEEN %(date_from)s AND %(date_to)s''',
            params,
        )
        self.kpi_objects.set_value(f"{objects:,}".replace(",", " "))
        self.kpi_workers.set_value(f"{workers:,}".replace(",", " "))
        self.kpi_contracts.set_value(fmt_money(contracts))
        self.kpi_materials.set_value(fmt_money(materials))
        self.kpi_overdue.set_value(f"{overdue:,}".replace(",", " "))
        self.kpi_supplies.set_value(f"{supplies:,}".replace(",", " "))

        rows = self.db.query(
            '''SELECT "Название", "Стоимость_строительства"
               FROM "Строительный_объект"
               WHERE (%(object_id)s IS NULL OR "ID" = %(object_id)s)
               ORDER BY "Стоимость_строительства" DESC LIMIT 10''',
            params,
        )
        self.panel_contracts.draw_barh(
            [(r["Название"], r["Стоимость_строительства"]) for r in rows],
            "Стоимость строительства, ₽", ACCENT,
        )
        rows = self.db.query(
            '''SELECT COALESCE(r."Название", 'Не указан') AS "Род_объекта",
                      COUNT(*) AS "Количество"
               FROM "Строительный_объект" o
               LEFT JOIN "Род_объекта" r ON r."ID" = o."ID_Род_объекта"
               WHERE (%(object_id)s IS NULL OR o."ID" = %(object_id)s)
               GROUP BY 1 ORDER BY 2 DESC''',
            params,
        )
        self.panel_rods.draw_pie(
            [(r["Род_объекта"], r["Количество"]) for r in rows],
            "Количество объектов по родам",
        )

    def _refresh_materials(self, params: dict[str, Any]) -> None:
        rows = self.db.query(
            '''SELECT m."Название", SUM(p."Количество" * m."Цена") AS total
               FROM "Поставки_стройматериалов" p
               JOIN "Стройматериалы" m ON m."ID" = p."ID_Стройматериалы"
               WHERE p."Дата" BETWEEN %(date_from)s AND %(date_to)s
               GROUP BY m."Название"
               ORDER BY total DESC LIMIT 10''',
            params,
        )
        self.panel_top_materials.draw_barh(
            [(r["Название"], r["total"]) for r in rows],
            "Оценка по текущим ценам, ₽", ACCENT2
        )

        rows = self.db.query(
            '''WITH plan AS (
                   SELECT m."Название", COALESCE(SUM(z."Количество"),0) AS qty
                   FROM "Стройматериалы_для_заявки" z
                   JOIN "Стройматериалы" m ON m."ID" = z."ID_Стройматериалы"
                   JOIN "Заявка" a ON a."ID" = z."ID_Заявки"
                   WHERE z."Дата" BETWEEN %(date_from)s AND %(date_to)s
                     AND (%(object_id)s IS NULL OR a."ID_Строительный_объект" = %(object_id)s)
                   GROUP BY m."Название"
               ), fact AS (
                   SELECT m."Название", COALESCE(SUM(p."Количество"),0) AS qty
                   FROM "Поставки_стройматериалов" p
                   JOIN "Стройматериалы" m ON m."ID" = p."ID_Стройматериалы"
                   WHERE p."Дата" BETWEEN %(date_from)s AND %(date_to)s
                   GROUP BY m."Название"
               )
               SELECT COALESCE(plan."Название", fact."Название") AS "Название",
                      COALESCE(plan.qty, 0) AS plan_qty,
                      COALESCE(fact.qty, 0) AS fact_qty
               FROM plan FULL JOIN fact ON fact."Название" = plan."Название"
               ORDER BY GREATEST(COALESCE(plan.qty,0), COALESCE(fact.qty,0)) DESC
               LIMIT 10''',
            params,
        )
        labels = [r["Название"] for r in rows]
        self.panel_plan_fact.draw_grouped(
            labels,
            {"Заявлено": [float(r["plan_qty"]) for r in rows],
             "Поставлено": [float(r["fact_qty"]) for r in rows]},
            ("Заявки выбранного объекта / поступления организации, ед."
             if params["object_id"] is not None
             else "Заявки и поступления организации, ед."),
        )

        rows = self.db.query(
            '''SELECT date_trunc('month', "Дата")::date AS month,
                      COALESCE(SUM("Количество"),0) AS qty
               FROM "Поставки_стройматериалов"
               WHERE "Дата" BETWEEN %(date_from)s AND %(date_to)s
               GROUP BY 1 ORDER BY 1''',
            params,
        )
        labels = [r["month"].strftime("%m.%Y") for r in rows]
        self.panel_stock.draw_line(
            labels, [float(r["qty"]) for r in rows], "Поступило материалов, ед.", ACCENT
        )

    def _refresh_works(self, params: dict[str, Any]) -> None:
        rows = self.db.query(
            '''SELECT date_trunc('month', "Дата")::date AS month, COUNT(*) AS cnt
               FROM "Работы"
               WHERE "Дата" BETWEEN %(date_from)s AND %(date_to)s
               GROUP BY 1 ORDER BY 1''',
            params,
        )
        labels = [r["month"].strftime("%m.%Y") for r in rows]
        self.panel_works_month.draw_line(labels, [float(r["cnt"]) for r in rows],
                                         "Зарегистрированные записи работ")

        rows = self.db.query(
            '''SELECT "Название_работы" AS "Название", COUNT(*) AS cnt
               FROM "Работы"
               WHERE "Дата" BETWEEN %(date_from)s AND %(date_to)s
               GROUP BY "Название_работы" ORDER BY cnt DESC LIMIT 12''',
            params,
        )
        self.panel_work_types.draw_bar(
            [(r["Название"], r["cnt"]) for r in rows], "Записи работ по видам", ACCENT4
        )

        rows = self.db.query(
            '''SELECT b."Название", COUNT(rb."ID_Работы") AS cnt
               FROM "Бригада" b
               LEFT JOIN "Работы_бригад" rb ON rb."ID_Бригада" = b."ID"
               GROUP BY b."Название" ORDER BY cnt DESC'''
        )
        self.panel_brigades.draw_barh(
            [(r["Название"], r["cnt"]) for r in rows], "Назначено видов работ", ACCENT3
        )

    def _refresh_staff(self, params: dict[str, Any]) -> None:
        rows = self.db.query(
            '''SELECT d."Название", COUNT(r."ID") AS cnt
               FROM "Должность" d
               LEFT JOIN "Работник" r ON r."ID_Должность" = d."ID"
               GROUP BY d."Название" HAVING COUNT(r."ID") > 0
               ORDER BY cnt DESC'''
        )
        self.panel_positions.draw_barh(
            [(r["Название"], r["cnt"]) for r in rows], "Численность по должностям", ACCENT
        )
        rows = self.db.query(
            'SELECT "Пол", COUNT(*) AS cnt FROM "Работник" GROUP BY "Пол"'
        )
        self.panel_sex.draw_pie(
            [(r["Пол"] or "Не указан", r["cnt"]) for r in rows], "Сотрудники по полу"
        )
        rows = self.db.query(
            '''SELECT b."Название", COUNT(rb."ID_Работник") AS cnt
               FROM "Бригада" b
               LEFT JOIN "Работники_в_бригадах" rb ON rb."ID_Бригада" = b."ID"
               GROUP BY b."Название" ORDER BY b."Название"'''
        )
        self.panel_brigade_size.draw_bar(
            [(r["Название"].replace("Бригада ", "№"), r["cnt"]) for r in rows],
            "Численность бригад", ACCENT2, rotate=40,
        )

    def _refresh_finance(self, params: dict[str, Any]) -> None:
        rows = self.db.query(
            '''SELECT o."Название" AS "Объект",
                      COALESCE(d."Стоимость", 0) AS contract,
                      COALESCE(o."Стоимость_строительства", 0) AS build
               FROM "Строительный_объект" o
               LEFT JOIN "Договор" d ON d."ID" = o."ID_Договор"
               WHERE (%(object_id)s IS NULL OR o."ID" = %(object_id)s)
               ORDER BY contract DESC LIMIT 10''',
            params,
        )
        labels = [r["Объект"] for r in rows]
        self.panel_finance.draw_grouped(
            labels,
            {
                "Договор": [float(r["contract"]) for r in rows],
                "Строительство": [float(r["build"]) for r in rows],
            },
            "Стоимость договоров и строительства по объектам, ₽",
        )
        rows = self.db.query(
            '''SELECT date_trunc('month', p."Дата")::date AS month,
                      COALESCE(SUM(p."Количество" * m."Цена"),0) AS total
               FROM "Поставки_стройматериалов" p
               JOIN "Стройматериалы" m ON m."ID" = p."ID_Стройматериалы"
               WHERE p."Дата" BETWEEN %(date_from)s AND %(date_to)s
               GROUP BY 1 ORDER BY 1''',
            params,
        )
        labels = [r["month"].strftime("%m.%Y") for r in rows]
        self.panel_supplies_month.draw_line(
            labels, [float(r["total"]) for r in rows],
            "Оценка поставок по текущим ценам, ₽", ACCENT3
        )

