"""
Главное окно сервера преподавателя, диалоги запуска контроля и истории попыток
в стиле «Инженерное КБ».
"""

import os
import sys
import json
from datetime import datetime

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QMessageBox, QComboBox, QDialog, QAbstractItemView,
    QSizePolicy, QSplitter, QLineEdit, QListWidget, QListWidgetItem,
    QScrollArea, QFrame
)
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QFont, QColor, QCursor


def _setup_paths():
    if hasattr(sys, "_MEIPASS"):
        base = sys._MEIPASS
        for candidate in (os.path.join(base, "shared"), base):
            if os.path.isdir(candidate) and candidate not in sys.path:
                sys.path.insert(0, candidate)
    else:
        current = os.path.dirname(os.path.abspath(__file__))
        root = os.path.abspath(os.path.join(current, "..", ".."))
        shared = os.path.join(root, "shared")
        server_logic = os.path.join(root, "server", "logic")
        for p in [shared, server_logic]:
            if p not in sys.path:
                sys.path.insert(0, p)


_setup_paths()

from config import (  # noqa: E402
    STUDENT_TIMEOUT, CONNECTION_TIMEOUT,
    QUIZ_MIN_QUESTIONS, QUIZ_MAX_QUESTIONS, QUIZ_PERCENT,
    SCORE_PER_QUESTION,
)
from admin_config import resolve_data_dir, load_settings  # noqa: E402
from database import Database  # noqa: E402
from broadcast import Broadcaster  # noqa: E402

DATA_PATH = resolve_data_dir("server")

from styles import (  # noqa: E402
    COLOR_PRIMARY, COLOR_PRIMARY_DARK,
    COLOR_PRIMARY_PALE, COLOR_BG_MAIN, COLOR_CHROME, COLOR_CARD_BG, COLOR_CARD_BG_ALT,
    COLOR_BORDER, COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED, COLOR_TEXT_LIGHT,
    COLOR_SUCCESS, COLOR_SUCCESS_BG, COLOR_WARNING, COLOR_WARNING_BG,
    COLOR_DANGER, COLOR_DANGER_BG,
    FONT_DISPLAY, FONT_MONO,
    BTN_PRIMARY_STYLE, BTN_SECONDARY_STYLE, BTN_DANGER_STYLE,
    make_badge_html, svg_icon, svg_pixmap
)

STATUS_LABELS = {
    "waiting": "Ожидает",
    "in_progress": "В процессе",
    "finished": "Завершил",
    "interrupted": "Прервано",
}

STATUS_COLORS = {
    "waiting": COLOR_TEXT_MUTED,
    "in_progress": COLOR_WARNING,
    "finished": COLOR_SUCCESS,
    "interrupted": COLOR_DANGER,
}

STATUS_BGS = {
    "waiting": COLOR_CARD_BG_ALT,
    "in_progress": COLOR_WARNING_BG,
    "finished": COLOR_SUCCESS_BG,
    "interrupted": COLOR_DANGER_BG,
}

_DARK_TABLE_HEADER_QSS = f"""
QHeaderView::section {{
    background-color: {COLOR_PRIMARY_DARK};
    color: {COLOR_TEXT_LIGHT};
    padding: 9px 10px;
    border: none;
    border-right: 1px solid #2F312E;
    font-family: {FONT_MONO};
    font-weight: 700;
    font-size: 11px;
}}
"""


def _add_formula_strip(parent_layout, title_text: str, right_text: str) -> QLabel:
    """Создаёт стандартную верхнюю формулярную полосу окна/диалога."""
    strip = QFrame()
    strip.setFixedHeight(38)
    strip.setStyleSheet(
        f"background-color: {COLOR_CHROME}; "
        f"border: none; border-bottom: 1.5px solid {COLOR_PRIMARY_DARK};"
    )
    lay = QHBoxLayout(strip)
    lay.setContentsMargins(18, 0, 18, 0)
    lay.setSpacing(10)

    bar = QFrame()
    bar.setFixedSize(7, 16)
    bar.setStyleSheet(f"background-color: {COLOR_PRIMARY}; border: none;")
    lay.addWidget(bar)

    left_lbl = QLabel(title_text)
    left_lbl.setStyleSheet(
        f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
        f"color: {COLOR_PRIMARY_DARK}; border: none;"
    )
    lay.addWidget(left_lbl)
    lay.addStretch()

    right_lbl = QLabel(right_text)
    right_lbl.setStyleSheet(
        f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
        f"color: {COLOR_SUCCESS}; border: none;"
    )
    lay.addWidget(right_lbl)
    parent_layout.addWidget(strip)
    return right_lbl


_stations_cache = None
_stations_cache_key = None


def _load_stations():
    global _stations_cache, _stations_cache_key
    path = os.path.join(DATA_PATH, "stations.json")
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = None
    key = (path, mtime)
    if _stations_cache is not None and _stations_cache_key == key:
        return _stations_cache
    with open(path, "r", encoding="utf-8") as f:
        _stations_cache = json.load(f)
    _stations_cache_key = key
    return _stations_cache


def _calculate_question_count(total):
    settings = load_settings(DATA_PATH)
    calc = round(settings["quiz_percent"] * total)
    count = max(settings["quiz_min_questions"], min(settings["quiz_max_questions"], calc))
    if count > total:
        count = total
    return count


def _grade_color(grade):
    if grade >= 4:
        return COLOR_SUCCESS
    if grade == 3:
        return COLOR_WARNING
    return COLOR_DANGER


def _fmt_time(seconds):
    if seconds is None or seconds < 0:
        seconds = 0
    m = seconds // 60
    s = seconds % 60
    return f"{m:02d}:{s:02d}"


class KpiCard(QFrame):
    """Информационная карточка метрики с цветовой планкой для преподавателя."""

    def __init__(
        self,
        title,
        initial_value="0",
        bg_color=COLOR_CARD_BG,
        parent=None,
        *,
        accent_color=COLOR_PRIMARY_DARK,
    ):
        super().__init__(parent)
        self.setMinimumHeight(82)
        self.setStyleSheet(f"""
            QFrame#KpiCard {{
                background-color: {bg_color};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        self.setObjectName("KpiCard")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        bar = QFrame()
        bar.setFixedWidth(5)
        bar.setStyleSheet(f"background-color: {accent_color}; border: none;")
        outer.addWidget(bar)

        layout = QVBoxLayout()
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(3)

        self.title_lbl = QLabel(title.upper())
        self.title_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 10px; font-weight: 700; "
            f"color: {COLOR_TEXT_MUTED}; border: none; background: transparent;"
        )
        layout.addWidget(self.title_lbl)

        self.value_lbl = QLabel(initial_value)
        self.value_lbl.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 26px; font-weight: 700; "
            f"color: {accent_color}; border: none; background: transparent;"
        )
        layout.addWidget(self.value_lbl)
        outer.addLayout(layout, 1)

    def set_value(self, val):
        self.value_lbl.setText(str(val))


class StartQuizDialog(QDialog):
    """Модальный диалог выбора тематики и списка станций перед запуском контроля."""

    SIZE_MULTI = (640, 720)
    SIZE_SMALL = (540, 340)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Настройка и запуск контроля знаний")
        self.setFixedSize(*self.SIZE_SMALL)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        _add_formula_strip(root, "НАСТРОЙКА И ЗАПУСК КОНТРОЛЯ ЗНАНИЙ", "НОВЫЙ БИЛЕТ")

        layout = QVBoxLayout()
        layout.setContentsMargins(24, 18, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Параметры нового билета")
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 20px; font-weight: 700;"
        )
        layout.addWidget(title)

        topic_lbl = QLabel("Тематика контроля:")
        topic_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        layout.addWidget(topic_lbl)

        self.topic_combo = QComboBox()
        cam_ico = svg_icon("camera", color=COLOR_PRIMARY, size=16)
        radar_ico = svg_icon("radar", color=COLOR_PRIMARY_DARK, size=16)
        dish_ico = svg_icon("dish", color=COLOR_PRIMARY_DARK, size=16)
        book_ico = svg_icon("book", color=COLOR_PRIMARY, size=16)

        self.topic_combo.addItem(book_ico, "Несколько станций (случайно)", "multi")
        self.topic_combo.addItem(radar_ico, "Все радиорелейные станции", "radio")
        self.topic_combo.addItem(dish_ico, "Все спутниковые станции", "satellite")
        self.topic_combo.addItem(book_ico, "Все станции комплекса", "all")
        self.topic_combo.addItem(cam_ico, "Фото — все станции", "photo_all")
        self.topic_combo.addItem(cam_ico, "Фото — радиорелейные", "photo_radio")
        self.topic_combo.addItem(cam_ico, "Фото — спутниковые", "photo_satellite")
        self.topic_combo.setIconSize(QSize(16, 16))
        self.topic_combo.setMinimumHeight(42)
        self.topic_combo.currentIndexChanged.connect(self._on_topic_changed)
        layout.addWidget(self.topic_combo)

        self.multi_widget = QWidget()
        multi_layout = QVBoxLayout(self.multi_widget)
        multi_layout.setContentsMargins(0, 4, 0, 0)
        multi_layout.setSpacing(8)

        self.stations_label = QLabel("Выберите станции для случайной выборки:")
        self.stations_label.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};"
        )
        multi_layout.addWidget(self.stations_label)

        self.select_all_btn = QPushButton("Выбрать все / Снять все")
        self.select_all_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.select_all_btn.setMinimumHeight(36)
        self.select_all_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        self.select_all_btn.clicked.connect(self._toggle_all)
        multi_layout.addWidget(self.select_all_btn, 0, Qt.AlignLeft)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet(
            f"QScrollArea {{ border: 1.5px solid {COLOR_PRIMARY_DARK}; "
            f"border-radius: 3px; background-color: {COLOR_CARD_BG}; }}"
        )

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet(
            f"QListWidget {{ border: none; padding: 6px; background-color: {COLOR_CARD_BG}; }}"
        )

        try:
            self.stations = _load_stations()
        except Exception:
            self.stations = []

        for s in self.stations:
            item = QListWidgetItem(s["name"])
            item.setData(Qt.UserRole, s["id"])
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self.list_widget.addItem(item)

        self.scroll.setWidget(self.list_widget)
        multi_layout.addWidget(self.scroll, 1)

        self.hint = QLabel(
            "Каждому подключенному курсанту будет назначен случайный вариант из выбранных."
        )
        self.hint.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px;")
        self.hint.setWordWrap(True)
        multi_layout.addWidget(self.hint)

        layout.addWidget(self.multi_widget, 1)
        layout.addStretch()

        btns = QHBoxLayout()
        btns.setSpacing(12)

        cancel_btn = QPushButton("Отмена")
        cancel_btn.setCursor(QCursor(Qt.PointingHandCursor))
        cancel_btn.setMinimumHeight(44)
        cancel_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn, 1)

        ok_btn = QPushButton("Начать контроль  →")
        ok_btn.setCursor(QCursor(Qt.PointingHandCursor))
        ok_btn.setMinimumHeight(44)
        ok_btn.setStyleSheet(BTN_PRIMARY_STYLE)
        ok_btn.clicked.connect(self.accept)
        btns.addWidget(ok_btn, 2)

        layout.addLayout(btns)
        root.addLayout(layout)
        self._on_topic_changed()

    def _on_topic_changed(self):
        topic = self.topic_combo.currentData()
        is_multi = (topic == "multi")
        self.multi_widget.setVisible(is_multi)
        if is_multi:
            self.setFixedSize(*self.SIZE_MULTI)
        else:
            self.setFixedSize(*self.SIZE_SMALL)

    def _toggle_all(self):
        any_unchecked = any(
            self.list_widget.item(i).checkState() == Qt.Unchecked
            for i in range(self.list_widget.count())
        )
        new_state = Qt.Checked if any_unchecked else Qt.Unchecked
        for i in range(self.list_widget.count()):
            self.list_widget.item(i).setCheckState(new_state)

    def get_choice(self):
        topic = self.topic_combo.currentData()
        if topic == "multi":
            selected_ids = [
                self.list_widget.item(i).data(Qt.UserRole)
                for i in range(self.list_widget.count())
                if self.list_widget.item(i).checkState() == Qt.Checked
            ]
            return {"topic": topic, "station_ids": selected_ids}
        return {"topic": topic, "station_ids": []}


class HistoryDialog(QDialog):
    """Окно просмотра архива всех попыток курсанта."""

    def __init__(self, fio, group_name, history, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"История попыток: {fio}")
        self.resize(840, 540)
        self.setMinimumSize(680, 440)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        _add_formula_strip(root, f"ИСТОРИЯ ПОПЫТОК: {fio.upper()}", f"ГРУППА: {group_name}")

        layout = QVBoxLayout()
        layout.setContentsMargins(24, 18, 24, 20)
        layout.setSpacing(14)

        header = QLabel(f"Протокол попыток — {fio} (Группа: {group_name})")
        header.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 19px; font-weight: 700;"
        )
        layout.addWidget(header)

        table = QTableWidget()
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels([
            "#", "Дата и время", "Станция", "Баллы", "Оценка", "Время"
        ])
        table.setRowCount(len(history))
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(38)

        hdr = table.horizontalHeader()
        hdr.setStyleSheet(_DARK_TABLE_HEADER_QSS)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        table.setColumnWidth(0, 44)
        table.setColumnWidth(3, 100)
        table.setColumnWidth(4, 90)
        table.setColumnWidth(5, 90)

        for i, attempt in enumerate(history):
            idx_item = QTableWidgetItem(str(i + 1))
            idx_item.setTextAlignment(Qt.AlignCenter)
            table.setItem(i, 0, idx_item)

            table.setItem(i, 1, QTableWidgetItem(attempt.get("finished_at", "")))
            table.setItem(i, 2, QTableWidgetItem(attempt.get("station_name", "")))

            pts_item = QTableWidgetItem(
                f"{attempt.get('correct_count', 0)} / {attempt.get('question_count', 0)}"
            )
            pts_item.setTextAlignment(Qt.AlignCenter)
            table.setItem(i, 3, pts_item)

            grade = attempt.get("grade", 0)
            grade_item = QTableWidgetItem(str(grade) if grade else "—")
            grade_item.setTextAlignment(Qt.AlignCenter)
            f = QFont()
            f.setBold(True)
            grade_item.setFont(f)
            grade_item.setForeground(QColor(_grade_color(grade)))
            table.setItem(i, 4, grade_item)

            duration = attempt.get("duration", 0)
            dur_item = QTableWidgetItem(_fmt_time(duration))
            dur_item.setTextAlignment(Qt.AlignCenter)
            table.setItem(i, 5, dur_item)

        layout.addWidget(table, 1)

        close_btn = QPushButton("Закрыть")
        close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        close_btn.setMinimumHeight(42)
        close_btn.setMinimumWidth(180)
        close_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, 0, Qt.AlignCenter)

        root.addLayout(layout)


class ServerWindow(QMainWindow):
    """Пульт преподавателя для проведения сетевого контроля и мониторинга."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Рабочее место преподавателя — Сервер контроля skrss")
        self.resize(1360, 860)
        self.setMinimumSize(1080, 680)
        self.setStyleSheet(f"QMainWindow {{ background-color: {COLOR_BG_MAIN}; }}")

        self.db = Database()
        self.db.stop_all_active_quizzes()
        self.broadcaster = Broadcaster()
        self.broadcaster.start()

        info = self.broadcaster.get_info()
        self.server_ip = info["ip"]
        self.server_port = info["port"]

        self.filter_text = ""

        self.init_ui()

        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh_all)
        self.timer.start(1000)

        self.refresh_all()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        _add_formula_strip(
            root,
            "РАБОЧЕЕ МЕСТО ПРЕПОДАВАТЕЛЯ  ·  СЕРВЕР КОНТРОЛЯ СКРСС",
            f"LAN {self.server_ip}:{self.server_port}",
        )

        layout = QVBoxLayout()
        layout.setContentsMargins(24, 16, 24, 20)
        layout.setSpacing(14)

        # Верхняя строка заголовка + телеметрия сети
        top_bar = QHBoxLayout()
        top_bar.setSpacing(16)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Панель управления аттестацией")
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 24px; font-weight: 700;"
        )
        title_box.addWidget(title)

        sub = QLabel("Мониторинг подключённых терминалов и проведение контроля в реальном времени")
        sub.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 13px;")
        title_box.addWidget(sub)
        top_bar.addLayout(title_box)
        top_bar.addStretch()

        ip_frame = QFrame()
        ip_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        ip_lay = QHBoxLayout(ip_frame)
        ip_lay.setContentsMargins(14, 9, 16, 9)
        ip_lay.setSpacing(10)

        lan_ico = QLabel()
        lan_ico.setPixmap(svg_pixmap("lan", color=COLOR_SUCCESS, size=18))
        lan_ico.setStyleSheet("border: none; background: transparent;")
        ip_lay.addWidget(lan_ico)

        self.ip_pill = QLabel(
            f"IP: {self.server_ip}  |  Порт: {self.server_port}  |  UDP: 5001"
        )
        self.ip_pill.setStyleSheet(
            f"font-family: {FONT_MONO}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 12px; font-weight: 700; border: none; background: transparent;"
        )
        ip_lay.addWidget(self.ip_pill)
        top_bar.addWidget(ip_frame, 0, Qt.AlignVCenter)
        layout.addLayout(top_bar)

        # KPI карточки статистики
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)

        self.kpi_connected = KpiCard(
            "Подключено курсантов", "0", COLOR_CARD_BG, self, accent_color=COLOR_PRIMARY_DARK
        )
        self.kpi_in_progress = KpiCard(
            "Сдают сейчас", "0", COLOR_CARD_BG, self, accent_color=COLOR_WARNING
        )
        self.kpi_finished = KpiCard(
            "Завершили контроль", "0", COLOR_CARD_BG, self, accent_color=COLOR_SUCCESS
        )
        self.kpi_avg = KpiCard(
            "Средний балл", "—", COLOR_CARD_BG, self, accent_color=COLOR_PRIMARY
        )

        kpi_row.addWidget(self.kpi_connected)
        kpi_row.addWidget(self.kpi_in_progress)
        kpi_row.addWidget(self.kpi_finished)
        kpi_row.addWidget(self.kpi_avg)
        layout.addLayout(kpi_row)

        # Панель управления контролем
        ctrl_card = QFrame()
        ctrl_card.setStyleSheet(f"""
            QFrame#CtrlToolbar {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        ctrl_card.setObjectName("CtrlToolbar")
        ctrl_layout = QHBoxLayout(ctrl_card)
        ctrl_layout.setContentsMargins(14, 10, 14, 10)
        ctrl_layout.setSpacing(12)

        self.start_btn = QPushButton("Начать контроль...")
        self.start_btn.setIcon(svg_icon("play", color=COLOR_TEXT_LIGHT, size=15))
        self.start_btn.setIconSize(QSize(15, 15))
        self.start_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.start_btn.setMinimumHeight(42)
        self.start_btn.setMinimumWidth(210)
        self.start_btn.setStyleSheet(BTN_PRIMARY_STYLE)
        self.start_btn.clicked.connect(self.start_quiz)
        ctrl_layout.addWidget(self.start_btn)

        self.stop_btn = QPushButton("Остановить контроль")
        self.stop_btn.setIcon(svg_icon("stop", color=COLOR_TEXT_LIGHT, size=15))
        self.stop_btn.setIconSize(QSize(15, 15))
        self.stop_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.stop_btn.setMinimumHeight(42)
        self.stop_btn.setMinimumWidth(215)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet(BTN_DANGER_STYLE)
        self.stop_btn.clicked.connect(self.stop_quiz)
        ctrl_layout.addWidget(self.stop_btn)

        self.clear_btn = QPushButton("Очистить подключения")
        self.clear_btn.setIcon(svg_icon("trash", color=COLOR_PRIMARY_DARK, size=15))
        self.clear_btn.setIconSize(QSize(15, 15))
        self.clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.clear_btn.setMinimumHeight(42)
        self.clear_btn.setMinimumWidth(215)
        self.clear_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        self.clear_btn.clicked.connect(self.clear_connections)
        ctrl_layout.addWidget(self.clear_btn)

        ctrl_layout.addStretch()

        self.quiz_status_badge = QLabel(
            make_badge_html("КОНТРОЛЬ НЕ ЗАПУЩЕН", COLOR_CARD_BG_ALT, COLOR_TEXT_MUTED, COLOR_BORDER)
        )
        self.quiz_status_badge.setStyleSheet("border: none;")
        ctrl_layout.addWidget(self.quiz_status_badge)

        layout.addWidget(ctrl_card)

        # Строка быстрого поиска
        filter_row = QHBoxLayout()
        filter_row.setSpacing(10)

        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Поиск курсанта по ФИО или учебной группе (например: 132)...")
        self.filter_input.setClearButtonEnabled(True)
        self.filter_input.addAction(
            svg_icon("search", color=COLOR_TEXT_MUTED, size=16),
            QLineEdit.LeadingPosition,
        )
        self.filter_input.setMinimumHeight(40)
        self.filter_input.textChanged.connect(self._on_filter_changed)
        filter_row.addWidget(self.filter_input, 1)

        reset_filter_btn = QPushButton("Сброс")
        reset_filter_btn.setCursor(QCursor(Qt.PointingHandCursor))
        reset_filter_btn.setMinimumHeight(40)
        reset_filter_btn.setMinimumWidth(110)
        reset_filter_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        reset_filter_btn.clicked.connect(self._reset_filter)
        filter_row.addWidget(reset_filter_btn)

        layout.addLayout(filter_row)

        # Разделитель таблиц
        splitter = QSplitter(Qt.Vertical)

        # Верхняя таблица: Подключённые курсанты
        connected_widget = QWidget()
        connected_layout = QVBoxLayout(connected_widget)
        connected_layout.setContentsMargins(0, 0, 0, 0)
        connected_layout.setSpacing(6)

        self.connected_title = QLabel("Подключённые терминалы (в ожидании билета): 0")
        self.connected_title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 16px; font-weight: 700;"
        )
        connected_layout.addWidget(self.connected_title)

        self.connected_table = QTableWidget()
        self.connected_table.setColumnCount(4)
        self.connected_table.setHorizontalHeaderLabels([
            "#", "ФИО КУРСАНТА", "УЧЕБНАЯ ГРУППА", "ВРЕМЯ ВХОДА"
        ])
        self.connected_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.connected_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.connected_table.setAlternatingRowColors(True)
        self.connected_table.verticalHeader().setVisible(False)
        self.connected_table.verticalHeader().setDefaultSectionSize(38)

        ch = self.connected_table.horizontalHeader()
        ch.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        ch.setSectionResizeMode(1, QHeaderView.Stretch)
        ch.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        ch.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.connected_table.setColumnWidth(0, 48)
        self.connected_table.setColumnWidth(2, 160)
        self.connected_table.setColumnWidth(3, 150)

        connected_layout.addWidget(self.connected_table)
        splitter.addWidget(connected_widget)

        # Нижняя таблица: Протокол контроля
        quiz_widget = QWidget()
        quiz_layout = QVBoxLayout(quiz_widget)
        quiz_layout.setContentsMargins(0, 4, 0, 0)
        quiz_layout.setSpacing(6)

        self.quiz_title = QLabel("Протокол текущего контроля (двойной клик — история попыток)")
        self.quiz_title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 16px; font-weight: 700;"
        )
        quiz_layout.addWidget(self.quiz_title)

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "#", "ФИО КУРСАНТА", "ГРУППА", "НАЗНАЧЕННАЯ СТАНЦИЯ",
            "ОСТАЛОСЬ", "ОЦЕНКА", "СТАТУС", "ЗАТРАЧЕНО"
        ])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.setSortingEnabled(False)
        self.table.doubleClicked.connect(self.on_row_double_clicked)

        qh = self.table.horizontalHeader()
        qh.setStyleSheet(_DARK_TABLE_HEADER_QSS)
        qh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        qh.setSectionResizeMode(1, QHeaderView.Stretch)
        qh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        qh.setSectionResizeMode(3, QHeaderView.Stretch)
        qh.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        qh.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        qh.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        qh.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        self.table.setColumnWidth(0, 44)
        self.table.setColumnWidth(2, 90)
        self.table.setColumnWidth(4, 105)
        self.table.setColumnWidth(5, 115)
        self.table.setColumnWidth(6, 130)
        self.table.setColumnWidth(7, 110)

        quiz_layout.addWidget(self.table)
        splitter.addWidget(quiz_widget)
        splitter.setSizes([250, 420])

        layout.addWidget(splitter, 1)
        root.addLayout(layout)

    def _on_filter_changed(self, text):
        self.filter_text = text.strip().lower()
        self.refresh_students()

    def _reset_filter(self):
        self.filter_input.setText("")
        self.filter_text = ""
        self.refresh_students()

    def start_quiz(self):
        active = self.db.get_active_quiz()
        if active:
            ans = QMessageBox.question(
                self, "Внимание",
                "Обнаружена незавершённая сессия контроля.\n\n"
                "Остановить её и начать новый контроль?",
                QMessageBox.Yes | QMessageBox.No
            )
            if ans != QMessageBox.Yes:
                self.stop_btn.setEnabled(True)
                self.start_btn.setEnabled(False)
                return
            self.db.stop_all_active_quizzes()

        dialog = StartQuizDialog(self)
        if dialog.exec_() != QDialog.Accepted:
            return

        choice = dialog.get_choice()
        topic = choice["topic"]
        station_ids = choice.get("station_ids", [])

        if topic == "multi" and not station_ids:
            QMessageBox.warning(self, "Ошибка", "Выберите хотя бы одну станцию из списка.")
            return

        if topic == "multi":
            stations = _load_stations()
            total_specs = 0
            for sid in station_ids:
                st = next((s for s in stations if s["id"] == sid), None)
                if st:
                    total_specs += len(st["specs"])
            q_count = _calculate_question_count(total_specs // max(1, len(station_ids)))
        else:
            q_count = load_settings(DATA_PATH)["quiz_min_questions"]

        self.db.create_quiz(
            topic,
            station_id=None,
            station_name=None,
            question_count=q_count,
            station_ids=station_ids,
        )

        self.stop_btn.setEnabled(True)
        self.start_btn.setEnabled(False)

        topic_text = {
            "multi": f"СЛУЧАЙНЫЕ ({len(station_ids)} СТ.)",
            "radio": "РАДИОРЕЛЕЙНЫЕ",
            "satellite": "СПУТНИКОВЫЕ",
            "all": "ВСЕ СТАНЦИИ",
            "photo_all": "ФОТО (ВСЕ)",
            "photo_radio": "ФОТО (РАДИО)",
            "photo_satellite": "ФОТО (СПУТНИК)",
        }.get(topic, str(topic).upper())

        self.quiz_status_badge.setText(
            make_badge_html(f"АКТИВЕН: {topic_text}", COLOR_SUCCESS_BG, COLOR_SUCCESS, COLOR_SUCCESS)
        )
        self.refresh_all()

    def stop_quiz(self):
        active = self.db.get_active_quiz()
        if not active:
            return
        if QMessageBox.question(
            self, "Остановить контроль",
            "Все обучающиеся, не успевшие сдать ответы, будут помечены как «Прервано». Завершить сессию?",
            QMessageBox.Yes | QMessageBox.No
        ) != QMessageBox.Yes:
            return
        self.db.stop_quiz(active["id"])
        self.stop_btn.setEnabled(False)
        self.start_btn.setEnabled(True)
        self.quiz_status_badge.setText(
            make_badge_html("КОНТРОЛЬ НЕ ЗАПУЩЕН", COLOR_CARD_BG_ALT, COLOR_TEXT_MUTED, COLOR_BORDER)
        )
        self.refresh_all()

    def clear_connections(self):
        if QMessageBox.question(
            self, "Очистить список",
            "Удалить всех подключённых обучающихся из таблицы ожидания?",
            QMessageBox.Yes | QMessageBox.No
        ) != QMessageBox.Yes:
            return
        self.db.clear_connections()
        self.refresh_all()

    def refresh_all(self):
        self.refresh_connected()
        self.refresh_students()

    def refresh_connected(self):
        self.db.cleanup_connections(CONNECTION_TIMEOUT)
        students = self.db.get_connected_students()

        self.connected_title.setText(f"Подключённые терминалы (в ожидании билета): {len(students)}")
        self.kpi_connected.set_value(len(students))
        self.connected_table.setRowCount(len(students))

        for i, s in enumerate(students):
            idx_item = QTableWidgetItem(str(i + 1))
            idx_item.setTextAlignment(Qt.AlignCenter)
            self.connected_table.setItem(i, 0, idx_item)

            self.connected_table.setItem(i, 1, QTableWidgetItem(s.get("fio", "")))

            grp_item = QTableWidgetItem(s.get("group_name", ""))
            grp_item.setTextAlignment(Qt.AlignCenter)
            grp_item.setForeground(QColor(COLOR_PRIMARY))
            gf = QFont()
            gf.setBold(True)
            grp_item.setFont(gf)
            self.connected_table.setItem(i, 2, grp_item)

            t_item = QTableWidgetItem(s.get("connected_at", ""))
            t_item.setTextAlignment(Qt.AlignCenter)
            self.connected_table.setItem(i, 3, t_item)

    def refresh_students(self):
        active = self.db.get_active_quiz()
        if not active:
            self.table.setRowCount(0)
            self.kpi_in_progress.set_value(0)
            self.kpi_finished.set_value(0)
            self.kpi_avg.set_value("—")
            self.stop_btn.setEnabled(False)
            self.start_btn.setEnabled(True)
            self.quiz_status_badge.setText(
                make_badge_html("КОНТРОЛЬ НЕ ЗАПУЩЕН", COLOR_CARD_BG_ALT, COLOR_TEXT_MUTED, COLOR_BORDER)
            )
            return

        if not self.stop_btn.isEnabled():
            self.stop_btn.setEnabled(True)
        if self.start_btn.isEnabled():
            self.start_btn.setEnabled(False)

        self.db.check_timeouts(active["id"], STUDENT_TIMEOUT)
        students = self.db.get_all_students(active["id"])

        if self.filter_text:
            students = [
                s for s in students
                if self.filter_text in (s.get("fio", "").lower())
                or self.filter_text in (s.get("group_name", "").lower())
            ]

        self.table.setRowCount(len(students))
        counter = {"finished": 0, "in_progress": 0, "interrupted": 0, "waiting": 0}
        total_finished_grades = []

        time_per_q = load_settings(DATA_PATH)["score_per_question"]
        for i, s in enumerate(students):
            status = s.get("status", "waiting")
            counter[status] = counter.get(status, 0) + 1

            duration = s.get("duration", 0)
            time_limit = s.get("question_count", 0) * time_per_q

            if status in ("finished", "interrupted"):
                remaining_text = "—"
                remaining_sec = None
            else:
                elapsed = self._calc_elapsed(s)
                remaining_sec = max(0, time_limit - elapsed)
                remaining_text = _fmt_time(remaining_sec)

            idx_item = QTableWidgetItem(str(i + 1))
            idx_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(i, 0, idx_item)

            self.table.setItem(i, 1, QTableWidgetItem(s.get("fio", "")))

            grp_item = QTableWidgetItem(s.get("group_name", ""))
            grp_item.setTextAlignment(Qt.AlignCenter)
            grp_item.setForeground(QColor(COLOR_PRIMARY))
            gf = QFont()
            gf.setBold(True)
            grp_item.setFont(gf)
            self.table.setItem(i, 2, grp_item)

            self.table.setItem(i, 3, QTableWidgetItem(s.get("station_name", "—")))

            remaining_item = QTableWidgetItem(remaining_text)
            remaining_item.setTextAlignment(Qt.AlignCenter)
            f = QFont()
            f.setBold(True)
            remaining_item.setFont(f)
            self.table.setItem(i, 4, remaining_item)

            grade = s.get("grade", 0)
            percent = s.get("percent", 0)
            if status == "finished" and grade:
                total_finished_grades.append(grade)
                grade_item = QTableWidgetItem(f"{grade}  ({percent:.0f}%)")
                f2 = QFont()
                f2.setBold(True)
                grade_item.setFont(f2)
                grade_item.setForeground(QColor(_grade_color(grade)))
            else:
                grade_item = QTableWidgetItem("—")
            grade_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(i, 5, grade_item)

            status_item = QTableWidgetItem(STATUS_LABELS.get(status, status))
            status_item.setTextAlignment(Qt.AlignCenter)
            f3 = QFont()
            f3.setBold(True)
            status_item.setFont(f3)
            status_item.setForeground(QColor(STATUS_COLORS.get(status, COLOR_TEXT_PRIMARY)))
            self.table.setItem(i, 6, status_item)

            duration_text = "—" if duration <= 0 else _fmt_time(duration)
            dur_item = QTableWidgetItem(duration_text)
            dur_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(i, 7, dur_item)

            # Подсветка строки при тревоге по времени
            if status in ("in_progress", "waiting") and remaining_sec is not None:
                if remaining_sec <= 10:
                    for col in range(self.table.columnCount()):
                        cell = self.table.item(i, col)
                        if cell:
                            cell.setBackground(QColor(COLOR_DANGER_BG))
                elif remaining_sec <= 30:
                    for col in range(self.table.columnCount()):
                        cell = self.table.item(i, col)
                        if cell:
                            cell.setBackground(QColor(COLOR_WARNING_BG))

        self.kpi_in_progress.set_value(counter["in_progress"] + counter["waiting"])
        self.kpi_finished.set_value(counter["finished"])
        if total_finished_grades:
            avg_grade = sum(total_finished_grades) / len(total_finished_grades)
            self.kpi_avg.set_value(f"{avg_grade:.1f}")
        else:
            self.kpi_avg.set_value("—")

    def _calc_elapsed(self, s):
        started_at = s.get("started_at")
        if not started_at:
            return 0
        try:
            dt = datetime.fromisoformat(started_at)
            return int((datetime.now() - dt).total_seconds())
        except Exception:
            return 0

    def on_row_double_clicked(self, index):
        row = index.row()
        fio_item = self.table.item(row, 1)
        group_item = self.table.item(row, 2)
        if not fio_item or not group_item:
            return
        fio = fio_item.text()
        group_name = group_item.text()
        history = self.db.get_student_history(fio, group_name)
        if not history:
            QMessageBox.information(
                self, "История",
                f"У курсанта {fio} пока нет завершённых попыток."
            )
            return
        dialog = HistoryDialog(fio, group_name, history, self)
        dialog.exec_()

    def closeEvent(self, event):
        try:
            self.broadcaster.stop()
        except Exception:
            pass
        try:
            self.db.stop_all_active_quizzes()
        except Exception:
            pass
        try:
            self.db.close()
        except Exception:
            pass
        event.accept()
