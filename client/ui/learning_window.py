"""
Окно режима обучения (каталог станций, ТТХ, фото и самопроверка)
в стиле «Инженерное КБ».
"""

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QListWidget,
    QListWidgetItem, QLabel, QTextEdit, QPushButton, QTabWidget,
    QSplitter, QMessageBox, QSizePolicy, QLineEdit, QDialog,
    QFrame
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QColor, QCursor

from logic.data_loader import load_stations, get_cached_pixmap
from logic.specs_formatter import build_specs_html

from styles import (
    COLOR_PRIMARY, COLOR_PRIMARY_DARK,
    COLOR_PRIMARY_PALE, COLOR_BG_MAIN, COLOR_CHROME, COLOR_CARD_BG, COLOR_CARD_BG_ALT,
    COLOR_BORDER, COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED, COLOR_WHITE,
    COLOR_SUCCESS, COLOR_SUCCESS_BG,
    FONT_DISPLAY, FONT_MONO,
    BTN_PRIMARY_STYLE, BTN_SECONDARY_STYLE,
    make_badge_html, svg_icon, svg_pixmap
)


class ImageViewerDialog(QDialog):
    """Полноразмерный модальный просмотр фото станции на контрастной белой подложке."""

    def __init__(self, pixmap, title_text, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Просмотр: {title_text}")
        self.resize(980, 720)
        self.setMinimumSize(680, 500)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Верхняя панель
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

        strip_lbl = QLabel("ПРОСМОТР ФОТОМАТЕРИАЛА  ·  ПОЛНЫЙ РАЗМЕР")
        strip_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_lbl)
        strip_lay.addStretch()

        tag_lbl = QLabel(f"{title_text} · 100%")
        tag_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(tag_lbl)
        root.addWidget(top_strip)

        # Контент
        body = QVBoxLayout()
        body.setContentsMargins(24, 16, 24, 20)
        body.setSpacing(12)

        header = QLabel(title_text)
        header.setAlignment(Qt.AlignCenter)
        header.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 20px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK};"
        )
        body.addWidget(header)

        img_frame = QFrame()
        img_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {COLOR_WHITE};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        frame_layout = QVBoxLayout(img_frame)
        frame_layout.setContentsMargins(12, 12, 12, 12)

        self.label = QLabel()
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.label.setStyleSheet("border: none; background: transparent;")
        self.pixmap = pixmap

        frame_layout.addWidget(self.label)
        body.addWidget(img_frame, 1)

        close_btn = QPushButton("Закрыть просмотр")
        close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        close_btn.setMinimumHeight(42)
        close_btn.setMinimumWidth(190)
        close_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        close_btn.clicked.connect(self.close)
        body.addWidget(close_btn, 0, Qt.AlignCenter)

        root.addLayout(body)
        self.update_image()

    def update_image(self):
        if not self.pixmap:
            return
        w = max(400, self.label.width() - 20)
        h = max(300, self.label.height() - 20)
        if getattr(self, "_last_img_size", None) == (w, h):
            return
        self._last_img_size = (w, h)
        self.label.setPixmap(
            self.pixmap.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def showEvent(self, event):
        super().showEvent(event)
        self.update_image()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_image()


class StationListWidget(QWidget):
    """Вкладка категории станций: левый каталог с поиском и правая карточка ТТХ."""

    def __init__(self, category, parent_window):
        super().__init__()
        self.category = category
        self.parent_window = parent_window
        self.stations = [s for s in load_stations() if s["category"] == category]
        self.filtered_stations = list(self.stations)
        self.studied = parent_window.studied
        self.current_station = None
        self.current_pixmap = None

        self._icon_done = svg_icon("check", color=COLOR_SUCCESS, size=15)
        self._icon_todo = svg_icon("circle", color=COLOR_BORDER, size=13)

        self.init_ui()

    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # Левая панель: Поиск и список станций
        left = QWidget()
        left.setMinimumWidth(260)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 12, 0)
        left_layout.setSpacing(10)

        list_header = QHBoxLayout()
        list_title = QLabel("Список станций:")
        list_title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 16px; font-weight: 700;"
        )
        list_header.addWidget(list_title)
        list_header.addStretch()

        self.progress_label = QLabel()
        list_header.addWidget(self.progress_label, 0, Qt.AlignRight)
        left_layout.addLayout(list_header)

        # Поиск с векторной иконкой
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Поиск по названию...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.addAction(
            svg_icon("search", color=COLOR_TEXT_MUTED, size=16),
            QLineEdit.LeadingPosition,
        )
        self.search_input.textChanged.connect(self.on_search_changed)
        left_layout.addWidget(self.search_input)

        # Список станций
        self.list_widget = QListWidget()
        self.list_widget.setIconSize(QSize(15, 15))
        self.list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.list_widget.currentRowChanged.connect(self.on_station_selected)
        left_layout.addWidget(self.list_widget)

        # Правая панель: Детальная карточка станции
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(12, 0, 0, 0)
        right_layout.setSpacing(12)

        # Шапка выбранной станции
        title_card = QFrame()
        title_card.setStyleSheet(f"""
            QFrame {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        t_layout = QHBoxLayout(title_card)
        t_layout.setContentsMargins(18, 12, 18, 12)
        t_layout.setSpacing(12)

        self.title_label = QLabel("Выберите станцию из списка слева")
        self.title_label.setWordWrap(True)
        self.title_label.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 21px; font-weight: 700; border: none;"
        )
        t_layout.addWidget(self.title_label, 1)

        cat_tag = "РАДИОРЕЛЕЙНАЯ (РРС)" if self.category == "radio" else "СПУТНИКОВАЯ (ССС)"
        cat_lbl = QLabel(cat_tag)
        cat_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; color: {COLOR_PRIMARY}; "
            "font-size: 11px; font-weight: 700; border: none;"
        )
        t_layout.addWidget(cat_lbl)

        self.station_status_badge = QLabel()
        self.station_status_badge.setStyleSheet("border: none;")
        t_layout.addWidget(self.station_status_badge)
        right_layout.addWidget(title_card)

        # Контейнер фото на чистом белом фоне (для читаемости чёрных выносок на схемах)
        self.img_card = QFrame()
        self.img_card.setCursor(QCursor(Qt.PointingHandCursor))
        self.img_card.setStyleSheet(f"""
            QFrame#PhotoViewport {{
                background-color: {COLOR_WHITE};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
            QFrame#PhotoViewport:hover {{
                border-color: {COLOR_PRIMARY};
            }}
        """)
        self.img_card.setObjectName("PhotoViewport")
        img_layout = QVBoxLayout(self.img_card)
        img_layout.setContentsMargins(8, 8, 8, 8)
        img_layout.setSpacing(6)

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setMinimumHeight(200)
        self.image_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.image_label.setStyleSheet("border: none; background: transparent;")
        img_layout.addWidget(self.image_label, 1)

        # Полоса увеличения фото с векторной иконкой лупы
        self._zoom_bar = QFrame()
        self._zoom_bar.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_CHROME}; "
            f"border: 1px solid {COLOR_BORDER}; border-radius: 2px; }}"
        )
        zoom_lay = QHBoxLayout(self._zoom_bar)
        zoom_lay.setContentsMargins(10, 4, 10, 4)
        zoom_lay.setSpacing(6)
        zoom_lay.addStretch()

        zoom_ico = QLabel()
        zoom_ico.setPixmap(svg_pixmap("zoom", color=COLOR_PRIMARY_DARK, size=14))
        zoom_ico.setStyleSheet("border: none; background: transparent;")
        zoom_lay.addWidget(zoom_ico)

        self.zoom_hint = QLabel("Нажмите на фото для просмотра в полном размере")
        self.zoom_hint.setAlignment(Qt.AlignCenter)
        self.zoom_hint.setStyleSheet(
            f"color: {COLOR_PRIMARY_DARK}; font-size: 12px; font-weight: 600; "
            "border: none; background: transparent;"
        )
        zoom_lay.addWidget(self.zoom_hint)
        zoom_lay.addStretch()

        img_layout.addWidget(self._zoom_bar)
        self.img_card.mousePressEvent = self.open_full_image
        right_layout.addWidget(self.img_card, 3)

        # Карточка назначения и ТТХ
        self.info_text = QTextEdit()
        self.info_text.setReadOnly(True)
        self.info_text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.info_text.setStyleSheet(f"""
            QTextEdit {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
                padding: 12px 14px;
            }}
        """)
        right_layout.addWidget(self.info_text, 4)

        # Кнопка самопроверки
        self.study_button = QPushButton("Пройти самопроверку по станции  →")
        self.study_button.setCursor(QCursor(Qt.PointingHandCursor))
        self.study_button.setEnabled(False)
        self.study_button.setMinimumHeight(46)
        self.study_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.study_button.setStyleSheet(BTN_PRIMARY_STYLE)
        self.study_button.clicked.connect(self.start_quiz)
        right_layout.addWidget(self.study_button)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

        layout.addWidget(splitter)
        self.refresh_list()

    def on_search_changed(self, text):
        query = text.strip().lower()
        if not query:
            self.filtered_stations = list(self.stations)
        else:
            self.filtered_stations = [
                s for s in self.stations
                if query in s["name"].lower() or query in s.get("purpose", "").lower()
            ]
        self.refresh_list()

    def refresh_list(self):
        self.list_widget.clear()
        studied_count = sum(1 for s in self.stations if s["id"] in self.studied)
        total_count = len(self.stations)

        self.progress_label.setText(
            make_badge_html(
                f"{studied_count} / {total_count} изучено",
                COLOR_PRIMARY_PALE,
                COLOR_PRIMARY,
                COLOR_PRIMARY,
            )
        )

        for s in self.filtered_stations:
            is_done = s["id"] in self.studied
            item = QListWidgetItem(s["name"])
            item.setIcon(self._icon_done if is_done else self._icon_todo)
            item.setData(Qt.UserRole, s["id"])
            if is_done:
                item.setForeground(QColor(COLOR_SUCCESS))
            self.list_widget.addItem(item)

        if self.filtered_stations:
            self.list_widget.setCurrentRow(0)
        if hasattr(self.parent_window, "update_header_progress"):
            self.parent_window.update_header_progress()

    def on_station_selected(self, row):
        if not hasattr(self, "title_label") or not hasattr(self, "info_text") or not hasattr(self, "station_status_badge"):
            return
        if row < 0 or row >= len(self.filtered_stations):
            return
        station = self.filtered_stations[row]
        self.current_station = station

        self.title_label.setText(station["name"])

        is_done = station["id"] in self.studied
        if is_done:
            self.station_status_badge.setText(
                make_badge_html("Изучено", COLOR_SUCCESS_BG, COLOR_SUCCESS, COLOR_SUCCESS)
            )
        else:
            self.station_status_badge.setText(
                make_badge_html("Не изучено", COLOR_CARD_BG_ALT, COLOR_TEXT_MUTED, COLOR_BORDER)
            )

        self.current_pixmap = None

        if station.get("image"):
            pix = get_cached_pixmap(station["image"])
            if pix and not pix.isNull():
                self.current_pixmap = pix
                self.update_image()
                self._zoom_bar.show()
                self.zoom_hint.show()
            else:
                self._last_img_key = None
                self.image_label.clear()
                self.image_label.setText(f"(изображение не найдено: {station['image']})")
                self.image_label.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 13px; border: none;")
                self._zoom_bar.hide()
                self.zoom_hint.hide()
        else:
            self._last_img_key = None
            self.image_label.clear()
            self.image_label.setText("(изображение отсутствует)")
            self.image_label.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 13px; border: none;")
            self._zoom_bar.hide()
            self.zoom_hint.hide()

        purpose = station.get("purpose", "—")
        specs_html = build_specs_html(station)

        html = f"""
        <table width="100%" cellspacing="0" cellpadding="10" style="background-color: {COLOR_BG_MAIN}; border: 1px solid {COLOR_BORDER}; margin-bottom: 12px;">
            <tr><td>
                <b style="color: {COLOR_PRIMARY_DARK}; font-size: 14px;">Назначение комплекса:</b>
                <p style="color: {COLOR_TEXT_PRIMARY}; font-size: 13px; line-height: 1.45; margin: 4px 0 0 0;">{purpose}</p>
            </td></tr>
        </table>
        {specs_html}
        """

        self.info_text.setHtml(html)
        self.study_button.setEnabled(True)

    def update_image(self):
        if not self.current_pixmap:
            return
        w = max(200, self.image_label.width() - 16)
        h = max(150, self.image_label.height() - 16)
        cache_key = (self.current_pixmap.cacheKey(), w, h)
        if getattr(self, "_last_img_key", None) == cache_key:
            return
        self._last_img_key = cache_key
        self.image_label.setPixmap(
            self.current_pixmap.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def open_full_image(self, event):
        if self.current_pixmap and self.current_station:
            dialog = ImageViewerDialog(self.current_pixmap, self.current_station["name"], self)
            dialog.exec_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_image()

    def start_quiz(self):
        from ui.quiz_dialog import QuizDialog
        dialog = QuizDialog(
            station=self.current_station,
            parent=self,
            is_control=False,
        )
        result = dialog.exec_()

        if result != QuizDialog.Accepted:
            return

        data = dialog.result_data or {}
        grade = data.get("grade", 0)
        percent = data.get("percent", 0)
        correct = data.get("correct_count", 0)
        total = data.get("total", 0)

        if grade == 5:
            self.studied.add(self.current_station["id"])
            self.refresh_list()
            QMessageBox.information(
                self,
                "Зачёт получен!",
                f"Станция «{self.current_station['name']}» успешно усвоена.\n\n"
                f"Оценка: 5 ({percent:.1f}%)\n"
                f"Правильных ответов: {correct} из {total}"
            )
        else:
            QMessageBox.warning(
                self,
                "Требуется повторение",
                f"Для зачёта требуется оценка 5 (не менее 90% правильных ответов).\n\n"
                f"Ваш результат: {grade} ({percent:.1f}%)\n"
                f"Правильных: {correct} из {total}\n\n"
                f"Повторите характеристики станции и попробуйте снова."
            )


class LearningWindow(QMainWindow):
    """Окно каталога станций с разделением на РРС и ССС."""

    def __init__(self, back_callback):
        super().__init__()
        self.back_callback = back_callback
        self.studied = set()
        self._total_stations = len(load_stations())

        self.setWindowTitle("Режим обучения — Каталог и ТТХ станций")
        self.resize(1320, 840)
        self.setMinimumSize(960, 660)
        self.setStyleSheet(f"QMainWindow {{ background-color: {COLOR_BG_MAIN}; }}")

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Верхняя формулярная полоса
        top_strip = QFrame()
        top_strip.setFixedHeight(38)
        top_strip.setStyleSheet(
            f"background-color: {COLOR_CHROME}; "
            f"border: none; border-bottom: 1.5px solid {COLOR_PRIMARY_DARK};"
        )
        strip_lay = QHBoxLayout(top_strip)
        strip_lay.setContentsMargins(18, 0, 18, 0)
        strip_lay.setSpacing(10)

        bar = QFrame()
        bar.setFixedSize(7, 16)
        bar.setStyleSheet(f"background-color: {COLOR_PRIMARY}; border: none;")
        strip_lay.addWidget(bar)

        strip_lbl = QLabel("ОБУЧЕНИЕ  ·  КАТАЛОГ СТАНЦИЙ, ТТХ И ФОТО")
        strip_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_lbl)
        strip_lay.addStretch()

        self._header_progress_lbl = QLabel(f"ИЗУЧЕНО: 0 / {self._total_stations}")
        self._header_progress_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(self._header_progress_lbl)
        root.addWidget(top_strip)

        # Основной блок
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 14, 20, 18)
        layout.setSpacing(12)

        # Верхняя навигация
        top = QHBoxLayout()
        top.setSpacing(14)

        back_btn = QPushButton("На главный экран")
        back_btn.setIcon(svg_icon("back", color=COLOR_PRIMARY_DARK, size=16))
        back_btn.setIconSize(QSize(16, 16))
        back_btn.setCursor(QCursor(Qt.PointingHandCursor))
        back_btn.setMinimumHeight(40)
        back_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        back_btn.clicked.connect(self.go_back)
        top.addWidget(back_btn)

        window_title = QLabel("Учебный каталог средств связи")
        window_title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 19px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK};"
        )
        top.addWidget(window_title)
        top.addStretch()
        layout.addLayout(top)

        # Вкладки категорий
        self.tabs = QTabWidget()
        self.tabs.tabBar().setElideMode(Qt.ElideNone)
        self.tabs.tabBar().setExpanding(True)
        self.tabs.setIconSize(QSize(18, 18))

        radio_widget = StationListWidget("radio", self)
        sat_widget = StationListWidget("satellite", self)

        self.tabs.addTab(
            radio_widget,
            svg_icon("radar", color=COLOR_PRIMARY_DARK, size=18),
            "Радиорелейные станции",
        )
        self.tabs.addTab(
            sat_widget,
            svg_icon("dish", color=COLOR_PRIMARY_DARK, size=18),
            "Спутниковые станции",
        )
        layout.addWidget(self.tabs)
        root.addLayout(layout)

        self.update_header_progress()

    def update_header_progress(self):
        if hasattr(self, "_header_progress_lbl"):
            self._header_progress_lbl.setText(
                f"ИЗУЧЕНО: {len(self.studied)} / {self._total_stations}"
            )

    def go_back(self):
        self.close()

    def closeEvent(self, event):
        if self.back_callback:
            self.back_callback()
            self.back_callback = None
        super().closeEvent(event)
