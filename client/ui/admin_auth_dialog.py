"""
Диалог входа в привилегированный режим настройки тренажёра в стиле «Инженерное КБ».
Проверяет пароль через PBKDF2-HMAC-SHA256 и ограничивает частоту неверных попыток.
"""

from __future__ import annotations

import os
import sys

from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QCursor
from PyQt5.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from styles import (
    BTN_PRIMARY_STYLE,
    BTN_SECONDARY_STYLE,
    COLOR_BG_MAIN,
    COLOR_BORDER,
    COLOR_CARD_BG,
    COLOR_CHROME,
    COLOR_DANGER,
    COLOR_DANGER_BG,
    COLOR_PRIMARY,
    COLOR_PRIMARY_DARK,
    COLOR_SUCCESS,
    COLOR_TEXT_LIGHT,
    COLOR_TEXT_MUTED,
    COLOR_TEXT_PRIMARY,
    FONT_DISPLAY,
    FONT_MONO,
    make_svg_badge,
    svg_icon,
)

try:
    from admin_config import load_admin_hash, verify_password
except ImportError:
    _shared = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "shared"))
    if os.path.isdir(_shared) and _shared not in sys.path:
        sys.path.insert(0, _shared)
    from admin_config import load_admin_hash, verify_password


MAX_FAILED_ATTEMPTS = 3
LOCKOUT_SECONDS = 10


class AdminAuthDialog(QDialog):
    """Модальное окно авторизации преподавателя по паролю."""

    def __init__(self, parent=None, data_dir: str | None = None):
        super().__init__(parent)
        self._data_dir = data_dir
        self._failed_attempts = 0
        self._cooldown_remaining = 0
        self._verified_password = ""

        self.setWindowTitle("Привилегированный режим — Авторизация")
        self.resize(520, 360)
        self.setMinimumSize(480, 340)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        self._lockout_timer = QTimer(self)
        self._lockout_timer.setInterval(1000)
        self._lockout_timer.timeout.connect(self._on_lockout_tick)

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

        left_lbl = QLabel("ДОСТУП ПРЕПОДАВАТЕЛЯ  ·  АВТОРИЗАЦИЯ")
        left_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(left_lbl)
        strip_lay.addStretch()

        right_lbl = QLabel("PBKDF2-SHA256")
        right_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(right_lbl)
        root.addWidget(top_strip)

        # Тело диалога
        body = QVBoxLayout()
        body.setContentsMargins(24, 20, 24, 20)
        body.setSpacing(14)

        card = QFrame()
        card.setObjectName("AdminAuthCard")
        card.setStyleSheet(
            f"""
            QFrame#AdminAuthCard {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
            """
        )
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(22, 18, 22, 18)
        card_lay.setSpacing(12)

        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(12)
        hdr_row.addWidget(
            make_svg_badge(
                "lock",
                bg=COLOR_PRIMARY_DARK,
                icon_color=COLOR_TEXT_LIGHT,
                box_size=40,
                icon_size=20,
            )
        )

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Привилегированный режим")
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 19px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        title_col.addWidget(title)

        sub = QLabel(
            "Редактирование ТТХ станций, галереи фотографий, критериев оценивания "
            "и синхронизация конфигурации по локальной сети."
        )
        sub.setWordWrap(True)
        sub.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; border: none;")
        title_col.addWidget(sub)
        hdr_row.addLayout(title_col, 1)
        card_lay.addLayout(hdr_row)

        pwd_lbl = QLabel("Пароль преподавателя:")
        pwd_lbl.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {COLOR_TEXT_PRIMARY}; border: none;"
        )
        card_lay.addWidget(pwd_lbl)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("Введите пароль администратора...")
        self.password_input.setMinimumHeight(40)
        self.password_input.returnPressed.connect(self._on_submit)
        input_row.addWidget(self.password_input, 1)

        self.toggle_btn = QPushButton("Показать")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.toggle_btn.setMinimumHeight(40)
        self.toggle_btn.setMinimumWidth(96)
        self.toggle_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        self.toggle_btn.toggled.connect(self._on_toggle_visibility)
        input_row.addWidget(self.toggle_btn)

        card_lay.addLayout(input_row)

        self.status_lbl = QLabel("")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setMinimumHeight(34)
        self.status_lbl.setStyleSheet(
            f"font-size: 12px; font-weight: 600; color: {COLOR_DANGER}; border: none;"
        )
        self.status_lbl.hide()
        card_lay.addWidget(self.status_lbl)

        body.addWidget(card)

        # Кнопки
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self.cancel_btn = QPushButton("Отмена")
        self.cancel_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.cancel_btn.setMinimumHeight(42)
        self.cancel_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        self.cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self.cancel_btn, 1)

        self.login_btn = QPushButton("Войти в редактор  →")
        self.login_btn.setIcon(svg_icon("unlock", color=COLOR_TEXT_LIGHT, size=16))
        self.login_btn.setIconSize(QSize(16, 16))
        self.login_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.login_btn.setMinimumHeight(42)
        self.login_btn.setStyleSheet(BTN_PRIMARY_STYLE)
        self.login_btn.clicked.connect(self._on_submit)
        btn_row.addWidget(self.login_btn, 2)

        body.addLayout(btn_row)
        root.addLayout(body)

        self.password_input.setFocus()

    def _on_toggle_visibility(self, checked: bool):
        self.password_input.setEchoMode(QLineEdit.Normal if checked else QLineEdit.Password)
        self.toggle_btn.setText("Скрыть" if checked else "Показать")

    def _show_error(self, message: str):
        self.status_lbl.setText(message)
        self.status_lbl.setStyleSheet(
            f"background-color: {COLOR_DANGER_BG}; color: {COLOR_DANGER}; "
            f"border: 1px solid {COLOR_DANGER}; border-radius: 2px; "
            "padding: 6px 10px; font-size: 12px; font-weight: 700;"
        )
        self.status_lbl.show()

    def _on_submit(self):
        if self._cooldown_remaining > 0:
            return

        candidate = self.password_input.text()
        if not candidate:
            self._show_error("Введите пароль администратора.")
            self.password_input.setFocus()
            return

        stored_hash = load_admin_hash(self._data_dir)
        if verify_password(candidate, stored_hash):
            self._verified_password = candidate
            self._failed_attempts = 0
            self.accept()
            return

        self._failed_attempts += 1
        self.password_input.clear()
        self.password_input.setFocus()

        if self._failed_attempts >= MAX_FAILED_ATTEMPTS:
            self._cooldown_remaining = LOCKOUT_SECONDS
            self.login_btn.setEnabled(False)
            self.password_input.setEnabled(False)
            self._show_error(
                f"Неверный пароль ({self._failed_attempts} раза). "
                f"Повторная попытка через {self._cooldown_remaining} с."
            )
            self._lockout_timer.start()
        else:
            left = MAX_FAILED_ATTEMPTS - self._failed_attempts
            self._show_error(f"Неверный пароль. Осталось попыток до паузы: {left}.")

    def _on_lockout_tick(self):
        self._cooldown_remaining -= 1
        if self._cooldown_remaining <= 0:
            self._lockout_timer.stop()
            self._failed_attempts = 0
            self.login_btn.setEnabled(True)
            self.password_input.setEnabled(True)
            self.status_lbl.hide()
            self.password_input.setFocus()
        else:
            self._show_error(
                f"Ввод временно заблокирован. Повторите через {self._cooldown_remaining} с."
            )

    def get_verified_password(self) -> str:
        """Возвращает введённый при входе пароль на время открытой сессии редактора."""
        return self._verified_password

    def closeEvent(self, event):
        if self._lockout_timer.isActive():
            self._lockout_timer.stop()
        super().closeEvent(event)
