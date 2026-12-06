"""
Полнофункциональный редактор конфигурации тренажёра (привилегированный режим)
в стиле «Инженерное КБ» (Variant 3).

Вкладки:
  1. Станции, ТТХ и Фото
  2. Параметры контроля
  3. Синхронизация, Экспорт и Пароль
"""

from __future__ import annotations

import copy
import os
import sys

from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QColor, QCursor, QPixmap
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from logic.data_loader import get_station_images, reload_stations
from logic.network import ApiClient, ServerFinder, try_direct_ip
from logic.scoring import UNIT_OPTIONS

from styles import (
    BTN_DANGER_STYLE,
    BTN_PRIMARY_STYLE,
    BTN_SECONDARY_STYLE,
    BTN_SUCCESS_STYLE,
    COLOR_BG_MAIN,
    COLOR_BORDER,
    COLOR_BORDER_INK,
    COLOR_CARD_BG,
    COLOR_CARD_BG_ALT,
    COLOR_CHROME,
    COLOR_DANGER,
    COLOR_DANGER_BG,
    COLOR_PRIMARY,
    COLOR_PRIMARY_DARK,
    COLOR_PRIMARY_PALE,
    COLOR_SUCCESS,
    COLOR_SUCCESS_BG,
    COLOR_TEXT_LIGHT,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    COLOR_WARNING,
    COLOR_WARNING_BG,
    COLOR_WHITE,
    FONT_DISPLAY,
    FONT_MONO,
    make_badge_html,
    svg_icon,
)

try:
    from admin_config import (
        apply_sync_payload,
        build_sync_payload,
        compute_config_version,
        export_config_zip,
        hash_password,
        import_config_zip,
        import_image_file,
        load_admin_hash,
        load_settings,
        load_stations_data,
        resolve_data_dir,
        resolve_images_dir,
        save_admin_hash,
        save_settings,
        save_stations_data,
        slugify_station_id,
        validate_settings,
        validate_stations_data,
        verify_password,
    )
except ImportError:
    _shared = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "shared"))
    if os.path.isdir(_shared) and _shared not in sys.path:
        sys.path.insert(0, _shared)
    from admin_config import (
        apply_sync_payload,
        build_sync_payload,
        compute_config_version,
        export_config_zip,
        hash_password,
        import_config_zip,
        import_image_file,
        load_admin_hash,
        load_settings,
        load_stations_data,
        resolve_data_dir,
        resolve_images_dir,
        save_admin_hash,
        save_settings,
        save_stations_data,
        slugify_station_id,
        validate_settings,
        validate_stations_data,
        verify_password,
    )


_DARK_TABLE_HEADER_QSS = f"""
QHeaderView::section {{
    background-color: {COLOR_PRIMARY_DARK};
    color: {COLOR_TEXT_LIGHT};
    padding: 8px 8px;
    border: none;
    border-right: 1px solid #2F312E;
    font-family: {FONT_MONO};
    font-weight: 700;
    font-size: 11px;
}}
"""

_COMPACT_CELL_INPUT_QSS = f"""
QLineEdit, QComboBox, QDoubleSpinBox {{
    background-color: {COLOR_WHITE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 2px;
    padding: 2px 6px;
    min-height: 22px;
    font-size: 12px;
    color: {COLOR_TEXT_PRIMARY};
}}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{
    border: 1.5px solid {COLOR_BORDER_INK};
}}
QComboBox::drop-down {{
    width: 20px;
}}
"""

_SPEC_TYPES = [
    ("text", "Текст"),
    ("number", "Число"),
    ("range", "Диапазон"),
    ("choice", "Выбор"),
]

_ALL_UNIT_OPTIONS = [""] + sorted(UNIT_OPTIONS.keys(), key=lambda s: s.lower())


def _make_card(object_name: str, padding: tuple[int, int, int, int] = (18, 16, 18, 16)) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName(object_name)
    frame.setStyleSheet(
        f"""
        QFrame#{object_name} {{
            background-color: {COLOR_CARD_BG};
            border: 1.5px solid {COLOR_PRIMARY_DARK};
            border-radius: 3px;
        }}
        """
    )
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(*padding)
    lay.setSpacing(10)
    return frame, lay


class AdminEditorDialog(QDialog):
    """Окно полного редактирования станций, ТТХ, фото, критериев, ЛВС-синхронизации и пароля."""

    def __init__(
        self,
        parent=None,
        *,
        verified_password: str = "",
        data_dir: str | None = None,
        images_dir: str | None = None,
    ):
        super().__init__(parent)
        self._data_dir = resolve_data_dir("client", custom_data_dir=data_dir)
        self._images_dir = resolve_images_dir("client", custom_images_dir=images_dir)
        self._session_password = verified_password or ""
        self._server_auth_password = verified_password or ""
        self._pending_server_auth_hash = ""

        self._stations: list[dict] = copy.deepcopy(load_stations_data(self._data_dir))
        self._filtered_indices: list[int] = []
        self._current_station_idx: int = -1
        self._loading_form = False
        self._dirty_stations = False
        self._dirty_settings = False
        self._settings = load_settings(self._data_dir)

        self.setWindowTitle("Привилегированный режим — Редактор конфигурации")
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinMaxButtonsHint)
        self.resize(1240, 820)
        self.setMinimumSize(1020, 680)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Верхняя формулярная панель
        top_strip = QFrame()
        top_strip.setFixedHeight(38)
        top_strip.setStyleSheet(
            f"background-color: {COLOR_CHROME}; "
            f"border: none; border-bottom: 1.5px solid {COLOR_PRIMARY_DARK};"
        )
        strip_lay = QHBoxLayout(top_strip)
        strip_lay.setContentsMargins(16, 0, 16, 0)
        strip_lay.setSpacing(10)

        bar = QFrame()
        bar.setFixedSize(7, 16)
        bar.setStyleSheet(f"background-color: {COLOR_PRIMARY}; border: none;")
        strip_lay.addWidget(bar)

        strip_title = QLabel("РЕДАКТОР КОНФИГУРАЦИИ  ·  ПРИВИЛЕГИРОВАННЫЙ РЕЖИМ")
        strip_title.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_title)
        strip_lay.addStretch()

        self.header_meta_lbl = QLabel()
        self.header_meta_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(self.header_meta_lbl)
        root.addWidget(top_strip)

        # Основной блок вкладок
        content = QVBoxLayout()
        content.setContentsMargins(18, 14, 18, 16)
        content.setSpacing(12)

        self.tabs = QTabWidget()
        self.tabs.tabBar().setElideMode(Qt.ElideNone)
        self.tabs.tabBar().setExpanding(True)
        self.tabs.setIconSize(QSize(17, 17))

        self.tab_stations = QWidget()
        self.tab_settings = QWidget()
        self.tab_sync = QWidget()

        self._build_stations_tab()
        self._build_settings_tab()
        self._build_sync_tab()

        self.tabs.addTab(
            self.tab_stations,
            svg_icon("radar", color=COLOR_PRIMARY_DARK, size=17),
            "Станции, ТТХ и Фото",
        )
        self.tabs.addTab(
            self.tab_settings,
            svg_icon("sliders", color=COLOR_PRIMARY_DARK, size=17),
            "Параметры контроля",
        )
        self.tabs.addTab(
            self.tab_sync,
            svg_icon("lan", color=COLOR_PRIMARY_DARK, size=17),
            "Синхронизация, Экспорт и Пароль",
        )
        content.addWidget(self.tabs, 1)

        # Нижняя панель диалога
        footer = QHBoxLayout()
        footer.setSpacing(12)

        self.footer_hint = QLabel(
            "Все изменения сохраняются локально в каталог данных программы и передаются "
            "на сервер преподавателя по локальной сети без доступа в Интернет."
        )
        self.footer_hint.setWordWrap(True)
        self.footer_hint.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px;")
        footer.addWidget(self.footer_hint, 1)

        self.close_btn = QPushButton("Закрыть редактор")
        self.close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.close_btn.setMinimumHeight(40)
        self.close_btn.setMinimumWidth(170)
        self.close_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        self.close_btn.clicked.connect(self.close)
        footer.addWidget(self.close_btn)

        content.addLayout(footer)
        root.addLayout(content, 1)

        self._refresh_header_meta()
        self._populate_station_list()
        self._load_settings_into_form()

    # ==========================================================================
    # ОБЩИЕ ХЕЛПЕРЫ
    # ==========================================================================
    def _refresh_header_meta(self):
        try:
            ver = compute_config_version(self._data_dir)
        except Exception:
            ver = "—"
        self.header_meta_lbl.setText(f"СТАНЦИЙ: {len(self._stations)}  ·  ВЕРСИЯ: {ver}")

    def _set_stations_dirty(self, dirty: bool):
        self._dirty_stations = dirty
        if dirty:
            self.stations_status_badge.setText(
                make_badge_html("ЕСТЬ НЕСОХРАНЁННЫЕ ИЗМЕНЕНИЯ", COLOR_WARNING_BG, COLOR_WARNING, COLOR_WARNING)
            )
        else:
            self.stations_status_badge.setText(
                make_badge_html("КАТАЛОГ СОХРАНЁН НА ДИСК", COLOR_SUCCESS_BG, COLOR_SUCCESS, COLOR_SUCCESS)
            )

    def _set_settings_dirty(self, dirty: bool):
        self._dirty_settings = dirty
        if dirty:
            self.settings_status_badge.setText(
                make_badge_html("ИЗМЕНЕНО (НЕ СОХРАНЕНО)", COLOR_WARNING_BG, COLOR_WARNING, COLOR_WARNING)
            )
        else:
            self.settings_status_badge.setText(
                make_badge_html("ПАРАМЕТРЫ СОХРАНЕНЫ", COLOR_SUCCESS_BG, COLOR_SUCCESS, COLOR_SUCCESS)
            )

    # ==========================================================================
    # ВКЛАДКА 1: СТАНЦИИ, ТТХ И ФОТО
    # ==========================================================================
    def _build_stations_tab(self):
        outer = QVBoxLayout(self.tab_stations)
        outer.setContentsMargins(10, 12, 10, 10)
        outer.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)

        # ---- Левая колонка: список станций ----
        left_card, left_lay = _make_card("AdminStationsListCard", (12, 12, 12, 12))
        left_card.setMinimumWidth(245)
        left_card.setMaximumWidth(285)

        left_title = QLabel("Список станций")
        left_title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 16px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        left_lay.addWidget(left_title)

        self.station_filter = QLineEdit()
        self.station_filter.setPlaceholderText("Фильтр по названию или ID...")
        self.station_filter.setClearButtonEnabled(True)
        self.station_filter.setMinimumHeight(36)
        self.station_filter.textChanged.connect(self._populate_station_list)
        left_lay.addWidget(self.station_filter)

        self.cat_filter = QComboBox()
        self.cat_filter.setMinimumHeight(36)
        self.cat_filter.addItem("Все категории", "all")
        self.cat_filter.addItem("Радиорелейные (РРС)", "radio")
        self.cat_filter.addItem("Спутниковые (ССС)", "satellite")
        self.cat_filter.currentIndexChanged.connect(self._populate_station_list)
        left_lay.addWidget(self.cat_filter)

        self.station_list = QListWidget()
        self.station_list.currentRowChanged.connect(self._on_station_row_changed)
        left_lay.addWidget(self.station_list, 1)

        left_btns = QHBoxLayout()
        left_btns.setSpacing(8)

        self.btn_add_station = QPushButton("Добавить")
        self.btn_add_station.setIcon(svg_icon("plus", color=COLOR_TEXT_LIGHT, size=15))
        self.btn_add_station.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_add_station.setMinimumHeight(38)
        self.btn_add_station.setStyleSheet(BTN_PRIMARY_STYLE)
        self.btn_add_station.clicked.connect(self._add_new_station)
        left_btns.addWidget(self.btn_add_station, 1)

        self.btn_del_station = QPushButton("Удалить")
        self.btn_del_station.setIcon(svg_icon("trash", color=COLOR_TEXT_LIGHT, size=15))
        self.btn_del_station.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_del_station.setMinimumHeight(38)
        self.btn_del_station.setStyleSheet(BTN_DANGER_STYLE)
        self.btn_del_station.clicked.connect(self._delete_current_station)
        left_btns.addWidget(self.btn_del_station, 1)

        left_lay.addLayout(left_btns)
        splitter.addWidget(left_card)

        # ---- Правая колонка: сверху Паспорт + Фотогалерея в ряд, снизу таблица ТТХ ----
        right_panel = QWidget()
        right_lay = QVBoxLayout(right_panel)
        right_lay.setContentsMargins(6, 0, 2, 0)
        right_lay.setSpacing(10)

        top_cards_row = QHBoxLayout()
        top_cards_row.setSpacing(10)

        # Карточка 1: Паспорт станции (слева)
        meta_card, meta_lay = _make_card("AdminStationMetaCard", (14, 12, 14, 12))
        meta_lay.setSpacing(8)
        meta_hdr = QLabel("Паспорт станции")
        meta_hdr.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        meta_lay.addWidget(meta_hdr)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(7)

        lbl_name = QLabel("Название:")
        lbl_name.setStyleSheet("font-weight: 700; border: none;")
        grid.addWidget(lbl_name, 0, 0)

        self.edit_name = QLineEdit()
        self.edit_name.setMinimumHeight(34)
        self.edit_name.setPlaceholderText("Например: Р-419МП-02")
        self.edit_name.textChanged.connect(self._on_station_meta_edited)
        grid.addWidget(self.edit_name, 0, 1)

        lbl_cat = QLabel("Категория:")
        lbl_cat.setStyleSheet("font-weight: 700; border: none;")
        grid.addWidget(lbl_cat, 1, 0)

        self.combo_cat = QComboBox()
        self.combo_cat.setMinimumHeight(34)
        self.combo_cat.addItem("Радиорелейная (РРС)", "radio")
        self.combo_cat.addItem("Спутниковая (ССС)", "satellite")
        self.combo_cat.currentIndexChanged.connect(self._on_station_meta_edited)
        grid.addWidget(self.combo_cat, 1, 1)

        lbl_id = QLabel("Системный ID:")
        lbl_id.setStyleSheet("font-weight: 700; border: none;")
        grid.addWidget(lbl_id, 2, 0)

        id_box = QHBoxLayout()
        id_box.setSpacing(6)
        self.edit_id = QLineEdit()
        self.edit_id.setMinimumHeight(34)
        self.edit_id.setPlaceholderText("Латиница: r419mp02")
        self.edit_id.textChanged.connect(self._on_station_meta_edited)
        id_box.addWidget(self.edit_id, 1)

        self.btn_auto_id = QPushButton("Авто-ID")
        self.btn_auto_id.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_auto_id.setMinimumHeight(34)
        self.btn_auto_id.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_auto_id.clicked.connect(self._regenerate_station_id)
        id_box.addWidget(self.btn_auto_id)
        grid.addLayout(id_box, 2, 1)

        lbl_purpose = QLabel("Назначение:")
        lbl_purpose.setStyleSheet("font-weight: 700; border: none;")
        grid.addWidget(lbl_purpose, 3, 0, Qt.AlignTop)

        self.edit_purpose = QTextEdit()
        self.edit_purpose.setMinimumHeight(64)
        self.edit_purpose.setMaximumHeight(74)
        self.edit_purpose.setPlaceholderText("Краткое учебное описание назначения станции...")
        self.edit_purpose.textChanged.connect(self._on_station_meta_edited)
        grid.addWidget(self.edit_purpose, 3, 1)

        grid.setColumnStretch(1, 1)
        meta_lay.addLayout(grid)
        top_cards_row.addWidget(meta_card, 3)

        # Карточка 2: Фотогалерея (справа)
        photo_card, photo_lay = _make_card("AdminPhotoCard", (14, 12, 14, 12))
        photo_lay.setSpacing(8)
        photo_hdr = QLabel("Фотогалерея станции")
        photo_hdr.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        photo_lay.addWidget(photo_hdr)

        photo_body = QHBoxLayout()
        photo_body.setSpacing(10)

        self.lbl_photo_preview = QLabel("Нет изображения")
        self.lbl_photo_preview.setFixedSize(165, 118)
        self.lbl_photo_preview.setAlignment(Qt.AlignCenter)
        self.lbl_photo_preview.setWordWrap(True)
        self.lbl_photo_preview.setStyleSheet(
            f"background-color: {COLOR_WHITE}; border: 1.5px solid {COLOR_PRIMARY_DARK}; "
            f"border-radius: 2px; color: {COLOR_TEXT_MUTED}; font-size: 12px;"
        )
        photo_body.addWidget(self.lbl_photo_preview)

        self.photo_list = QListWidget()
        self.photo_list.setMinimumHeight(118)
        self.photo_list.setMaximumHeight(130)
        self.photo_list.setWordWrap(True)
        self.photo_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.photo_list.currentRowChanged.connect(self._on_photo_selected)
        photo_body.addWidget(self.photo_list, 1)
        photo_lay.addLayout(photo_body)

        photo_btns = QHBoxLayout()
        photo_btns.setSpacing(6)

        self.btn_add_photo = QPushButton("Добавить...")
        self.btn_add_photo.setIcon(svg_icon("camera", color=COLOR_TEXT_LIGHT, size=14))
        self.btn_add_photo.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_add_photo.setMinimumHeight(34)
        self.btn_add_photo.setStyleSheet(BTN_PRIMARY_STYLE)
        self.btn_add_photo.clicked.connect(self._add_photo_clicked)
        photo_btns.addWidget(self.btn_add_photo)

        self.btn_set_primary = QPushButton("Основным")
        self.btn_set_primary.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_set_primary.setMinimumHeight(34)
        self.btn_set_primary.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_set_primary.clicked.connect(self._set_primary_photo)
        photo_btns.addWidget(self.btn_set_primary)

        self.btn_remove_photo = QPushButton("Убрать")
        self.btn_remove_photo.setIcon(svg_icon("trash", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_remove_photo.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_remove_photo.setMinimumHeight(34)
        self.btn_remove_photo.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_remove_photo.clicked.connect(self._remove_selected_photo)
        photo_btns.addWidget(self.btn_remove_photo)

        photo_lay.addLayout(photo_btns)
        top_cards_row.addWidget(photo_card, 2)

        right_lay.addLayout(top_cards_row)

        # Карточка 3: Таблица ТТХ
        specs_card, specs_lay = _make_card("AdminSpecsCard", (14, 12, 14, 12))
        specs_lay.setSpacing(8)
        specs_top = QHBoxLayout()
        specs_top.setSpacing(8)

        specs_hdr = QLabel("Тактико-технические характеристики (ТТХ)")
        specs_hdr.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        specs_top.addWidget(specs_hdr)
        specs_top.addStretch()

        self.btn_add_spec = QPushButton("Добавить строку")
        self.btn_add_spec.setIcon(svg_icon("plus", color=COLOR_TEXT_LIGHT, size=15))
        self.btn_add_spec.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_add_spec.setMinimumHeight(34)
        self.btn_add_spec.setStyleSheet(BTN_PRIMARY_STYLE)
        self.btn_add_spec.clicked.connect(self._add_spec_row)
        specs_top.addWidget(self.btn_add_spec)

        self.btn_spec_up = QPushButton("Вверх")
        self.btn_spec_up.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_spec_up.setMinimumHeight(34)
        self.btn_spec_up.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_spec_up.clicked.connect(lambda: self._move_spec_row(-1))
        specs_top.addWidget(self.btn_spec_up)

        self.btn_spec_down = QPushButton("Вниз")
        self.btn_spec_down.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_spec_down.setMinimumHeight(34)
        self.btn_spec_down.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_spec_down.clicked.connect(lambda: self._move_spec_row(1))
        specs_top.addWidget(self.btn_spec_down)

        self.btn_del_spec = QPushButton("Удалить строку")
        self.btn_del_spec.setIcon(svg_icon("trash", color=COLOR_TEXT_PRIMARY, size=15))
        self.btn_del_spec.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_del_spec.setMinimumHeight(34)
        self.btn_del_spec.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_del_spec.clicked.connect(self._delete_spec_row)
        specs_top.addWidget(self.btn_del_spec)

        specs_lay.addLayout(specs_top)

        self.specs_table = QTableWidget()
        self.specs_table.setColumnCount(7)
        self.specs_table.setHorizontalHeaderLabels([
            "ХАРАКТЕРИСТИКА",
            "ТИП",
            "ЭТАЛОН (ОТВЕТ)",
            "ЕД. ИЗМ.",
            "ДОПУСК",
            "ВАЖНОСТЬ",
            "ВАРИАНТЫ («;»)",
        ])
        self.specs_table.setMinimumHeight(160)
        self.specs_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.specs_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.specs_table.setAlternatingRowColors(True)
        self.specs_table.verticalHeader().setVisible(True)
        self.specs_table.verticalHeader().setDefaultSectionSize(44)
        self.specs_table.setStyleSheet(self.specs_table.styleSheet() + _COMPACT_CELL_INPUT_QSS)

        hdr = self.specs_table.horizontalHeader()
        hdr.setStyleSheet(_DARK_TABLE_HEADER_QSS)
        hdr.setMinimumSectionSize(70)
        hdr.setSectionResizeMode(0, QHeaderView.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.Fixed)
        hdr.setSectionResizeMode(2, QHeaderView.Interactive)
        hdr.setSectionResizeMode(3, QHeaderView.Fixed)
        hdr.setSectionResizeMode(4, QHeaderView.Fixed)
        hdr.setSectionResizeMode(5, QHeaderView.Fixed)
        hdr.setSectionResizeMode(6, QHeaderView.Interactive)
        self.specs_table.setColumnWidth(1, 108)
        self.specs_table.setColumnWidth(2, 118)
        self.specs_table.setColumnWidth(3, 94)
        self.specs_table.setColumnWidth(4, 70)
        self.specs_table.setColumnWidth(5, 106)
        self.specs_table.setColumnWidth(6, 120)

        specs_lay.addWidget(self.specs_table, 1)

        specs_hint = QLabel(
            "Подсказка: для типа «Диапазон» в эталоне укажите интервал через дефис (например: 1.5-2.0). "
            "Ключевые параметры (1.0) приоритетно включаются в экзаменационный билет."
        )
        specs_hint.setWordWrap(True)
        specs_hint.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; border: none;")
        specs_lay.addWidget(specs_hint)

        right_lay.addWidget(specs_card, 1)

        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        outer.addWidget(splitter, 1)

        # Нижняя панель сохранения вкладки 1
        save_bar = QFrame()
        save_bar.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_CARD_BG}; "
            f"border: 1.5px solid {COLOR_PRIMARY_DARK}; border-radius: 3px; }}"
        )
        sb_lay = QHBoxLayout(save_bar)
        sb_lay.setContentsMargins(14, 10, 14, 10)
        sb_lay.setSpacing(12)

        self.stations_status_badge = QLabel()
        self.stations_status_badge.setStyleSheet("border: none;")
        sb_lay.addWidget(self.stations_status_badge)
        sb_lay.addStretch()

        self.btn_save_stations = QPushButton("Сохранить изменения каталога")
        self.btn_save_stations.setIcon(svg_icon("save", color=COLOR_TEXT_LIGHT, size=16))
        self.btn_save_stations.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_save_stations.setMinimumHeight(40)
        self.btn_save_stations.setMinimumWidth(250)
        self.btn_save_stations.setStyleSheet(BTN_SUCCESS_STYLE)
        self.btn_save_stations.clicked.connect(self._save_stations_clicked)
        sb_lay.addWidget(self.btn_save_stations)

        outer.addWidget(save_bar)
        self._set_stations_dirty(False)

    def _populate_station_list(self, select_idx: int | None = None):
        if select_idx is None and self._current_station_idx >= 0:
            select_idx = self._current_station_idx

        query = (self.station_filter.text() or "").strip().lower()
        cat = self.cat_filter.currentData()

        self.station_list.blockSignals(True)
        self.station_list.clear()
        self._filtered_indices = []

        target_row = 0 if self._stations else -1
        for i, st in enumerate(self._stations):
            if cat != "all" and st.get("category") != cat:
                continue
            if query:
                hay = f"{st.get('name', '')} {st.get('id', '')}".lower()
                if query not in hay:
                    continue
            self._filtered_indices.append(i)
            cat_tag = "РРС" if st.get("category") == "radio" else "ССС"
            specs_cnt = len(st.get("specs") or [])
            item = QListWidgetItem(f"[{cat_tag}] {st.get('name', 'Без названия')}  ({specs_cnt})")
            item.setData(Qt.UserRole, i)
            self.station_list.addItem(item)
            if select_idx is not None and i == select_idx:
                target_row = len(self._filtered_indices) - 1

        self.station_list.blockSignals(False)

        if self._filtered_indices:
            row_to_set = max(0, min(target_row, len(self._filtered_indices) - 1))
            self.station_list.setCurrentRow(row_to_set)
            self._load_station_into_form(self._filtered_indices[row_to_set])
        else:
            self._current_station_idx = -1
            self._clear_station_form()

    def _clear_station_form(self):
        self._loading_form = True
        try:
            self.edit_id.clear()
            self.edit_name.clear()
            self.edit_purpose.clear()
            self.photo_list.clear()
            self.lbl_photo_preview.clear()
            self.lbl_photo_preview.setText("Нет выбранной станции")
            self.specs_table.setRowCount(0)
        finally:
            self._loading_form = False

    def _on_station_row_changed(self, row: int):
        if self._loading_form or row < 0 or row >= len(self._filtered_indices):
            return
        if self._current_station_idx >= 0 and self._current_station_idx < len(self._stations):
            self._commit_current_station_form(mark_dirty=False)
        idx = self._filtered_indices[row]
        self._load_station_into_form(idx)

    def _load_station_into_form(self, idx: int):
        if idx < 0 or idx >= len(self._stations):
            return
        self._current_station_idx = idx
        st = self._stations[idx]
        self._loading_form = True
        try:
            self.edit_id.setText(st.get("id", ""))
            self.edit_name.setText(st.get("name", ""))
            cat_idx = 0 if st.get("category", "radio") == "radio" else 1
            self.combo_cat.setCurrentIndex(cat_idx)
            self.edit_purpose.setPlainText(st.get("purpose", ""))

            self._populate_photo_list(st)
            self._populate_specs_table(st.get("specs") or [])
        finally:
            self._loading_form = False

    def _populate_photo_list(self, station: dict):
        imgs = get_station_images(station)
        self.photo_list.blockSignals(True)
        self.photo_list.clear()
        for idx, rel in enumerate(imgs):
            label = f"Основное: {rel}" if idx == 0 else rel
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, rel)
            self.photo_list.addItem(item)
        self.photo_list.blockSignals(False)

        if imgs:
            self.photo_list.setCurrentRow(0)
            self._render_photo_preview(imgs[0])
        else:
            self.lbl_photo_preview.clear()
            self.lbl_photo_preview.setText("Нет фото")

    def _render_photo_preview(self, rel_path: str):
        fname = os.path.basename((rel_path or "").replace("\\", "/"))
        candidates = [
            os.path.join(self._images_dir, fname),
            os.path.join(self._images_dir, (rel_path or "").replace("/", os.sep)),
        ]
        pix = None
        for path in candidates:
            if path and os.path.isfile(path):
                loaded = QPixmap(path)
                if not loaded.isNull():
                    pix = loaded
                    break
        if pix is not None:
            scaled = pix.scaled(
                self.lbl_photo_preview.width() - 10,
                self.lbl_photo_preview.height() - 10,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
            self.lbl_photo_preview.setPixmap(scaled)
        else:
            self.lbl_photo_preview.clear()
            self.lbl_photo_preview.setText(f"Файл не найден:\n{rel_path}")

    def _on_photo_selected(self, row: int):
        if row < 0:
            self.lbl_photo_preview.clear()
            self.lbl_photo_preview.setText("Нет фото")
            return
        item = self.photo_list.item(row)
        if item:
            self._render_photo_preview(item.data(Qt.UserRole))

    def _populate_specs_table(self, specs: list[dict]):
        self.specs_table.setRowCount(0)
        for row_idx, spec in enumerate(specs):
            self._insert_spec_row(row_idx, spec)

    def _insert_spec_row(self, row_idx: int, spec: dict):
        self.specs_table.insertRow(row_idx)
        self.specs_table.setRowHeight(row_idx, 42)

        name_edit = QLineEdit(spec.get("name", ""))
        name_edit.setCursorPosition(0)
        name_edit.textChanged.connect(self._mark_station_edited)
        self.specs_table.setCellWidget(row_idx, 0, name_edit)

        type_combo = QComboBox()
        for code, title in _SPEC_TYPES:
            type_combo.addItem(title, code)
        cur_type = spec.get("type", "text")
        t_idx = next((i for i, (c, _) in enumerate(_SPEC_TYPES) if c == cur_type), 0)
        type_combo.setCurrentIndex(t_idx)
        self.specs_table.setCellWidget(row_idx, 1, type_combo)

        ans_edit = QLineEdit(str(spec.get("answer", "")))
        ans_edit.setCursorPosition(0)
        ans_edit.textChanged.connect(self._mark_station_edited)
        self.specs_table.setCellWidget(row_idx, 2, ans_edit)

        unit_combo = QComboBox()
        unit_combo.setEditable(True)
        cur_unit = (spec.get("unit") or "").strip()
        items = list(_ALL_UNIT_OPTIONS)
        if cur_unit and cur_unit not in items:
            items.insert(1, cur_unit)
        unit_combo.addItems(items)
        unit_combo.setCurrentText(cur_unit)
        if unit_combo.lineEdit():
            unit_combo.lineEdit().setCursorPosition(0)
        unit_combo.currentTextChanged.connect(self._mark_station_edited)
        self.specs_table.setCellWidget(row_idx, 3, unit_combo)

        tol_spin = QDoubleSpinBox()
        tol_spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
        tol_spin.setRange(0.0, 100000.0)
        tol_spin.setDecimals(2)
        tol_spin.setSingleStep(0.5)
        tol_spin.setValue(float(spec.get("tolerance", 0) or 0))
        tol_spin.valueChanged.connect(self._mark_station_edited)
        self.specs_table.setCellWidget(row_idx, 4, tol_spin)

        weight_combo = QComboBox()
        weight_combo.addItem("1.0 (осн.)", 1.0)
        weight_combo.addItem("0.5 (доп.)", 0.5)
        w_val = float(spec.get("weight", 0.5))
        weight_combo.setCurrentIndex(0 if w_val >= 0.99 else 1)
        weight_combo.currentIndexChanged.connect(self._mark_station_edited)
        self.specs_table.setCellWidget(row_idx, 5, weight_combo)

        opts = spec.get("options") or []
        opts_edit = QLineEdit("; ".join(str(o) for o in opts))
        opts_edit.setCursorPosition(0)
        opts_edit.setPlaceholderText("Для «Выбор»: А; Б; В")
        opts_edit.textChanged.connect(self._mark_station_edited)
        self.specs_table.setCellWidget(row_idx, 6, opts_edit)

        def _sync_row_controls():
            code = type_combo.currentData()
            tol_spin.setEnabled(code in ("number", "range"))
            opts_edit.setEnabled(code == "choice")

        _sync_row_controls()
        type_combo.currentIndexChanged.connect(lambda _i: (_sync_row_controls(), self._mark_station_edited()))

    def _read_specs_from_table(self) -> list[dict]:
        specs: list[dict] = []
        for r in range(self.specs_table.rowCount()):
            name_w = self.specs_table.cellWidget(r, 0)
            type_w = self.specs_table.cellWidget(r, 1)
            ans_w = self.specs_table.cellWidget(r, 2)
            unit_w = self.specs_table.cellWidget(r, 3)
            tol_w = self.specs_table.cellWidget(r, 4)
            weight_w = self.specs_table.cellWidget(r, 5)
            opts_w = self.specs_table.cellWidget(r, 6)

            spec: dict = {
                "name": name_w.text().strip() if name_w else "",
                "type": type_w.currentData() if type_w else "text",
                "answer": ans_w.text().strip() if ans_w else "",
                "weight": float(weight_w.currentData()) if weight_w else 0.5,
            }
            unit_val = unit_w.currentText().strip() if unit_w else ""
            if unit_val:
                spec["unit"] = unit_val
            if spec["type"] in ("number", "range") and tol_w and tol_w.value() > 0:
                val = tol_w.value()
                spec["tolerance"] = int(val) if val.is_integer() else val
            if spec["type"] == "choice" and opts_w:
                raw_opts = [o.strip() for o in opts_w.text().split(";") if o.strip()]
                if raw_opts:
                    spec["options"] = raw_opts
            specs.append(spec)
        return specs

    def _commit_current_station_form(self, mark_dirty: bool = True):
        if self._loading_form:
            return
        idx = self._current_station_idx
        if idx < 0 or idx >= len(self._stations):
            return

        imgs = []
        for r in range(self.photo_list.count()):
            rel = self.photo_list.item(r).data(Qt.UserRole)
            if rel and rel not in imgs:
                imgs.append(rel)

        st = self._stations[idx]
        st["id"] = self.edit_id.text().strip()
        st["name"] = self.edit_name.text().strip()
        st["category"] = self.combo_cat.currentData()
        st["purpose"] = self.edit_purpose.toPlainText().strip()
        st["images"] = imgs
        if imgs:
            st["image"] = imgs[0]
        else:
            st.pop("image", None)
        st["specs"] = self._read_specs_from_table()

        if mark_dirty:
            self._set_stations_dirty(True)

    def _on_station_meta_edited(self):
        if self._loading_form:
            return
        self._commit_current_station_form(mark_dirty=True)
        row = self.station_list.currentRow()
        if 0 <= row < self.station_list.count():
            st = self._stations[self._current_station_idx]
            cat_tag = "РРС" if st.get("category") == "radio" else "ССС"
            specs_cnt = len(st.get("specs") or [])
            self.station_list.item(row).setText(f"[{cat_tag}] {st.get('name', 'Без названия')}  ({specs_cnt})")

    def _mark_station_edited(self, *_args):
        if self._loading_form:
            return
        self._set_stations_dirty(True)

    def _regenerate_station_id(self):
        if self._current_station_idx < 0:
            return
        existing = {
            st.get("id", "")
            for i, st in enumerate(self._stations)
            if i != self._current_station_idx
        }
        new_id = slugify_station_id(self.edit_name.text(), existing_ids=existing)
        self.edit_id.setText(new_id)

    def _add_new_station(self):
        if self._current_station_idx >= 0:
            self._commit_current_station_form(mark_dirty=False)

        existing = {st.get("id", "") for st in self._stations}
        new_id = slugify_station_id("novaya_stantsiya", existing_ids=existing)
        new_station = {
            "id": new_id,
            "name": "Новая станция",
            "category": "radio",
            "purpose": "Описание назначения комплекса...",
            "images": [],
            "specs": [
                {
                    "name": "Диапазон частот",
                    "type": "text",
                    "answer": "100-200",
                    "unit": "МГц",
                    "weight": 1.0,
                }
            ],
        }
        self._stations.append(new_station)
        new_idx = len(self._stations) - 1
        self.station_filter.clear()
        self.cat_filter.setCurrentIndex(0)
        self._populate_station_list(select_idx=new_idx)
        self._set_stations_dirty(True)
        self._refresh_header_meta()
        self.edit_name.setFocus()
        self.edit_name.selectAll()

    def _delete_current_station(self):
        idx = self._current_station_idx
        if idx < 0 or idx >= len(self._stations):
            return
        if len(self._stations) <= 1:
            QMessageBox.warning(self, "Удаление невозможно", "В базе должна оставаться хотя бы одна станция.")
            return
        st = self._stations[idx]
        if QMessageBox.question(
            self,
            "Удалить станцию",
            f"Удалить станцию «{st.get('name', st.get('id'))}» и все её характеристики?",
            QMessageBox.Yes | QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        self._stations.pop(idx)
        next_idx = max(0, min(idx, len(self._stations) - 1))
        self._current_station_idx = -1
        self._populate_station_list(select_idx=next_idx)
        self._set_stations_dirty(True)
        self._refresh_header_meta()

    def _add_photo_clicked(self):
        if self._current_station_idx < 0:
            return
        self._commit_current_station_form(mark_dirty=False)
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите фотографию станции",
            "",
            "Изображения (*.png *.jpg *.jpeg *.bmp *.webp)",
        )
        if not file_path:
            return
        st = self._stations[self._current_station_idx]
        st_id = st.get("id") or slugify_station_id(st.get("name", "station"))
        try:
            rel_path = import_image_file(file_path, st_id, images_dir=self._images_dir)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка импорта фото", str(exc))
            return

        imgs = get_station_images(st)
        if rel_path not in imgs:
            imgs.append(rel_path)
        st["images"] = imgs
        st["image"] = imgs[0]
        self._populate_photo_list(st)
        self.photo_list.setCurrentRow(len(imgs) - 1)
        self._set_stations_dirty(True)

    def _set_primary_photo(self):
        if self._current_station_idx < 0:
            return
        row = self.photo_list.currentRow()
        if row <= 0:
            return
        st = self._stations[self._current_station_idx]
        imgs = get_station_images(st)
        if row >= len(imgs):
            return
        chosen = imgs.pop(row)
        imgs.insert(0, chosen)
        st["images"] = imgs
        st["image"] = imgs[0]
        self._populate_photo_list(st)
        self.photo_list.setCurrentRow(0)
        self._set_stations_dirty(True)

    def _remove_selected_photo(self):
        if self._current_station_idx < 0:
            return
        row = self.photo_list.currentRow()
        if row < 0:
            return
        st = self._stations[self._current_station_idx]
        imgs = get_station_images(st)
        if row >= len(imgs):
            return
        imgs.pop(row)
        st["images"] = imgs
        if imgs:
            st["image"] = imgs[0]
        else:
            st.pop("image", None)
        self._populate_photo_list(st)
        self._set_stations_dirty(True)

    def _add_spec_row(self):
        if self._current_station_idx < 0:
            return
        specs = self._read_specs_from_table()
        specs.append(
            {
                "name": "Новая характеристика",
                "type": "text",
                "answer": "",
                "weight": 0.5,
            }
        )
        self._populate_specs_table(specs)
        last = len(specs) - 1
        self.specs_table.selectRow(last)
        self.specs_table.scrollToBottom()
        self._set_stations_dirty(True)

    def _move_spec_row(self, delta: int):
        row = self.specs_table.currentRow()
        if row < 0:
            return
        specs = self._read_specs_from_table()
        target = row + delta
        if target < 0 or target >= len(specs):
            return
        specs[row], specs[target] = specs[target], specs[row]
        self._populate_specs_table(specs)
        self.specs_table.selectRow(target)
        self._set_stations_dirty(True)

    def _delete_spec_row(self):
        row = self.specs_table.currentRow()
        if row < 0:
            return
        specs = self._read_specs_from_table()
        if len(specs) <= 1:
            QMessageBox.warning(self, "Удаление невозможно", "У станции должна оставаться хотя бы одна характеристика.")
            return
        specs.pop(row)
        self._populate_specs_table(specs)
        self.specs_table.selectRow(max(0, min(row, len(specs) - 1)))
        self._set_stations_dirty(True)

    def _save_stations_clicked(self) -> bool:
        self._commit_current_station_form(mark_dirty=False)
        try:
            clean = validate_stations_data(self._stations)
            save_stations_data(clean, data_dir=self._data_dir)
        except Exception as exc:
            QMessageBox.warning(self, "Ошибка проверки данных", str(exc))
            return False

        self._stations = copy.deepcopy(clean)
        try:
            reload_stations()
        except Exception:
            pass

        cur = max(0, min(self._current_station_idx, len(self._stations) - 1))
        self._current_station_idx = cur
        self._populate_station_list(select_idx=cur)
        self._set_stations_dirty(False)
        self._refresh_header_meta()
        QMessageBox.information(
            self,
            "Каталог сохранён",
            f"Изменения успешно записаны ({len(self._stations)} станций).",
        )
        return True

    # ==========================================================================
    # ВКЛАДКА 2: ПАРАМЕТРЫ КОНТРОЛЯ
    # ==========================================================================
    def _build_settings_tab(self):
        outer = QVBoxLayout(self.tab_settings)
        outer.setContentsMargins(10, 12, 10, 10)
        outer.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(2, 0, 2, 4)
        lay.setSpacing(12)

        # ---- Карточка 1: Критерии оценивания ----
        grades_card, grades_lay = _make_card("AdminGradesCard", (16, 13, 16, 13))
        grades_lay.setSpacing(8)
        g_hdr = QLabel("Критерии оценивания (расчёт на терминале курсанта)")
        g_hdr.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 16px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        grades_lay.addWidget(g_hdr)

        g_sub = QLabel(
            "Курсантский клиент рассчитывает оценку по заданным порогам и отправляет её на сервер "
            "вместе с процентом правильных ответов. Пороги должны строго убывать: 5 > 4 > 3."
        )
        g_sub.setWordWrap(True)
        g_sub.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; border: none;")
        grades_lay.addWidget(g_sub)

        g_grid = QGridLayout()
        g_grid.setHorizontalSpacing(14)
        g_grid.setVerticalSpacing(8)

        self.spin_grade_5 = QSpinBox()
        self.spin_grade_5.setRange(50, 100)
        self.spin_grade_5.setSuffix(" %")
        self.spin_grade_5.setMinimumHeight(36)

        self.spin_grade_4 = QSpinBox()
        self.spin_grade_4.setRange(30, 99)
        self.spin_grade_4.setSuffix(" %")
        self.spin_grade_4.setMinimumHeight(36)

        self.spin_grade_3 = QSpinBox()
        self.spin_grade_3.setRange(10, 98)
        self.spin_grade_3.setSuffix(" %")
        self.spin_grade_3.setMinimumHeight(36)

        for col_idx, (label_text, widget) in enumerate([
            ("Оценка «5» от:", self.spin_grade_5),
            ("Оценка «4» от:", self.spin_grade_4),
            ("Оценка «3» от:", self.spin_grade_3),
        ]):
            lbl = QLabel(label_text)
            lbl.setStyleSheet("font-weight: 700; border: none;")
            g_grid.addWidget(lbl, 0, col_idx * 2)
            g_grid.addWidget(widget, 0, col_idx * 2 + 1)
            g_grid.setColumnStretch(col_idx * 2 + 1, 1)
            widget.valueChanged.connect(self._on_settings_widget_changed)

        grades_lay.addLayout(g_grid)

        self.lbl_grade_preview = QLabel()
        self.lbl_grade_preview.setWordWrap(True)
        self.lbl_grade_preview.setStyleSheet(
            f"background-color: {COLOR_CARD_BG_ALT}; border: 1px solid {COLOR_BORDER}; "
            f"border-radius: 2px; padding: 8px 12px; font-family: {FONT_MONO}; "
            f"font-size: 12px; font-weight: 700; color: {COLOR_PRIMARY_DARK};"
        )
        grades_lay.addWidget(self.lbl_grade_preview)
        lay.addWidget(grades_card)

        # ---- Нижний ряд: Параметры билета | Фото-контроль ----
        bottom_cards = QHBoxLayout()
        bottom_cards.setSpacing(12)

        # Карточка 2: Объём билета и таймер
        quiz_card, quiz_lay = _make_card("AdminQuizParamsCard", (16, 13, 16, 13))
        quiz_lay.setSpacing(8)
        q_hdr = QLabel("Экзаменационный билет и таймер")
        q_hdr.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        quiz_lay.addWidget(q_hdr)

        q_grid = QGridLayout()
        q_grid.setHorizontalSpacing(12)
        q_grid.setVerticalSpacing(8)

        self.spin_score_per_q = QSpinBox()
        self.spin_score_per_q.setRange(5, 600)
        self.spin_score_per_q.setSuffix(" сек.")
        self.spin_score_per_q.setMinimumHeight(36)

        self.spin_quiz_min = QSpinBox()
        self.spin_quiz_min.setRange(1, 50)
        self.spin_quiz_min.setSuffix(" вопр.")
        self.spin_quiz_min.setMinimumHeight(36)

        self.spin_quiz_max = QSpinBox()
        self.spin_quiz_max.setRange(1, 100)
        self.spin_quiz_max.setSuffix(" вопр.")
        self.spin_quiz_max.setMinimumHeight(36)

        self.spin_quiz_percent = QDoubleSpinBox()
        self.spin_quiz_percent.setRange(0.10, 1.00)
        self.spin_quiz_percent.setSingleStep(0.05)
        self.spin_quiz_percent.setDecimals(2)
        self.spin_quiz_percent.setMinimumHeight(36)

        for idx, (label_text, widget) in enumerate([
            ("Время на вопрос:", self.spin_score_per_q),
            ("Минимум вопросов:", self.spin_quiz_min),
            ("Максимум вопросов:", self.spin_quiz_max),
            ("Доля ТТХ в билете:", self.spin_quiz_percent),
        ]):
            lbl = QLabel(label_text)
            lbl.setStyleSheet("font-weight: 700; border: none;")
            q_grid.addWidget(lbl, idx, 0)
            q_grid.addWidget(widget, idx, 1)
            widget.valueChanged.connect(self._on_settings_widget_changed)

        q_grid.setColumnStretch(0, 1)
        q_grid.setColumnStretch(1, 1)
        quiz_lay.addLayout(q_grid)
        quiz_lay.addStretch()
        bottom_cards.addWidget(quiz_card, 1)

        # Карточка 3: Фото-контроль
        photo_q_card, pq_lay = _make_card("AdminPhotoQuizParamsCard", (16, 13, 16, 13))
        pq_lay.setSpacing(8)
        p_hdr = QLabel("Параметры режима «Фото-контроль»")
        p_hdr.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        pq_lay.addWidget(p_hdr)

        p_grid = QGridLayout()
        p_grid.setHorizontalSpacing(12)
        p_grid.setVerticalSpacing(8)

        self.spin_photo_options = QSpinBox()
        self.spin_photo_options.setRange(2, 8)
        self.spin_photo_options.setMinimumHeight(36)

        self.spin_photo_all = QSpinBox()
        self.spin_photo_all.setRange(1, 50)
        self.spin_photo_all.setMinimumHeight(36)

        self.spin_photo_radio = QSpinBox()
        self.spin_photo_radio.setRange(1, 50)
        self.spin_photo_radio.setMinimumHeight(36)

        self.spin_photo_sat = QSpinBox()
        self.spin_photo_sat.setRange(1, 50)
        self.spin_photo_sat.setMinimumHeight(36)

        for idx, (label_text, widget) in enumerate([
            ("Вариантов ответа:", self.spin_photo_options),
            ("Вопросов (все станции):", self.spin_photo_all),
            ("Вопросов (РРС):", self.spin_photo_radio),
            ("Вопросов (ССС):", self.spin_photo_sat),
        ]):
            lbl = QLabel(label_text)
            lbl.setStyleSheet("font-weight: 700; border: none;")
            p_grid.addWidget(lbl, idx, 0)
            p_grid.addWidget(widget, idx, 1)
            widget.valueChanged.connect(self._on_settings_widget_changed)

        p_grid.setColumnStretch(0, 1)
        p_grid.setColumnStretch(1, 1)
        pq_lay.addLayout(p_grid)
        pq_lay.addStretch()
        bottom_cards.addWidget(photo_q_card, 1)

        lay.addLayout(bottom_cards)
        lay.addStretch()

        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        # Нижняя панель сохранения параметров
        save_bar = QFrame()
        save_bar.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_CARD_BG}; "
            f"border: 1.5px solid {COLOR_PRIMARY_DARK}; border-radius: 3px; }}"
        )
        sb_lay = QHBoxLayout(save_bar)
        sb_lay.setContentsMargins(14, 10, 14, 10)
        sb_lay.setSpacing(12)

        self.settings_status_badge = QLabel()
        self.settings_status_badge.setStyleSheet("border: none;")
        sb_lay.addWidget(self.settings_status_badge)
        sb_lay.addStretch()

        self.btn_save_settings = QPushButton("Сохранить параметры контроля")
        self.btn_save_settings.setIcon(svg_icon("save", color=COLOR_TEXT_LIGHT, size=16))
        self.btn_save_settings.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_save_settings.setMinimumHeight(40)
        self.btn_save_settings.setMinimumWidth(250)
        self.btn_save_settings.setStyleSheet(BTN_SUCCESS_STYLE)
        self.btn_save_settings.clicked.connect(self._save_settings_clicked)
        sb_lay.addWidget(self.btn_save_settings)

        outer.addWidget(save_bar)

    def _load_settings_into_form(self):
        self._settings = load_settings(self._data_dir)
        widgets = [
            (self.spin_grade_5, self._settings["grade_5"]),
            (self.spin_grade_4, self._settings["grade_4"]),
            (self.spin_grade_3, self._settings["grade_3"]),
            (self.spin_score_per_q, self._settings["score_per_question"]),
            (self.spin_quiz_min, self._settings["quiz_min_questions"]),
            (self.spin_quiz_max, self._settings["quiz_max_questions"]),
            (self.spin_quiz_percent, self._settings["quiz_percent"]),
            (self.spin_photo_options, self._settings["photo_options_count"]),
            (self.spin_photo_all, self._settings["photo_questions_all"]),
            (self.spin_photo_radio, self._settings["photo_questions_radio"]),
            (self.spin_photo_sat, self._settings["photo_questions_satellite"]),
        ]
        for w, val in widgets:
            w.blockSignals(True)
            w.setValue(val)
            w.blockSignals(False)
        self._update_grade_preview()
        self._set_settings_dirty(False)

    def _collect_settings_from_form(self) -> dict:
        return {
            "score_per_question": self.spin_score_per_q.value(),
            "grade_5": self.spin_grade_5.value(),
            "grade_4": self.spin_grade_4.value(),
            "grade_3": self.spin_grade_3.value(),
            "quiz_min_questions": self.spin_quiz_min.value(),
            "quiz_max_questions": self.spin_quiz_max.value(),
            "quiz_percent": round(self.spin_quiz_percent.value(), 2),
            "photo_options_count": self.spin_photo_options.value(),
            "photo_questions_all": self.spin_photo_all.value(),
            "photo_questions_radio": self.spin_photo_radio.value(),
            "photo_questions_satellite": self.spin_photo_sat.value(),
        }

    def _update_grade_preview(self):
        g5 = self.spin_grade_5.value()
        g4 = self.spin_grade_4.value()
        g3 = self.spin_grade_3.value()
        if g5 > g4 > g3:
            self.lbl_grade_preview.setText(
                f"Шкала:  5 (≥ {g5}%)   |   4 ({g4}–{g5 - 1}%)   |   "
                f"3 ({g3}–{g4 - 1}%)   |   2 (< {g3}%)"
            )
        else:
            self.lbl_grade_preview.setText(
                "Внимание: пороги должны строго убывать (Оценка 5 > Оценка 4 > Оценка 3)."
            )

    def _on_settings_widget_changed(self, *_args):
        self._update_grade_preview()
        self._set_settings_dirty(True)

    def _save_settings_clicked(self) -> bool:
        raw = self._collect_settings_from_form()
        try:
            clean = validate_settings(raw)
            save_settings(clean, data_dir=self._data_dir)
        except Exception as exc:
            QMessageBox.warning(self, "Некорректные параметры", str(exc))
            return False

        self._settings = clean
        self._set_settings_dirty(False)
        self._refresh_header_meta()
        QMessageBox.information(
            self,
            "Параметры сохранены",
            "Критерии оценивания и настройки билетов сохранены локально.",
        )
        return True

    # ==========================================================================
    # ВКЛАДКА 3: СИНХРОНИЗАЦИЯ ПО ЛВС, ZIP И СМЕНА ПАРОЛЯ
    # ==========================================================================
    def _build_sync_tab(self):
        outer = QVBoxLayout(self.tab_sync)
        outer.setContentsMargins(10, 12, 10, 10)
        outer.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        body = QWidget()
        lay = QVBoxLayout(body)
        lay.setContentsMargins(2, 0, 2, 2)
        lay.setSpacing(10)

        # ---- Карточка 1: ЛВС-синхронизация ----
        lan_card, lan_lay = _make_card("AdminLanSyncCard", (15, 12, 15, 12))
        lan_lay.setSpacing(8)
        lan_hdr = QLabel("Синхронизация по локальной сети (полностью без Интернета)")
        lan_hdr.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        lan_lay.addWidget(lan_hdr)

        lan_sub = QLabel(
            "Передайте обновлённый каталог станций, ТТХ, фотографии и настройки на «Сервер_Преподаватель». "
            "Сервер сразу применит обновления, а все подключающиеся курсанты получат их автоматически."
        )
        lan_sub.setWordWrap(True)
        lan_sub.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; border: none;")
        lan_lay.addWidget(lan_sub)

        ip_row = QHBoxLayout()
        ip_row.setSpacing(8)

        self.sync_ip_input = QLineEdit()
        self.sync_ip_input.setMinimumHeight(36)
        self.sync_ip_input.setPlaceholderText("IP-адрес сервера (например: 192.168.1.10 или 127.0.0.1)")
        ip_row.addWidget(self.sync_ip_input, 1)

        self.btn_find_server = QPushButton("Найти в ЛВС")
        self.btn_find_server.setIcon(svg_icon("search", color=COLOR_TEXT_PRIMARY, size=15))
        self.btn_find_server.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_find_server.setMinimumHeight(36)
        self.btn_find_server.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_find_server.clicked.connect(self._find_server_clicked)
        ip_row.addWidget(self.btn_find_server)

        self.btn_check_server = QPushButton("Проверить связь")
        self.btn_check_server.setIcon(svg_icon("lan", color=COLOR_TEXT_PRIMARY, size=15))
        self.btn_check_server.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_check_server.setMinimumHeight(36)
        self.btn_check_server.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_check_server.clicked.connect(self._check_server_clicked)
        ip_row.addWidget(self.btn_check_server)
        lan_lay.addLayout(ip_row)

        self.lbl_sync_status = QLabel("Статус связи: сервер не выбран")
        self.lbl_sync_status.setWordWrap(True)
        self.lbl_sync_status.setStyleSheet(
            f"background-color: {COLOR_CARD_BG_ALT}; border: 1px solid {COLOR_BORDER}; "
            f"border-radius: 2px; padding: 6px 10px; font-family: {FONT_MONO}; font-size: 12px;"
        )
        lan_lay.addWidget(self.lbl_sync_status)

        sync_btns = QHBoxLayout()
        sync_btns.setSpacing(10)

        self.btn_push_server = QPushButton("Отправить на сервер (Push)")
        self.btn_push_server.setIcon(svg_icon("upload", color=COLOR_TEXT_LIGHT, size=16))
        self.btn_push_server.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_push_server.setMinimumHeight(38)
        self.btn_push_server.setStyleSheet(BTN_PRIMARY_STYLE)
        self.btn_push_server.clicked.connect(self._push_to_server_clicked)
        sync_btns.addWidget(self.btn_push_server, 1)

        self.btn_pull_server = QPushButton("Загрузить с сервера (Pull)")
        self.btn_pull_server.setIcon(svg_icon("download", color=COLOR_TEXT_PRIMARY, size=16))
        self.btn_pull_server.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_pull_server.setMinimumHeight(38)
        self.btn_pull_server.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_pull_server.clicked.connect(self._pull_from_server_clicked)
        sync_btns.addWidget(self.btn_pull_server, 1)

        lan_lay.addLayout(sync_btns)
        lay.addWidget(lan_card)

        # ---- Карточка 2: Экспорт / Импорт ZIP ----
        zip_card, zip_lay = _make_card("AdminZipCard", (15, 12, 15, 12))
        zip_lay.setSpacing(8)
        zip_hdr = QLabel("Резервное копирование и перенос через ZIP (флеш-накопитель)")
        zip_hdr.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        zip_lay.addWidget(zip_hdr)

        self.chk_export_auth = QCheckBox("Включить в ZIP-архив хэш пароля преподавателя")
        self.chk_export_auth.setStyleSheet("font-size: 13px; border: none;")
        zip_lay.addWidget(self.chk_export_auth)

        zip_btns = QHBoxLayout()
        zip_btns.setSpacing(10)

        self.btn_export_zip = QPushButton("Экспортировать конфигурацию в ZIP...")
        self.btn_export_zip.setIcon(svg_icon("download", color=COLOR_TEXT_PRIMARY, size=16))
        self.btn_export_zip.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_export_zip.setMinimumHeight(38)
        self.btn_export_zip.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_export_zip.clicked.connect(self._export_zip_clicked)
        zip_btns.addWidget(self.btn_export_zip, 1)

        self.btn_import_zip = QPushButton("Импортировать конфигурацию из ZIP...")
        self.btn_import_zip.setIcon(svg_icon("upload", color=COLOR_TEXT_PRIMARY, size=16))
        self.btn_import_zip.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_import_zip.setMinimumHeight(38)
        self.btn_import_zip.setStyleSheet(BTN_SECONDARY_STYLE)
        self.btn_import_zip.clicked.connect(self._import_zip_clicked)
        zip_btns.addWidget(self.btn_import_zip, 1)

        zip_lay.addLayout(zip_btns)
        lay.addWidget(zip_card)

        # ---- Карточка 3: Смена пароля ----
        pwd_card, pwd_lay = _make_card("AdminPasswordCard", (15, 12, 15, 12))
        pwd_lay.setSpacing(8)
        pwd_hdr = QLabel("Смена пароля привилегированного режима")
        pwd_hdr.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        pwd_lay.addWidget(pwd_hdr)

        pwd_sub = QLabel(
            "Пароль не сохраняется в открытом виде ни в одном файле — записывается только "
            "солёный хэш PBKDF2-HMAC-SHA256."
        )
        pwd_sub.setWordWrap(True)
        pwd_sub.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; border: none;")
        pwd_lay.addWidget(pwd_sub)

        pwd_grid = QGridLayout()
        pwd_grid.setHorizontalSpacing(12)
        pwd_grid.setVerticalSpacing(6)

        self.edit_old_pwd = QLineEdit()
        self.edit_old_pwd.setEchoMode(QLineEdit.Password)
        self.edit_old_pwd.setMinimumHeight(34)
        self.edit_old_pwd.setPlaceholderText("Текущий пароль")

        self.edit_new_pwd = QLineEdit()
        self.edit_new_pwd.setEchoMode(QLineEdit.Password)
        self.edit_new_pwd.setMinimumHeight(34)
        self.edit_new_pwd.setPlaceholderText("Новый пароль (минимум 6 символов)")

        self.edit_confirm_pwd = QLineEdit()
        self.edit_confirm_pwd.setEchoMode(QLineEdit.Password)
        self.edit_confirm_pwd.setMinimumHeight(34)
        self.edit_confirm_pwd.setPlaceholderText("Подтверждение нового пароля")

        for r_idx, (title, field) in enumerate([
            ("Текущий пароль:", self.edit_old_pwd),
            ("Новый пароль:", self.edit_new_pwd),
            ("Повтор нового пароля:", self.edit_confirm_pwd),
        ]):
            lbl = QLabel(title)
            lbl.setStyleSheet("font-weight: 700; border: none;")
            pwd_grid.addWidget(lbl, r_idx, 0)
            pwd_grid.addWidget(field, r_idx, 1)

        pwd_grid.setColumnStretch(0, 1)
        pwd_grid.setColumnStretch(1, 2)
        pwd_lay.addLayout(pwd_grid)

        self.btn_change_pwd = QPushButton("Обновить пароль")
        self.btn_change_pwd.setIcon(svg_icon("key", color=COLOR_TEXT_LIGHT, size=16))
        self.btn_change_pwd.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_change_pwd.setMinimumHeight(36)
        self.btn_change_pwd.setMinimumWidth(200)
        self.btn_change_pwd.setStyleSheet(BTN_PRIMARY_STYLE)
        self.btn_change_pwd.clicked.connect(self._change_password_clicked)
        pwd_lay.addWidget(self.btn_change_pwd, 0, Qt.AlignRight)

        lay.addWidget(pwd_card)
        lay.addStretch()

        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

    def _resolve_server_client(self) -> ApiClient | None:
        raw_ip = (self.sync_ip_input.text() or "").strip()
        if not raw_ip:
            QMessageBox.warning(self, "Не указан сервер", "Введите IP-адрес сервера или нажмите «Найти в ЛВС».")
            return None
        found = try_direct_ip(raw_ip)
        if not found:
            self.lbl_sync_status.setText(f"Сервер по адресу «{raw_ip}» не отвечает.")
            return None
        ip, port = found
        self.sync_ip_input.setText(f"{ip}:{port}" if port != 5000 else ip)
        return ApiClient(ip, port)

    def _find_server_clicked(self):
        finder = ServerFinder()
        if finder.find(timeout=2.5):
            ip, port = finder.found_ip, finder.found_port
            self.sync_ip_input.setText(f"{ip}:{port}" if port != 5000 else ip)
            self._check_server_clicked()
        else:
            self.lbl_sync_status.setText("Автоматический поиск в подсети не обнаружил активный сервер.")

    def _check_server_clicked(self):
        client = self._resolve_server_client()
        if not client:
            return
        info = client.quiz_info()
        remote_ver = (info or {}).get("config_version", "неизвестна")
        local_ver = compute_config_version(self._data_dir)
        state = "совпадают" if remote_ver == local_ver else "требуется синхронизация"
        self.lbl_sync_status.setText(
            f"Связь установлена ({client.base_url})  |  Версия сервера: {remote_ver}  |  "
            f"Локальная: {local_ver} ({state})"
        )

    def _ensure_saved_before_transfer(self) -> bool:
        if self._dirty_stations or self._dirty_settings:
            ans = QMessageBox.question(
                self,
                "Несохранённые изменения",
                "В редакторе есть несохранённые изменения. Сохранить их на диск перед отправкой/экспортом?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            )
            if ans == QMessageBox.Cancel:
                return False
            if ans == QMessageBox.Yes:
                if self._dirty_stations and not self._save_stations_clicked():
                    return False
                if self._dirty_settings and not self._save_settings_clicked():
                    return False
        return True

    def _push_to_server_clicked(self):
        if not self._ensure_saved_before_transfer():
            return
        client = self._resolve_server_client()
        if not client:
            return

        payload = build_sync_payload(self._data_dir, self._images_dir, include_images=True)
        auth_pwd = self._server_auth_password or self._session_password
        if not auth_pwd:
            entered, ok = QInputDialog.getText(
                self,
                "Авторизация на сервере",
                "Введите текущий пароль администратора на сервере:",
                QLineEdit.Password,
            )
            if not ok or not entered:
                return
            auth_pwd = entered
            self._server_auth_password = entered

        payload["password"] = auth_pwd
        if self._pending_server_auth_hash:
            payload["new_auth_hash"] = self._pending_server_auth_hash

        status_code, resp = client.push_admin_config(payload)
        ok_push = (status_code == 200 and (resp or {}).get("status") == "ok")
        if status_code == 403 or (not ok_push and "парол" in (resp or {}).get("message", "").lower()):
            entered, ok = QInputDialog.getText(
                self,
                "Пароль на сервере отличается",
                "Сервер отклонил текущий пароль. Введите действующий пароль сервера:",
                QLineEdit.Password,
            )
            if ok and entered:
                payload["password"] = entered
                payload["new_auth_hash"] = load_admin_hash(self._data_dir)
                status_code, resp = client.push_admin_config(payload)
                ok_push = (status_code == 200 and (resp or {}).get("status") == "ok")
                if ok_push:
                    self._server_auth_password = self._session_password or entered

        if not ok_push:
            msg = (resp or {}).get("message", "Не удалось отправить конфигурацию.")
            self.lbl_sync_status.setText(f"Ошибка отправки: {msg}")
            QMessageBox.warning(self, "Ошибка синхронизации", msg)
            return

        if self._pending_server_auth_hash:
            self._server_auth_password = self._session_password
            self._pending_server_auth_hash = ""

        ver = resp.get("config_version", "—")
        cnt = resp.get("stations_count", len(self._stations))
        imgs = resp.get("images_count", 0)
        self.lbl_sync_status.setText(
            f"Успешно отправлено на {client.base_url}: станций {cnt}, фото {imgs}, версия {ver}"
        )
        QMessageBox.information(
            self,
            "Отправка завершена",
            f"Сервер успешно обновил конфигурацию.\nСтанций: {cnt}, изображений: {imgs}, версия: {ver}.",
        )

    def _pull_from_server_clicked(self):
        client = self._resolve_server_client()
        if not client:
            return
        if QMessageBox.question(
            self,
            "Загрузить с сервера",
            "Заменить локальный каталог станций, фото и критерии оценивания версией с сервера?",
            QMessageBox.Yes | QMessageBox.No,
        ) != QMessageBox.Yes:
            return

        bundle = client.get_sync_bundle()
        if not bundle or not bundle.get("stations"):
            QMessageBox.warning(self, "Ошибка загрузки", "Сервер не вернул корректный пакет конфигурации.")
            return

        try:
            res = apply_sync_payload(
                bundle,
                data_dir=self._data_dir,
                images_dir=self._images_dir,
                allow_auth_update=False,
            )
            reload_stations()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка применения", str(exc))
            return

        self._stations = copy.deepcopy(load_stations_data(self._data_dir))
        self._current_station_idx = -1
        self._populate_station_list(select_idx=0 if self._stations else None)
        self._load_settings_into_form()
        self._set_stations_dirty(False)
        self._refresh_header_meta()

        self.lbl_sync_status.setText(
            f"Загружено с {client.base_url}: станций {res['stations_count']}, "
            f"фото {res['images_count']}, версия {res['config_version']}"
        )
        QMessageBox.information(
            self,
            "Загрузка завершена",
            f"Локальная конфигурация обновлена с сервера (версия {res['config_version']}).",
        )

    def _export_zip_clicked(self):
        if not self._ensure_saved_before_transfer():
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить конфигурацию в ZIP-архив",
            "skrss_config_backup.zip",
            "ZIP-архивы (*.zip)",
        )
        if not path:
            return
        try:
            count = export_config_zip(
                path,
                data_dir=self._data_dir,
                images_dir=self._images_dir,
                include_auth=self.chk_export_auth.isChecked(),
            )
            QMessageBox.information(
                self,
                "Экспорт завершён",
                f"Архив создан: {path}\nУпаковано файлов: {count}.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка экспорта", str(exc))

    def _import_zip_clicked(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите ZIP-архив конфигурации",
            "",
            "ZIP-архивы (*.zip)",
        )
        if not path:
            return
        if QMessageBox.question(
            self,
            "Импорт конфигурации",
            "Заменить текущие станции, фотографии и настройки данными из выбранного архива?",
            QMessageBox.Yes | QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        try:
            res = import_config_zip(path, data_dir=self._data_dir, images_dir=self._images_dir)
            reload_stations()
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка импорта", str(exc))
            return

        self._stations = copy.deepcopy(load_stations_data(self._data_dir))
        self._current_station_idx = -1
        self._populate_station_list(select_idx=0 if self._stations else None)
        self._load_settings_into_form()
        self._set_stations_dirty(False)
        self._refresh_header_meta()

        QMessageBox.information(
            self,
            "Импорт завершён",
            f"Загружено станций: {res['stations_count']}, изображений: {res['images_count']}.\n"
            f"Новая версия: {res['version']}.",
        )

    def _change_password_clicked(self):
        old_pwd = self.edit_old_pwd.text()
        new_pwd = self.edit_new_pwd.text()
        confirm_pwd = self.edit_confirm_pwd.text()

        if not old_pwd or not verify_password(old_pwd, load_admin_hash(self._data_dir)):
            QMessageBox.warning(self, "Ошибка", "Текущий пароль указан неверно.")
            return
        if len(new_pwd) < 6:
            QMessageBox.warning(self, "Ошибка", "Новый пароль должен содержать не менее 6 символов.")
            return
        if new_pwd != confirm_pwd:
            QMessageBox.warning(self, "Ошибка", "Новый пароль и его подтверждение не совпадают.")
            return

        new_hash = hash_password(new_pwd)
        save_admin_hash(new_hash, data_dir=self._data_dir)
        if not self._server_auth_password:
            self._server_auth_password = old_pwd
        self._pending_server_auth_hash = new_hash
        self._session_password = new_pwd

        self.edit_old_pwd.clear()
        self.edit_new_pwd.clear()
        self.edit_confirm_pwd.clear()

        QMessageBox.information(
            self,
            "Пароль обновлён",
            "Новый пароль сохранён в виде криптографического хэша PBKDF2-SHA256.\n"
            "При отправке конфигурации на сервер (Push) новый пароль также будет передан на сервер.",
        )

    def closeEvent(self, event):
        if self._dirty_stations or self._dirty_settings:
            ans = QMessageBox.question(
                self,
                "Выход из редактора",
                "Остались несохранённые изменения. Сохранить их перед закрытием?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            )
            if ans == QMessageBox.Cancel:
                event.ignore()
                return
            if ans == QMessageBox.Yes:
                if self._dirty_stations and not self._save_stations_clicked():
                    event.ignore()
                    return
                if self._dirty_settings and not self._save_settings_clicked():
                    event.ignore()
                    return

        self._session_password = ""
        self._server_auth_password = ""
        self._pending_server_auth_hash = ""
        super().closeEvent(event)
