"""
Диалог ввода ФИО, группы и IP сервера в стиле «Инженерное КБ».
Каждый запуск открывает чистые поля ввода для новой идентификации обучающегося.
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, QFrame
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QCursor

from styles import (
    COLOR_PRIMARY, COLOR_PRIMARY_DARK,
    COLOR_BG_MAIN, COLOR_CHROME, COLOR_CARD_BG, COLOR_BORDER,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED, COLOR_TEXT_LIGHT, COLOR_SUCCESS,
    FONT_DISPLAY, FONT_MONO,
    BTN_PRIMARY_STYLE, BTN_SECONDARY_STYLE
)


class StudentFormDialog(QDialog):
    """Модальный диалог регистрации обучающегося перед подключением к серверу."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Регистрация на контроль знаний")
        self.setMinimumSize(540, 560)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        self.fio = ""
        self.group = ""
        self.manual_ip = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Верхняя формулярная шапка
        top_strip = QFrame()
        top_strip.setFixedHeight(38)
        top_strip.setStyleSheet(
            f"background-color: {COLOR_CHROME}; "
            f"border: none; border-bottom: 1.5px solid {COLOR_PRIMARY_DARK};"
        )
        strip_lay = QHBoxLayout(top_strip)
        strip_lay.setContentsMargins(16, 0, 16, 0)
        strip_lay.setSpacing(10)

        accent_mark = QFrame()
        accent_mark.setFixedSize(7, 16)
        accent_mark.setStyleSheet(f"background-color: {COLOR_PRIMARY}; border: none;")
        strip_lay.addWidget(accent_mark)

        strip_title = QLabel("РЕГИСТРАЦИЯ НА КОНТРОЛЬ ЗНАНИЙ")
        strip_title.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_title)
        strip_lay.addStretch()

        strip_tag = QLabel("ФОРМА ДОПУСКА")
        strip_tag.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(strip_tag)
        root.addWidget(top_strip)

        # Основное тело диалога
        body = QVBoxLayout()
        body.setContentsMargins(26, 22, 26, 22)
        body.setSpacing(18)

        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(26, 22, 26, 22)
        card_layout.setSpacing(10)

        eyebrow = QLabel("ДОПУСК К СЕТЕВОЙ АТТЕСТАЦИИ")
        eyebrow.setStyleSheet(
            f"font-family: {FONT_MONO}; color: {COLOR_PRIMARY}; font-size: 11px; "
            "font-weight: 700; letter-spacing: 0.4px; border: none;"
        )
        card_layout.addWidget(eyebrow)

        title = QLabel("Идентификация обучающегося")
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; font-size: 22px; "
            "font-weight: 700; border: none;"
        )
        card_layout.addWidget(title)

        hint = QLabel("Поля всегда очищаются при открытии. Данные передаются на сервер преподавателя.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; border: none;")
        card_layout.addWidget(hint)
        card_layout.addSpacing(8)

        # Поле ФИО
        fio_label = QLabel("ФИО обучающегося:")
        fio_label.setStyleSheet(f"color: {COLOR_TEXT_PRIMARY}; font-size: 13px; font-weight: 700; border: none;")
        card_layout.addWidget(fio_label)

        self.fio_input = QLineEdit()
        self.fio_input.setPlaceholderText("Иванов Иван Иванович")
        self.fio_input.setMinimumHeight(42)
        card_layout.addWidget(self.fio_input)
        card_layout.addSpacing(6)

        # Поле Группа
        group_label = QLabel("Учебная группа:")
        group_label.setStyleSheet(f"color: {COLOR_TEXT_PRIMARY}; font-size: 13px; font-weight: 700; border: none;")
        card_layout.addWidget(group_label)

        self.group_input = QLineEdit()
        self.group_input.setPlaceholderText("Например: 132")
        self.group_input.setMinimumHeight(42)
        card_layout.addWidget(self.group_input)
        card_layout.addSpacing(8)

        # Разделитель
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background-color: {COLOR_BORDER}; border: none;")
        card_layout.addWidget(sep)
        card_layout.addSpacing(4)

        # IP сервера
        ip_label = QLabel("IP-адрес сервера (опционально):")
        ip_label.setStyleSheet(f"color: {COLOR_TEXT_PRIMARY}; font-size: 13px; font-weight: 700; border: none;")
        card_layout.addWidget(ip_label)

        sub_hint = QLabel("Оставьте пустым для автоматического поиска в локальной сети.")
        sub_hint.setWordWrap(True)
        sub_hint.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; border: none;")
        card_layout.addWidget(sub_hint)

        self.ip_input = QLineEdit()
        self.ip_input.setPlaceholderText("Например: 192.168.1.50")
        self.ip_input.setMinimumHeight(42)
        card_layout.addWidget(self.ip_input)

        body.addWidget(card)

        # Кнопки диалога
        btns = QHBoxLayout()
        btns.setSpacing(12)

        cancel_btn = QPushButton("Отмена")
        cancel_btn.setCursor(QCursor(Qt.PointingHandCursor))
        cancel_btn.setMinimumHeight(44)
        cancel_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn, 1)

        ok_btn = QPushButton("Подключиться  →")
        ok_btn.setCursor(QCursor(Qt.PointingHandCursor))
        ok_btn.setMinimumHeight(44)
        ok_btn.setStyleSheet(BTN_PRIMARY_STYLE)
        ok_btn.clicked.connect(self.on_ok)
        btns.addWidget(ok_btn, 2)

        body.addLayout(btns)
        root.addLayout(body)

        self.fio_input.returnPressed.connect(self.group_input.setFocus)
        self.group_input.returnPressed.connect(self.ip_input.setFocus)
        self.ip_input.returnPressed.connect(self.on_ok)

    def showEvent(self, event):
        super().showEvent(event)
        self.fio_input.clear()
        self.group_input.clear()
        self.ip_input.clear()
        self.fio_input.setFocus()

    def on_ok(self):
        fio = self.fio_input.text().strip()
        group = self.group_input.text().strip()
        ip = self.ip_input.text().strip()

        if not fio or len(fio) < 3:
            QMessageBox.warning(self, "Внимание", "Пожалуйста, введите ФИО обучающегося полностью.")
            self.fio_input.setFocus()
            return
        if not group or len(group) < 1:
            QMessageBox.warning(self, "Внимание", "Пожалуйста, укажите номер учебной группы.")
            self.group_input.setFocus()
            return

        self.fio = fio
        self.group = group
        self.manual_ip = ip

        self.accept()
