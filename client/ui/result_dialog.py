"""
Диалоговые окна отображения результатов тестирования и разбора ошибок в стиле «Инженерное КБ».
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QWidget, QFrame
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QCursor

from logic.scoring import percent_to_grade
from styles import (
    COLOR_PRIMARY, COLOR_PRIMARY_DARK,
    COLOR_BG_MAIN, COLOR_CHROME, COLOR_CARD_BG, COLOR_CARD_BG_ALT, COLOR_BORDER,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED,
    COLOR_SUCCESS, COLOR_SUCCESS_BG, COLOR_WARNING, COLOR_WARNING_BG,
    COLOR_DANGER, COLOR_DANGER_BG,
    FONT_DISPLAY, FONT_MONO,
    BTN_PRIMARY_STYLE, BTN_SECONDARY_STYLE
)


def _percent_to_grade(percent):
    grade = percent_to_grade(percent)
    if grade == 5:
        return 5, "ОТЛИЧНО", COLOR_SUCCESS, COLOR_SUCCESS_BG
    if grade == 4:
        return 4, "ХОРОШО", COLOR_SUCCESS, COLOR_SUCCESS_BG
    if grade == 3:
        return 3, "УДОВЛЕТВОРИТЕЛЬНО", COLOR_WARNING, COLOR_WARNING_BG
    return 2, "НЕ ЗАЧТЕНО", COLOR_DANGER, COLOR_DANGER_BG


class ResultDialog(QDialog):
    """Итоговая карточка результатов с оценкой и доступом к разбору ошибок."""

    def __init__(self, station_name, correct, total, percent, errors, is_control=False):
        super().__init__()
        self.setWindowTitle("Результаты контроля знаний")
        self.setMinimumSize(580, 580)
        self.resize(590, 590)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        self.errors = errors
        grade, grade_text, grade_color, grade_bg = _percent_to_grade(percent)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Верхняя полоса формуляра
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

        strip_lbl = QLabel("РЕЗУЛЬТАТЫ КОНТРОЛЯ ЗНАНИЙ")
        strip_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_lbl)
        strip_lay.addStretch()

        status_txt = "ПРОТОКОЛ ОТПРАВЛЕН" if is_control else "ПРОВЕРКА ЗАВЕРШЕНА"
        status_lbl = QLabel(status_txt)
        status_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(status_lbl)
        root.addWidget(top_strip)

        # Тело
        layout = QVBoxLayout()
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(16)

        card = QFrame()
        card.setStyleSheet(f"""
            QFrame#ResultCard {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        card.setObjectName("ResultCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(26, 22, 26, 24)
        card_layout.setSpacing(14)

        mode_str = "АТТЕСТАЦИЯ  /  РЕЖИМ КОНТРОЛЯ" if is_control else "САМОПРОВЕРКА ЗНАНИЙ"
        mode_lbl = QLabel(mode_str)
        mode_lbl.setAlignment(Qt.AlignCenter)
        mode_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; color: {COLOR_PRIMARY}; "
            "font-size: 11px; font-weight: 700; letter-spacing: 0.6px; border: none;"
        )
        card_layout.addWidget(mode_lbl)

        station_lbl = QLabel(f"Станция: {station_name}" if station_name else "Итоговый тест")
        station_lbl.setAlignment(Qt.AlignCenter)
        station_lbl.setWordWrap(True)
        station_lbl.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 21px; font-weight: 700; border: none;"
        )
        card_layout.addWidget(station_lbl)

        # Блок оценки
        grade_box = QFrame()
        grade_box.setMinimumHeight(165)
        grade_box.setStyleSheet(f"""
            QFrame {{
                background-color: {grade_bg};
                border: 2px solid {grade_color};
                border-radius: 3px;
                padding: 12px;
            }}
        """)
        g_layout = QVBoxLayout(grade_box)
        g_layout.setAlignment(Qt.AlignCenter)
        g_layout.setSpacing(4)

        grade_num = QLabel(str(grade))
        grade_num.setAlignment(Qt.AlignCenter)
        grade_num.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {grade_color}; "
            "font-size: 62px; font-weight: 700; border: none;"
        )
        g_layout.addWidget(grade_num)

        verdict_lbl = QLabel(grade_text)
        verdict_lbl.setAlignment(Qt.AlignCenter)
        verdict_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; color: {grade_color}; "
            "font-size: 15px; font-weight: 700; letter-spacing: 1px; border: none;"
        )
        g_layout.addWidget(verdict_lbl)

        card_layout.addWidget(grade_box)

        # Статистика: Баллы и проценты
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(12)

        box_score = QFrame()
        box_score.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_BG_MAIN}; "
            f"border: 1px solid {COLOR_PRIMARY_DARK}; border-radius: 2px; padding: 10px; }}"
        )
        bs_layout = QVBoxLayout(box_score)
        bs_layout.setAlignment(Qt.AlignCenter)
        bs_layout.setSpacing(4)
        bs_val = QLabel(f"{correct} из {total}")
        bs_val.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 20px; font-weight: 700; "
            f"color: {COLOR_TEXT_PRIMARY}; border: none;"
        )
        bs_lbl = QLabel("ПРАВИЛЬНЫХ ОТВЕТОВ")
        bs_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 10px; font-weight: 700; "
            f"color: {COLOR_TEXT_MUTED}; border: none;"
        )
        bs_layout.addWidget(bs_val, 0, Qt.AlignCenter)
        bs_layout.addWidget(bs_lbl, 0, Qt.AlignCenter)
        stats_layout.addWidget(box_score)

        box_percent = QFrame()
        box_percent.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_BG_MAIN}; "
            f"border: 1px solid {COLOR_PRIMARY_DARK}; border-radius: 2px; padding: 10px; }}"
        )
        bp_layout = QVBoxLayout(box_percent)
        bp_layout.setAlignment(Qt.AlignCenter)
        bp_layout.setSpacing(4)
        bp_val = QLabel(f"{percent:.1f}%")
        bp_val.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 20px; font-weight: 700; "
            f"color: {grade_color}; border: none;"
        )
        bp_lbl = QLabel("ПРОЦЕНТ УСПЕШНОСТИ")
        bp_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 10px; font-weight: 700; "
            f"color: {COLOR_TEXT_MUTED}; border: none;"
        )
        bp_layout.addWidget(bp_val, 0, Qt.AlignCenter)
        bp_layout.addWidget(bp_lbl, 0, Qt.AlignCenter)
        stats_layout.addWidget(box_percent)

        card_layout.addLayout(stats_layout)
        layout.addWidget(card, 1)

        # Кнопки
        btns = QHBoxLayout()
        btns.setSpacing(12)

        if errors:
            err_btn = QPushButton(f"Разбор ошибок ({len(errors)})")
            err_btn.setCursor(QCursor(Qt.PointingHandCursor))
            err_btn.setMinimumHeight(46)
            err_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {COLOR_DANGER_BG};
                    color: {COLOR_DANGER};
                    font-size: 13px;
                    font-weight: 700;
                    border: 1.5px solid {COLOR_DANGER};
                    border-radius: 3px;
                    padding: 8px 16px;
                }}
                QPushButton:hover {{
                    background-color: #F0C4C4;
                }}
            """)
            err_btn.clicked.connect(self.show_errors)
            btns.addWidget(err_btn, 1)

        close_btn = QPushButton("Завершить")
        close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        close_btn.setMinimumHeight(46)
        close_btn.setStyleSheet(BTN_PRIMARY_STYLE)
        close_btn.clicked.connect(self.accept)
        btns.addWidget(close_btn, 1)

        layout.addLayout(btns)
        root.addLayout(layout)

    def show_errors(self):
        ErrorsDialog(self.errors, parent=self).exec_()


class ErrorsDialog(QDialog):
    """Окно детального разбора неверных ответов с эталонными значениями."""

    def __init__(self, errors, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Детальный разбор допущенных ошибок")
        self.resize(740, 580)
        self.setMinimumSize(620, 480)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Верхняя полоса формуляра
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
        bar.setStyleSheet(f"background-color: {COLOR_DANGER}; border: none;")
        strip_lay.addWidget(bar)

        strip_lbl = QLabel("ДЕТАЛЬНЫЙ РАЗБОР ДОПУЩЕННЫХ ОШИБОК")
        strip_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_lbl)
        strip_lay.addStretch()

        cnt_lbl = QLabel(f"ОШИБОК: {len(errors)}")
        cnt_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_DANGER}; border: none;"
        )
        strip_lay.addWidget(cnt_lbl)
        root.addWidget(top_strip)

        # Контент
        layout = QVBoxLayout()
        layout.setContentsMargins(24, 18, 24, 20)
        layout.setSpacing(12)

        title = QLabel(f"Список неверных ответов (всего: {len(errors)})")
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 19px; font-weight: 700;"
        )
        layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(
            f"QScrollArea {{ border: 1.5px solid {COLOR_PRIMARY_DARK}; "
            f"border-radius: 3px; background-color: {COLOR_CARD_BG}; }}"
        )

        inner = QWidget()
        inner.setStyleSheet(f"background-color: {COLOR_CARD_BG};")
        inner_layout = QVBoxLayout(inner)
        inner_layout.setSpacing(12)
        inner_layout.setContentsMargins(14, 14, 14, 14)

        for i, err in enumerate(errors, 1):
            err_card = QFrame()
            err_card.setStyleSheet(f"""
                QFrame#ErrItem {{
                    background-color: {COLOR_BG_MAIN};
                    border: 1px solid {COLOR_BORDER};
                    border-left: 4px solid {COLOR_DANGER};
                    border-radius: 2px;
                }}
            """)
            err_card.setObjectName("ErrItem")
            c_layout = QVBoxLayout(err_card)
            c_layout.setContentsMargins(16, 12, 16, 12)
            c_layout.setSpacing(10)

            name_lbl = QLabel(f"{i}. {err['name']}")
            name_lbl.setWordWrap(True)
            name_lbl.setStyleSheet(
                f"font-family: {FONT_DISPLAY}; font-size: 15px; font-weight: 700; "
                f"color: {COLOR_TEXT_PRIMARY}; border: none; background: transparent;"
            )
            c_layout.addWidget(name_lbl)

            ans_row = QHBoxLayout()
            ans_row.setSpacing(12)

            # Блок ответа пользователя
            user_box = QFrame()
            user_box.setStyleSheet(
                f"QFrame {{ background-color: {COLOR_DANGER_BG}; "
                f"border: 1px solid {COLOR_DANGER}; border-radius: 2px; }}"
            )
            ub_lay = QVBoxLayout(user_box)
            ub_lay.setContentsMargins(12, 8, 12, 8)
            ub_lay.setSpacing(3)
            u_hdr = QLabel("ВАШ ОТВЕТ:")
            u_hdr.setStyleSheet(
                f"font-family: {FONT_MONO}; font-size: 10px; font-weight: 700; "
                f"color: {COLOR_DANGER}; border: none; background: transparent;"
            )
            u_val = QLabel(err["user"] or "—")
            u_val.setWordWrap(True)
            u_val.setStyleSheet(
                f"font-family: {FONT_MONO}; font-size: 13px; font-weight: 700; "
                f"color: {COLOR_DANGER}; border: none; background: transparent;"
            )
            ub_lay.addWidget(u_hdr)
            ub_lay.addWidget(u_val)
            ans_row.addWidget(user_box, 1)

            # Блок эталонного ответа
            corr_box = QFrame()
            corr_box.setStyleSheet(
                f"QFrame {{ background-color: {COLOR_SUCCESS_BG}; "
                f"border: 1px solid {COLOR_SUCCESS}; border-radius: 2px; }}"
            )
            cb_lay = QVBoxLayout(corr_box)
            cb_lay.setContentsMargins(12, 8, 12, 8)
            cb_lay.setSpacing(3)
            c_hdr = QLabel("ПРАВИЛЬНО:")
            c_hdr.setStyleSheet(
                f"font-family: {FONT_MONO}; font-size: 10px; font-weight: 700; "
                f"color: {COLOR_SUCCESS}; border: none; background: transparent;"
            )
            c_val = QLabel(err["correct"])
            c_val.setWordWrap(True)
            c_val.setStyleSheet(
                f"font-family: {FONT_MONO}; font-size: 13px; font-weight: 700; "
                f"color: {COLOR_SUCCESS}; border: none; background: transparent;"
            )
            cb_lay.addWidget(c_hdr)
            cb_lay.addWidget(c_val)
            ans_row.addWidget(corr_box, 1)

            c_layout.addLayout(ans_row)
            inner_layout.addWidget(err_card)

        inner_layout.addStretch()
        scroll.setWidget(inner)
        layout.addWidget(scroll, 1)

        close_btn = QPushButton("Понятно, закрыть")
        close_btn.setCursor(QCursor(Qt.PointingHandCursor))
        close_btn.setMinimumHeight(44)
        close_btn.setMinimumWidth(210)
        close_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, 0, Qt.AlignCenter)

        root.addLayout(layout)
