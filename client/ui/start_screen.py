"""
Стартовый экран клиентского приложения в стиле «Инженерное КБ».
"""

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSizePolicy, QMessageBox, QFrame
)
from PyQt5.QtCore import Qt, pyqtSignal, QRectF, QSize
from PyQt5.QtGui import QCursor, QPainter, QPainterPath

from logic.data_loader import load_stations, reload_stations, get_cached_pixmap
from styles import (
    COLOR_PRIMARY, COLOR_PRIMARY_DARK, COLOR_PRIMARY_HOVER, COLOR_PRIMARY_PALE,
    COLOR_BG_MAIN, COLOR_CHROME, COLOR_CARD_BG, COLOR_CARD_BG_ALT, COLOR_BORDER,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED, COLOR_TEXT_LIGHT,
    COLOR_SUCCESS, COLOR_SUCCESS_BG,
    FONT_DISPLAY, FONT_MONO,
    BTN_PRIMARY_STYLE, BTN_SECONDARY_STYLE,
    svg_icon, svg_pixmap, make_svg_badge
)


class _HeroArtwork(QWidget):
    """Отображает ключевую иллюстрацию комплекса с аккуратным кадрированием (cover)."""

    def __init__(self, pixmap, parent=None):
        super().__init__(parent)
        self._pixmap = pixmap
        self.setMinimumSize(360, 260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def setPixmap(self, pixmap):
        self._pixmap = pixmap
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        rect = self.rect()
        painter.fillRect(rect, Qt.white)

        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                rect.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
            sx = max(0, (scaled.width() - rect.width()) // 2)
            sy = max(0, (scaled.height() - rect.height()) // 2)
            path = QPainterPath()
            path.addRect(QRectF(rect))
            painter.setClipPath(path)
            painter.drawPixmap(0, 0, scaled, sx, sy, rect.width(), rect.height())
        painter.end()


class ModeCard(QFrame):
    """Интерактивная карточка выбора режима работы («Инженерное КБ»)."""

    clicked = pyqtSignal()

    def __init__(
        self,
        title,
        btn_text,
        is_primary=True,
        parent=None,
        *,
        tag="",
        description="",
        icon_name="book",
    ):
        super().__init__(parent)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setMinimumHeight(170)

        border_hover = COLOR_PRIMARY if is_primary else COLOR_PRIMARY_DARK
        self.normal_style = f"""
            QFrame {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """
        self.hover_style = f"""
            QFrame {{
                background-color: #FFFFFF;
                border: 2px solid {border_hover};
                border-radius: 3px;
            }}
        """
        self.setStyleSheet(self.normal_style)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)

        # Верхняя строка: технический код модуля + векторная иконка
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)

        tag_text = tag or ("01  /  ТЕОРИЯ И ТТХ" if is_primary else "02  /  СЕТЕВОЙ ЗАЧЁТ")
        tag_color = COLOR_PRIMARY if is_primary else COLOR_SUCCESS
        self._tag_label = QLabel(tag_text)
        self._tag_label.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {tag_color}; letter-spacing: 0.4px; border: none; background: transparent;"
        )
        top_row.addWidget(self._tag_label)
        top_row.addStretch()

        icon_color = COLOR_PRIMARY_DARK if is_primary else COLOR_SUCCESS
        self._icon_label = QLabel()
        self._icon_label.setFixedSize(26, 26)
        self._icon_label.setAlignment(Qt.AlignCenter)
        self._icon_label.setStyleSheet("border: none; background: transparent;")
        self._icon_label.setPixmap(svg_pixmap(icon_name, color=icon_color, size=22))
        top_row.addWidget(self._icon_label)
        layout.addLayout(top_row)

        lbl_title = QLabel(title)
        lbl_title.setWordWrap(True)
        lbl_title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 21px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none; background: transparent;"
        )
        layout.addWidget(lbl_title)

        if description:
            self._desc_label = QLabel(description)
            self._desc_label.setWordWrap(True)
            self._desc_label.setStyleSheet(
                f"color: {COLOR_TEXT_MUTED}; font-size: 13px; border: none; background: transparent;"
            )
            layout.addWidget(self._desc_label)

        layout.addStretch()

        # Кнопка действия во всю ширину карточки
        self.action_btn = QPushButton(btn_text)
        self.action_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.action_btn.setMinimumHeight(44)
        self.action_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.action_btn.setStyleSheet(BTN_PRIMARY_STYLE if is_primary else BTN_SECONDARY_STYLE)
        self.action_btn.clicked.connect(self.clicked.emit)
        layout.addWidget(self.action_btn)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.setStyleSheet(self.hover_style)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.setStyleSheet(self.normal_style)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class StartScreen(QMainWindow):
    """Главное окно входа в учебно-тренировочный комплекс."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Тренажёр: Радиорелейные и спутниковые станции")
        self.resize(1120, 820)
        self.setMinimumSize(900, 680)
        self.setStyleSheet(f"QMainWindow {{ background-color: {COLOR_BG_MAIN}; }}")

        self.learning_window = None
        self.quiz_window = None
        self.current_pixmap = None

        self.api_client = None
        self.fio = ""
        self.group_name = ""

        # Подсчёт состава базы станций
        stations = load_stations()
        self._total_stations = len(stations)
        self._radio_count = sum(1 for s in stations if s.get("category") == "radio")
        self._sat_count = sum(1 for s in stations if s.get("category") == "satellite")

        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Верхняя формулярная панель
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
        bar.setFixedSize(7, 17)
        bar.setStyleSheet(f"background-color: {COLOR_PRIMARY}; border: none;")
        strip_lay.addWidget(bar)

        sys_lbl = QLabel("ТРЕНАЖЁР: РАДИОРЕЛЕЙНЫЕ И СПУТНИКОВЫЕ СТАНЦИИ")
        sys_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(sys_lbl)
        strip_lay.addStretch()

        client_tag = QLabel("СКРСС · КЛИЕНТ")
        client_tag.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(client_tag)

        self.admin_lock_btn = QPushButton()
        self.admin_lock_btn.setObjectName("AdminLockBtn")
        self.admin_lock_btn.setToolTip("Привилегированный режим настройки")
        self.admin_lock_btn.setIcon(svg_icon("lock", color=COLOR_TEXT_MUTED, size=15))
        self.admin_lock_btn.setIconSize(QSize(15, 15))
        self.admin_lock_btn.setFixedSize(28, 26)
        self.admin_lock_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.admin_lock_btn.setStyleSheet(
            f"""
            QPushButton#AdminLockBtn {{
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 3px;
                padding: 2px;
                min-height: 0px;
            }}
            QPushButton#AdminLockBtn:hover {{
                background-color: {COLOR_CARD_BG};
                border: 1px solid {COLOR_BORDER};
            }}
            QPushButton#AdminLockBtn:pressed {{
                background-color: {COLOR_CARD_BG_ALT};
                border: 1px solid {COLOR_PRIMARY_DARK};
            }}
            """
        )
        self.admin_lock_btn.clicked.connect(self.open_admin_editor)
        strip_lay.addWidget(self.admin_lock_btn)
        outer.addWidget(top_strip)

        # Основной контент
        content = QVBoxLayout()
        content.setContentsMargins(28, 22, 28, 24)
        content.setSpacing(20)

        # Split Hero Card: слева текст + счётчики, справа иллюстрация
        hero = QFrame()
        hero.setStyleSheet(f"""
            QFrame#HeroCard {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        hero.setObjectName("HeroCard")
        hero_lay = QHBoxLayout(hero)
        hero_lay.setContentsMargins(0, 0, 0, 0)
        hero_lay.setSpacing(0)

        hero_left = QWidget()
        hero_left.setMinimumWidth(410)
        hero_left.setMaximumWidth(470)
        hero_left.setStyleSheet("background: transparent; border: none;")
        left_lay = QVBoxLayout(hero_left)
        left_lay.setContentsMargins(26, 24, 24, 22)
        left_lay.setSpacing(10)

        eyebrow = QLabel("УЧЕБНО-ТРЕНИРОВОЧНЫЙ КОМПЛЕКС")
        eyebrow.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY}; letter-spacing: 0.4px;"
        )
        left_lay.addWidget(eyebrow)

        title = QLabel("РАДИОРЕЛЕЙНЫЕ\nИ СПУТНИКОВЫЕ\nСТАНЦИИ СВЯЗИ")
        title.setWordWrap(True)
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 28px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK};"
        )
        left_lay.addWidget(title)

        subtitle = QLabel(
            "Справочник назначений, тактико-технические характеристики, "
            "фотоматериалы и сетевой контроль знаний."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 13px;")
        left_lay.addWidget(subtitle)
        left_lay.addStretch()

        # Два счётчика внизу Hero
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)

        stat_db = QFrame()
        stat_db.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_CARD_BG_ALT}; "
            f"border: 1px solid {COLOR_BORDER}; border-radius: 2px; }}"
        )
        stat_db_lay = QVBoxLayout(stat_db)
        stat_db_lay.setContentsMargins(12, 10, 12, 10)
        stat_db_lay.setSpacing(2)
        stat_db_k = QLabel("КОМПЛЕКСОВ В БАЗЕ")
        stat_db_k.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 10px; font-weight: 700; "
            f"color: {COLOR_TEXT_MUTED}; border: none;"
        )
        self._db_value_label = QLabel(f"{self._total_stations} ({self._radio_count} РРС / {self._sat_count} ССС)")
        self._db_value_label.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        stat_db_lay.addWidget(stat_db_k)
        stat_db_lay.addWidget(self._db_value_label)
        stats_row.addWidget(stat_db)

        stat_prog = QFrame()
        stat_prog.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_SUCCESS_BG}; "
            f"border: 1px solid {COLOR_SUCCESS}; border-radius: 2px; }}"
        )
        stat_prog_lay = QVBoxLayout(stat_prog)
        stat_prog_lay.setContentsMargins(12, 10, 12, 10)
        stat_prog_lay.setSpacing(2)
        stat_prog_k = QLabel("ПРОЙДЕНО В СЕССИИ")
        stat_prog_k.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 10px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        self._progress_value_label = QLabel(f"0 ИЗ {self._total_stations} (0%)")
        self._progress_value_label.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        stat_prog_lay.addWidget(stat_prog_k)
        stat_prog_lay.addWidget(self._progress_value_label)
        stats_row.addWidget(stat_prog)

        left_lay.addLayout(stats_row)
        hero_lay.addWidget(hero_left)

        # Вертикальный разделитель тушью
        vsep = QFrame()
        vsep.setFixedWidth(1)
        vsep.setStyleSheet(f"background-color: {COLOR_PRIMARY_DARK}; border: none;")
        hero_lay.addWidget(vsep)

        # Правая часть: изометрическая иллюстрация комплекса
        pix = get_cached_pixmap("images/start_background.png")
        self.current_pixmap = pix if (pix and not pix.isNull()) else None
        self.img_label = _HeroArtwork(self.current_pixmap)
        hero_lay.addWidget(self.img_label, 1)

        content.addWidget(hero, 3)

        # Нижние карточки выбора режима
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(20)

        card_learn = ModeCard(
            title="Режим обучения и справочник",
            btn_text="Начать обучение  →",
            is_primary=True,
            parent=self,
            tag="01  /  ТЕОРИЯ И ТТХ",
            description=(
                "Полный каталог станций, назначение, таблицы характеристик, "
                "увеличение фото и локальная самопроверка."
            ),
            icon_name="book",
        )
        card_learn.clicked.connect(self.open_learning)
        cards_layout.addWidget(card_learn)

        card_quiz = ModeCard(
            title="Контроль знаний на сервере",
            btn_text="Подключиться к серверу  →",
            is_primary=False,
            parent=self,
            tag="02  /  СЕТЕВОЙ ЗАЧЁТ",
            description=(
                "Ввод ФИО и группы (например: 132), автообнаружение пульта "
                "преподавателя и сдача экзаменационного билета."
            ),
            icon_name="shield",
        )
        card_quiz.clicked.connect(self.open_quiz)
        cards_layout.addWidget(card_quiz)

        content.addLayout(cards_layout, 2)
        outer.addLayout(content)

    def _refresh_station_stats(self):
        stations = load_stations()
        self._total_stations = len(stations)
        self._radio_count = sum(1 for s in stations if s.get("category") == "radio")
        self._sat_count = sum(1 for s in stations if s.get("category") == "satellite")
        self._db_value_label.setText(
            f"{self._total_stations} ({self._radio_count} РРС / {self._sat_count} ССС)"
        )
        self._refresh_session_progress()

    def _refresh_session_progress(self):
        studied = 0
        if self.learning_window is not None:
            valid_ids = {s.get("id") for s in load_stations()}
            studied = len(getattr(self.learning_window, "studied", set()) & valid_ids)
        pct = int(round((studied / self._total_stations) * 100)) if self._total_stations else 0
        self._progress_value_label.setText(f"{studied} ИЗ {self._total_stations} ({pct}%)")

    def open_admin_editor(self):
        from ui.admin_auth_dialog import AdminAuthDialog
        from ui.admin_editor_dialog import AdminEditorDialog

        auth = AdminAuthDialog(self)
        if auth.exec_() != AdminAuthDialog.Accepted:
            return
        editor = AdminEditorDialog(self, verified_password=auth.get_verified_password())
        editor.exec_()
        reload_stations()
        self._refresh_station_stats()

    def _sync_config_from_server(self):
        if not self.api_client:
            return
        try:
            from admin_config import (
                apply_sync_payload,
                compute_config_version,
                resolve_data_dir,
                resolve_images_dir,
            )

            info = self.api_client.quiz_info()
            server_ver = (info or {}).get("config_version")
            local_ver = compute_config_version()
            if server_ver and server_ver == local_ver:
                return
            bundle = self.api_client.get_sync_bundle()
            if bundle and bundle.get("stations"):
                apply_sync_payload(
                    bundle,
                    data_dir=resolve_data_dir("client"),
                    images_dir=resolve_images_dir("client"),
                    allow_auth_update=False,
                )
                reload_stations()
                self._refresh_station_stats()
        except Exception as exc:
            print(f"[SYNC] Ошибка автосинхронизации: {exc}")

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_station_stats()
        self.api_client = None
        self.fio = ""
        self.group_name = ""

    def open_learning(self):
        from ui.learning_window import LearningWindow
        prev_studied = set(getattr(self.learning_window, "studied", set())) if self.learning_window else set()
        self.learning_window = LearningWindow(back_callback=self.show)
        if prev_studied:
            self.learning_window.studied.update(prev_studied)
            for idx in range(self.learning_window.tabs.count()):
                w = self.learning_window.tabs.widget(idx)
                if hasattr(w, "refresh_list"):
                    w.refresh_list()
        self.learning_window.show()
        self.hide()

    def open_quiz(self):
        from ui.student_form import StudentFormDialog
        from logic.network import ServerFinder, ApiClient, try_direct_ip
        from ui.waiting_dialog import WaitingDialog
        from ui.quiz_window import QuizWindow

        dialog = StudentFormDialog(self)
        if dialog.exec_() != StudentFormDialog.Accepted:
            return

        self.fio = dialog.fio
        self.group_name = dialog.group
        manual_ip = dialog.manual_ip

        ip = None
        port = None

        if manual_ip:
            result = try_direct_ip(manual_ip)
            if result:
                ip, port = result
            else:
                QMessageBox.warning(
                    self, "Сервер недоступен",
                    f"По адресу «{manual_ip}» сервер не отвечает.\n\n"
                    "Проверьте IP-адрес и убедитесь, что сервер запущен."
                )
                return
        else:
            finder = ServerFinder()
            if finder.find():
                ip = finder.found_ip
                port = finder.found_port

        if not ip:
            QMessageBox.warning(
                self, "Сервер не найден",
                "Не удалось найти сервер автоматически.\n\n"
                "Попросите преподавателя назвать IP-адрес\n"
                "и введите его вручную в форме авторизации."
            )
            return

        self.api_client = ApiClient(ip, port)

        if not self.api_client.ping():
            QMessageBox.warning(
                self, "Сервер недоступен",
                f"Сервер найден по адресу {ip}:{port}, но не отвечает."
            )
            return

        self._sync_config_from_server()

        waiting = WaitingDialog(self.api_client, self.fio, self.group_name, self)
        result = waiting.exec_()

        if result != WaitingDialog.Accepted or not waiting.result:
            return

        self.quiz_window = QuizWindow(
            back_callback=self.show,
            api_client=self.api_client,
            fio=self.fio,
            group_name=self.group_name,
        )
        self.quiz_window.show()
        self.hide()
