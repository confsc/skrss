"""
Окно запуска назначенного преподавателем контроля (QuizWindow) в стиле «Инженерное КБ».
"""

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QMessageBox, QFrame
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QCursor

from logic.scoring import load_settings
from ui.quiz_dialog import QuizDialog
from ui.photo_quiz_dialog import PhotoQuizDialog

from styles import (
    COLOR_PRIMARY, COLOR_PRIMARY_DARK,
    COLOR_BG_MAIN, COLOR_CHROME, COLOR_CARD_BG, COLOR_CARD_BG_ALT, COLOR_BORDER,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED,
    COLOR_SUCCESS, COLOR_SUCCESS_BG,
    FONT_DISPLAY, FONT_MONO,
    BTN_PRIMARY_STYLE, BTN_SECONDARY_STYLE,
    make_badge_html, svg_icon
)


class QuizWindow(QMainWindow):
    """Экран готовности к запуску выданного преподавателем билета."""

    def __init__(self, back_callback, api_client, fio, group_name):
        super().__init__()
        self.back_callback = back_callback
        self.api_client = api_client
        self.fio = fio
        self.group_name = group_name

        self.setWindowTitle(f"Режим контроля — {fio} ({group_name})")
        self.resize(940, 640)
        self.setMinimumSize(820, 560)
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

        strip_lbl = QLabel(f"РЕЖИМ КОНТРОЛЯ  ·  {fio.upper()} (ГР. {group_name})")
        strip_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_lbl)
        strip_lay.addStretch()

        ready_lbl = QLabel("БИЛЕТ ГОТОВ")
        ready_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(ready_lbl)
        root.addWidget(top_strip)

        # Основной контент
        layout = QVBoxLayout()
        layout.setContentsMargins(28, 20, 28, 28)
        layout.setSpacing(22)

        top = QHBoxLayout()
        back_btn = QPushButton("На главный экран")
        back_btn.setIcon(svg_icon("back", color=COLOR_PRIMARY_DARK, size=16))
        back_btn.setIconSize(QSize(16, 16))
        back_btn.setCursor(QCursor(Qt.PointingHandCursor))
        back_btn.setMinimumHeight(40)
        back_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        back_btn.clicked.connect(self.go_back)
        top.addWidget(back_btn)

        top.addStretch()

        user_badge = QLabel(f"{fio}   |   Группа: {group_name}")
        user_badge.setStyleSheet(f"""
            background-color: {COLOR_CARD_BG_ALT};
            color: {COLOR_PRIMARY_DARK};
            font-family: {FONT_MONO};
            font-size: 12px;
            font-weight: 700;
            padding: 8px 16px;
            border-radius: 2px;
            border: 1.5px solid {COLOR_PRIMARY_DARK};
        """)
        top.addWidget(user_badge)
        layout.addLayout(top)

        # Центральная карточка старта теста
        card = QFrame()
        card.setMinimumWidth(680)
        card.setMaximumWidth(780)
        card.setStyleSheet(f"""
            QFrame#ReadyCard {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        card.setObjectName("ReadyCard")

        card_outer = QVBoxLayout(card)
        card_outer.setContentsMargins(0, 0, 0, 0)
        card_outer.setSpacing(0)

        top_accent = QFrame()
        top_accent.setFixedHeight(5)
        top_accent.setStyleSheet(f"background-color: {COLOR_SUCCESS}; border: none;")
        card_outer.addWidget(top_accent)

        card_layout = QVBoxLayout()
        card_layout.setContentsMargins(44, 28, 44, 32)
        card_layout.setSpacing(14)

        status_pill = QLabel(
            make_badge_html("КОНТРОЛЬ АКТИВЕН НА СЕРВЕРЕ", COLOR_SUCCESS_BG, COLOR_SUCCESS, COLOR_SUCCESS)
        )
        status_pill.setAlignment(Qt.AlignCenter)
        status_pill.setStyleSheet("border: none; background: transparent;")
        card_layout.addWidget(status_pill)

        title = QLabel("Готовность к аттестации")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 26px; font-weight: 700; border: none; background: transparent;"
        )
        card_layout.addWidget(title)

        desc = QLabel(
            "Сервер преподавателя сформировал экзаменационный билет.\n"
            "После нажатия кнопки «Начать выполнение билета» запустится обратный отсчёт времени, "
            "и вам будут предъявлены вопросы по ТТХ или фотоматериалам."
        )
        desc.setAlignment(Qt.AlignCenter)
        desc.setWordWrap(True)
        desc.setMinimumHeight(76)
        desc.setStyleSheet(
            f"color: {COLOR_TEXT_MUTED}; font-size: 13px; border: none; background: transparent;"
        )
        card_layout.addWidget(desc)

        # Блок шкалы оценивания
        scale_box = QFrame()
        scale_box.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_BG_MAIN}; "
            f"border: 1px solid {COLOR_BORDER}; border-radius: 2px; }}"
        )
        sc_lay = QVBoxLayout(scale_box)
        sc_lay.setContentsMargins(16, 12, 16, 12)
        sc_lay.setSpacing(4)

        sc_hdr = QLabel("ОЦЕНКА ЗАВИСИТ ОТ ТОЧНОСТИ И ВЫБРАННЫХ ЕДИНИЦ ИЗМЕРЕНИЯ")
        sc_hdr.setAlignment(Qt.AlignCenter)
        sc_hdr.setStyleSheet(
            f"font-family: {FONT_MONO}; color: {COLOR_PRIMARY}; "
            "font-size: 11px; font-weight: 700; border: none;"
        )
        sc_lay.addWidget(sc_hdr)

        settings = load_settings()
        sc_vals = QLabel(
            f"5 (≥ {settings['grade_5']}%)   ·   "
            f"4 (≥ {settings['grade_4']}%)   ·   "
            f"3 (≥ {settings['grade_3']}%)"
        )
        sc_vals.setAlignment(Qt.AlignCenter)
        sc_vals.setStyleSheet(
            f"font-family: {FONT_MONO}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 12px; font-weight: 700; border: none;"
        )
        sc_lay.addWidget(sc_vals)
        card_layout.addWidget(scale_box)

        card_layout.addSpacing(8)

        self.start_btn = QPushButton("Начать выполнение билета  →")
        self.start_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.start_btn.setMinimumHeight(52)
        self.start_btn.setStyleSheet(BTN_PRIMARY_STYLE)
        self.start_btn.clicked.connect(self.start_quiz)
        card_layout.addWidget(self.start_btn)

        self.station_label = QLabel("")
        self.station_label.setAlignment(Qt.AlignCenter)
        self.station_label.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; border: none;")
        card_layout.addWidget(self.station_label)

        card_outer.addLayout(card_layout)
        layout.addStretch(1)
        layout.addWidget(card, 0, Qt.AlignHCenter)
        layout.addStretch(1)
        root.addLayout(layout)

    def start_quiz(self):
        status, data = self.api_client.start_quiz(self.fio, self.group_name)

        if status == 409:
            QMessageBox.warning(
                self, "Контроль уже сдан",
                data.get("message", "Вы уже завершили прохождение данного контроля.")
            )
            return

        if status != 200 or data.get("status") != "ok":
            QMessageBox.warning(
                self, "Ошибка сервера",
                data.get("message", "Не удалось начать контроль. Обратитесь к преподавателю.")
            )
            return

        mode = data.get("mode", "quiz")

        if mode == "photo":
            self._start_photo_quiz(data)
        else:
            self._start_normal_quiz(data)

        self.go_back()

    def _start_normal_quiz(self, data):
        dialog = QuizDialog(
            station_id=data.get("station_id"),
            station_name=data.get("station_name"),
            specs=data.get("specs", []),
            time_limit=data.get("time_limit", 60),
            student_id=data.get("student_id"),
            api_client=self.api_client,
            fio=self.fio,
            group_name=self.group_name,
            parent=self,
            is_control=True,
            is_server_mode=True,
        )
        dialog.exec_()

    def _start_photo_quiz(self, data):
        dialog = PhotoQuizDialog(
            station_name=data.get("station_name", "Фото-контроль"),
            photo_specs=data.get("photo_specs", []),
            time_limit=data.get("time_limit", 60),
            student_id=data.get("student_id"),
            api_client=self.api_client,
            fio=self.fio,
            group_name=self.group_name,
            parent=self,
        )
        dialog.exec_()

    def go_back(self):
        self.close()

    def closeEvent(self, event):
        try:
            self.api_client.disconnect(self.fio, self.group_name)
        except Exception:
            pass
        if self.back_callback:
            self.back_callback()
            self.back_callback = None
        super().closeEvent(event)
