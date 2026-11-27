"""
Окно ожидания запуска контроля знаний в стиле «Инженерное КБ».
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QMessageBox,
    QFrame
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QCursor

from styles import (
    COLOR_PRIMARY, COLOR_PRIMARY_DARK,
    COLOR_BG_MAIN, COLOR_CHROME, COLOR_CARD_BG, COLOR_CARD_BG_ALT, COLOR_BORDER,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED,
    COLOR_SUCCESS, COLOR_SUCCESS_BG, COLOR_WARNING, COLOR_WARNING_BG,
    FONT_DISPLAY, FONT_MONO,
    BTN_SECONDARY_STYLE, svg_pixmap
)

HEARTBEAT_INTERVAL = 30
SERVER_CHECK_INTERVAL = 5


class WaitingDialog(QDialog):
    """Ожидание назначения экзаменационного билета от сервера преподавателя."""

    def __init__(self, api_client, fio, group_name, parent=None):
        super().__init__(parent)
        self.api_client = api_client
        self.fio = fio
        self.group_name = group_name
        self.result = None
        self.fail_count = 0

        self.setWindowTitle("Ожидание запуска контроля знаний")
        self.setMinimumSize(660, 650)
        self.resize(670, 670)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        root = QVBoxLayout(self)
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
        strip_lay.setContentsMargins(16, 0, 16, 0)
        strip_lay.setSpacing(10)

        bar = QFrame()
        bar.setFixedSize(7, 16)
        bar.setStyleSheet(f"background-color: {COLOR_PRIMARY}; border: none;")
        strip_lay.addWidget(bar)

        strip_lbl = QLabel("ОЖИДАНИЕ ЗАПУСКА КОНТРОЛЯ ЗНАНИЙ")
        strip_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_lbl)
        strip_lay.addStretch()

        lan_tag = QLabel("LAN ПОДКЛЮЧЕН")
        lan_tag.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(lan_tag)
        root.addWidget(top_strip)

        # Тело диалога
        body = QVBoxLayout()
        body.setContentsMargins(26, 22, 26, 22)
        body.setSpacing(16)

        card = QFrame()
        card.setStyleSheet(f"""
            QFrame#WaitCard {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        card.setObjectName("WaitCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 22, 24, 22)
        card_layout.setSpacing(12)

        # Заголовок с SVG-иконкой часов
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        clock_lbl = QLabel()
        clock_lbl.setFixedSize(28, 28)
        clock_lbl.setPixmap(svg_pixmap("clock", color=COLOR_PRIMARY, size=26))
        clock_lbl.setStyleSheet("border: none; background: transparent;")
        title_row.addWidget(clock_lbl)

        title = QLabel("Ожидание начала контроля")
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 22px; font-weight: 700; border: none;"
        )
        title_row.addWidget(title)
        title_row.addStretch()
        card_layout.addLayout(title_row)

        subtitle = QLabel("Преподаватель формирует задания и запустит тест со своего терминала.")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 13px; border: none;")
        card_layout.addWidget(subtitle)

        # Плашка обучающегося
        info_pill = QLabel(f"ОБУЧАЮЩИЙСЯ:  {fio}   ·   ГРУППА:  {group_name}")
        info_pill.setWordWrap(True)
        info_pill.setStyleSheet(f"""
            background-color: {COLOR_CARD_BG_ALT};
            color: {COLOR_PRIMARY_DARK};
            font-family: {FONT_MONO};
            font-size: 12px;
            font-weight: 700;
            padding: 10px 14px;
            border-radius: 2px;
            border: 1px solid {COLOR_PRIMARY_DARK};
        """)
        card_layout.addWidget(info_pill)

        # Индикатор связи с сервером
        self.status_box = QFrame()
        self.status_box.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_SUCCESS_BG}; "
            f"border: 1px solid {COLOR_SUCCESS}; border-radius: 2px; }}"
        )
        st_lay = QHBoxLayout(self.status_box)
        st_lay.setContentsMargins(12, 8, 12, 8)
        st_lay.setSpacing(8)

        self._status_dot = QLabel()
        self._status_dot.setFixedSize(16, 16)
        self._status_dot.setPixmap(svg_pixmap("check", color=COLOR_SUCCESS, size=15))
        self._status_dot.setStyleSheet("border: none; background: transparent;")
        st_lay.addWidget(self._status_dot)

        self.status_label = QLabel("СЕРВЕР ПОДКЛЮЧЕН И ГОТОВ К ПЕРЕДАЧЕ ЗАДАНИЙ")
        self.status_label.setStyleSheet(
            f"font-family: {FONT_MONO}; color: {COLOR_SUCCESS}; "
            "font-size: 11px; font-weight: 700; border: none; background: transparent;"
        )
        st_lay.addWidget(self.status_label)
        st_lay.addStretch()
        card_layout.addWidget(self.status_box)

        # Памятка по записи ответов
        hints_box = QFrame()
        hints_box.setStyleSheet(f"""
            QFrame#HintsBox {{
                background-color: {COLOR_BG_MAIN};
                border: 1px solid {COLOR_PRIMARY_DARK};
                border-radius: 2px;
            }}
        """)
        hints_box.setObjectName("HintsBox")
        hints_outer = QVBoxLayout(hints_box)
        hints_outer.setContentsMargins(0, 0, 0, 10)
        hints_outer.setSpacing(8)

        hints_hdr = QFrame()
        hints_hdr.setFixedHeight(32)
        hints_hdr.setStyleSheet(
            f"background-color: {COLOR_CHROME}; "
            f"border: none; border-bottom: 1px solid {COLOR_PRIMARY_DARK};"
        )
        hdr_lay = QHBoxLayout(hints_hdr)
        hdr_lay.setContentsMargins(12, 0, 12, 0)
        hdr_lay.setSpacing(8)

        info_ico = QLabel()
        info_ico.setPixmap(svg_pixmap("info", color=COLOR_PRIMARY, size=16))
        info_ico.setStyleSheet("border: none; background: transparent;")
        hdr_lay.addWidget(info_ico)

        hints_title = QLabel("ПАМЯТКА ПО ЗАПИСИ ОТВЕТОВ НА ВОПРОСЫ")
        hints_title.setStyleSheet(
            f"font-family: {FONT_MONO}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 11px; font-weight: 700; border: none;"
        )
        hdr_lay.addWidget(hints_title)
        hdr_lay.addStretch()
        hints_outer.addWidget(hints_hdr)

        rules = [
            ("Диапазон чисел — через дефис без пробелов", "390-645"),
            ("Дробные числа — через точку (не запятую)", "2.5"),
            ("Мощность / Частота / Скорость — число и единица", "22  |  Вт"),
            ("Несколько вариантов — через запятую", "QPSK, 8PSK"),
            ("Без размерности — единицу оставить пустой", "2551  |  —"),
        ]
        rules_wrap = QVBoxLayout()
        rules_wrap.setContentsMargins(12, 2, 12, 0)
        rules_wrap.setSpacing(6)
        for desc_text, ex_text in rules:
            row_f = QFrame()
            row_f.setStyleSheet(
                f"QFrame {{ background-color: {COLOR_CARD_BG}; "
                f"border: 1px solid {COLOR_BORDER}; border-radius: 2px; }}"
            )
            rf_lay = QHBoxLayout(row_f)
            rf_lay.setContentsMargins(12, 7, 10, 7)
            rf_lay.setSpacing(10)

            d_lbl = QLabel(desc_text)
            d_lbl.setStyleSheet(f"color: {COLOR_TEXT_PRIMARY}; font-size: 12px; border: none;")
            rf_lay.addWidget(d_lbl, 1)

            ex_lbl = QLabel(ex_text)
            ex_lbl.setAlignment(Qt.AlignCenter)
            ex_lbl.setMinimumWidth(104)
            ex_lbl.setStyleSheet(
                f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
                f"color: {COLOR_PRIMARY}; background-color: {COLOR_CARD_BG_ALT}; "
                f"border: 1px solid {COLOR_BORDER}; border-radius: 2px; padding: 3px 8px;"
            )
            rf_lay.addWidget(ex_lbl)
            rules_wrap.addWidget(row_f)

        hints_outer.addLayout(rules_wrap)
        card_layout.addWidget(hints_box)
        body.addWidget(card)

        cancel_btn = QPushButton("Отменить и вернуться")
        cancel_btn.setCursor(QCursor(Qt.PointingHandCursor))
        cancel_btn.setMinimumHeight(44)
        cancel_btn.setMinimumWidth(230)
        cancel_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        cancel_btn.clicked.connect(self.reject)
        body.addWidget(cancel_btn, alignment=Qt.AlignCenter)

        root.addLayout(body)

        # Сетевая логика (полностью сохранена)
        self.api_client.register(self.fio, self.group_name)

        self.timer = QTimer()
        self.timer.timeout.connect(self.check_quiz)
        self.timer.start(2000)

        self.heartbeat_timer = QTimer()
        self.heartbeat_timer.timeout.connect(self.send_heartbeat)
        self.heartbeat_timer.start(HEARTBEAT_INTERVAL * 1000)

        self.server_check_timer = QTimer()
        self.server_check_timer.timeout.connect(self.check_server)
        self.server_check_timer.start(SERVER_CHECK_INTERVAL * 1000)

        self.check_quiz()

    def send_heartbeat(self):
        self.api_client.heartbeat(fio=self.fio, group_name=self.group_name)

    def check_quiz(self):
        info = self.api_client.quiz_info()
        if info.get("active"):
            self.result = info
            self.stop_all()
            self.accept()

    def check_server(self):
        if self.api_client.ping():
            self.fail_count = 0
            self.status_box.setStyleSheet(
                f"QFrame {{ background-color: {COLOR_SUCCESS_BG}; "
                f"border: 1px solid {COLOR_SUCCESS}; border-radius: 2px; }}"
            )
            self._status_dot.setPixmap(svg_pixmap("check", color=COLOR_SUCCESS, size=15))
            self.status_label.setText("СЕРВЕР ПОДКЛЮЧЕН И ГОТОВ К ПЕРЕДАЧЕ ЗАДАНИЙ")
            self.status_label.setStyleSheet(
                f"font-family: {FONT_MONO}; color: {COLOR_SUCCESS}; "
                "font-size: 11px; font-weight: 700; border: none; background: transparent;"
            )
        else:
            self.fail_count += 1
            self.status_box.setStyleSheet(
                f"QFrame {{ background-color: {COLOR_WARNING_BG}; "
                f"border: 1px solid {COLOR_WARNING}; border-radius: 2px; }}"
            )
            self._status_dot.setPixmap(svg_pixmap("info", color=COLOR_WARNING, size=15))
            self.status_label.setText("СВЯЗЬ С СЕРВЕРОМ ПОТЕРЯНА. ПОПЫТКА ВОССТАНОВИТЬ...")
            self.status_label.setStyleSheet(
                f"font-family: {FONT_MONO}; color: {COLOR_WARNING}; "
                "font-size: 11px; font-weight: 700; border: none; background: transparent;"
            )
            if self.fail_count >= 3:
                QMessageBox.warning(
                    self,
                    "Сервер недоступен",
                    "Связь с сервером преподавателя прервана.\n\nПроверьте локальную сеть и работу сервера."
                )
                self.stop_all()
                self.reject()

    def stop_all(self):
        for name in ["timer", "heartbeat_timer", "server_check_timer"]:
            t = getattr(self, name, None)
            if t is not None:
                try:
                    t.stop()
                except Exception:
                    pass

    def closeEvent(self, event):
        try:
            self.api_client.disconnect(self.fio, self.group_name)
        except Exception:
            pass
        self.stop_all()
        super().closeEvent(event)

    def reject(self):
        try:
            self.api_client.disconnect(self.fio, self.group_name)
        except Exception:
            pass
        self.stop_all()
        super().reject()
