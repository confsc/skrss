"""
Диалог тестирования по характеристикам (ТТХ) в стиле «Инженерное КБ».
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QGridLayout, QScrollArea, QWidget,
    QSizePolicy, QMessageBox, QFrame
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QCursor

from logic.scoring import check_answer, get_key_specs, get_quiz_specs, get_unit_options
from ui.result_dialog import ResultDialog

from styles import (
    COLOR_PRIMARY, COLOR_PRIMARY_DARK,
    COLOR_PRIMARY_PALE, COLOR_BG_MAIN, COLOR_CHROME, COLOR_CARD_BG, COLOR_CARD_BG_ALT,
    COLOR_BORDER, COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED, COLOR_TEXT_LIGHT,
    COLOR_SUCCESS, COLOR_SUCCESS_BG, COLOR_WARNING, COLOR_DANGER, COLOR_DANGER_BG,
    FONT_DISPLAY, FONT_MONO,
    BTN_PRIMARY_STYLE, BTN_SECONDARY_STYLE,
    make_badge_html, svg_pixmap
)

HEARTBEAT_INTERVAL = 30
STOP_CHECK_INTERVAL = 3
SERVER_CHECK_INTERVAL = 5

MASTER_MODIFIERS = Qt.ControlModifier | Qt.ShiftModifier
MASTER_KEY = Qt.Key_F1


def _percent_to_grade(percent):
    if percent >= 90:
        return 5
    if percent >= 70:
        return 4
    if percent >= 50:
        return 3
    return 2


class QuizDialog(QDialog):
    """Интерактивный бланк вопросов по ТТХ станции."""

    def __init__(
        self,
        station=None,
        parent=None,
        station_id=None,
        station_name=None,
        specs=None,
        time_limit=None,
        student_id=None,
        api_client=None,
        fio=None,
        group_name=None,
        is_control=False,
        is_server_mode=False,
    ):
        super().__init__(parent)

        self.is_control = is_control
        self.is_server_mode = is_server_mode
        self.api_client = api_client
        self.student_id = student_id
        self.fio = fio
        self.group_name = group_name

        self.result_data = None

        if is_server_mode:
            self.station = {"id": station_id, "name": station_name, "specs": specs}
            self.specs = specs
            self.setWindowTitle(f"Контроль: {station_name}")
        else:
            self.station = station
            if is_control:
                self.specs = get_quiz_specs(station)
                self.setWindowTitle(f"Контроль: {station['name']}")
            else:
                self.specs = get_key_specs(station)
                self.setWindowTitle(f"Входной контроль: {station['name']}")

        self.inputs = {}
        self.unit_inputs = {}
        self.result_labels = {}
        self.remaining = time_limit or 0
        self.time_limit = time_limit or 0
        self.finished = False
        self.forced_stop = False
        self.fail_count = 0

        self.resize(1160, 820)
        self.setMinimumSize(940, 640)
        self.setStyleSheet(f"QDialog {{ background-color: {COLOR_BG_MAIN}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Верхняя формулярная полоса
        st_title = self.station.get("name", "Тест")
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

        strip_lbl = QLabel(f"КОНТРОЛЬ ЗНАНИЙ ТТХ  ·  {st_title.upper()}")
        strip_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_lbl)
        strip_lay.addStretch()

        cnt_lbl = QLabel(f"ВОПРОСОВ: {len(self.specs)}")
        cnt_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(cnt_lbl)
        root.addWidget(top_strip)

        # Основное тело
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(24, 18, 24, 20)
        main_layout.setSpacing(14)

        # Шапка вопроса + таймер
        header_card = QFrame()
        header_card.setStyleSheet(f"""
            QFrame#QuizHeader {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        header_card.setObjectName("QuizHeader")
        h_layout = QHBoxLayout(header_card)
        h_layout.setContentsMargins(20, 14, 20, 14)
        h_layout.setSpacing(16)

        title_col = QVBoxLayout()
        title_col.setSpacing(6)

        mode_badge = (
            "СЕТЕВОЙ КОНТРОЛЬ"
            if is_server_mode
            else ("КОНТРОЛЬ ЗНАНИЙ" if is_control else "САМОПРОВЕРКА")
        )
        badge_lbl = QLabel(
            make_badge_html(mode_badge, COLOR_PRIMARY_PALE, COLOR_PRIMARY, COLOR_PRIMARY)
        )
        badge_lbl.setStyleSheet("border: none;")
        title_col.addWidget(badge_lbl, 0, Qt.AlignLeft)

        title = QLabel(f"Станция: {st_title}")
        title.setWordWrap(True)
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 21px; font-weight: 700; border: none;"
        )
        title_col.addWidget(title)
        h_layout.addLayout(title_col, 1)

        if is_server_mode and self.time_limit > 0:
            self.timer_box = QFrame()
            self._apply_timer_style(COLOR_PRIMARY_DARK, COLOR_PRIMARY)
            t_lay = QHBoxLayout(self.timer_box)
            t_lay.setContentsMargins(14, 10, 16, 10)
            t_lay.setSpacing(10)

            self._timer_ico = QLabel()
            self._timer_ico.setPixmap(svg_pixmap("clock", color=COLOR_PRIMARY, size=20))
            self._timer_ico.setStyleSheet("border: none; background: transparent;")
            t_lay.addWidget(self._timer_ico)

            self.timer_label = QLabel(self._fmt_time(self.time_limit))
            self.timer_label.setMinimumWidth(68)
            self.timer_label.setAlignment(Qt.AlignCenter)
            self.timer_label.setStyleSheet(
                f"font-family: {FONT_MONO}; color: {COLOR_TEXT_LIGHT}; "
                "font-size: 20px; font-weight: 700; border: none; background: transparent;"
            )
            t_lay.addWidget(self.timer_label)
            h_layout.addWidget(self.timer_box, 0, Qt.AlignVCenter)

        main_layout.addWidget(header_card)

        # Строка инструкции (векторная иконка вместо эмодзи)
        hint_row = QHBoxLayout()
        hint_row.setContentsMargins(2, 0, 2, 0)
        hint_row.setSpacing(8)
        hint_ico = QLabel()
        hint_ico.setPixmap(svg_pixmap("info", color=COLOR_PRIMARY, size=16))
        hint_row.addWidget(hint_ico)

        hint_text = (
            "Заполните параметры станции. Для величин укажите числовое значение и выберите единицу измерения."
            if is_server_mode or is_control
            else "Самостоятельно проверьте знание основных тактико-технических характеристик (ТТХ)."
        )
        hint = QLabel(hint_text)
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 13px;")
        hint_row.addWidget(hint, 1)
        main_layout.addLayout(hint_row)

        # Таблица вопросов с прокруткой
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        scroll.setStyleSheet(
            f"QScrollArea {{ border: 1.5px solid {COLOR_PRIMARY_DARK}; "
            f"border-radius: 3px; background-color: {COLOR_CARD_BG}; }}"
        )

        inner = QWidget()
        inner.setStyleSheet(f"background-color: {COLOR_CARD_BG};")
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(16, 14, 16, 14)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        LABEL_MIN = 290
        UNIT_MIN = 175
        RESULT_MIN = 54

        HEADER_STYLE = f"""
            color: {COLOR_TEXT_LIGHT};
            background-color: {COLOR_PRIMARY_DARK};
            font-family: {FONT_MONO};
            font-size: 11px;
            font-weight: 700;
            padding: 9px 12px;
            border-radius: 2px;
        """

        header_name = QLabel("ХАРАКТЕРИСТИКА / ВОПРОС")
        header_name.setStyleSheet(HEADER_STYLE)
        header_name.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header_name.setMinimumWidth(LABEL_MIN)
        grid.addWidget(header_name, 0, 0)

        header_val = QLabel("ЗНАЧЕНИЕ ОТВЕТА")
        header_val.setStyleSheet(HEADER_STYLE)
        header_val.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        grid.addWidget(header_val, 0, 1)

        header_unit = QLabel("ЕД. ИЗМЕРЕНИЯ")
        header_unit.setStyleSheet(HEADER_STYLE)
        header_unit.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header_unit.setMinimumWidth(UNIT_MIN)
        grid.addWidget(header_unit, 0, 2)

        header_res = QLabel("СТАТУС")
        header_res.setStyleSheet(HEADER_STYLE)
        header_res.setAlignment(Qt.AlignCenter)
        header_res.setMinimumWidth(RESULT_MIN)
        grid.addWidget(header_res, 0, 3)

        for row_idx, spec in enumerate(self.specs, start=1):
            label = QLabel(f"{spec['name']}:")
            label.setWordWrap(True)
            label.setMinimumWidth(LABEL_MIN)
            label.setStyleSheet(
                f"color: {COLOR_TEXT_PRIMARY}; font-size: 13px; font-weight: 600; padding: 4px 2px;"
            )
            label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            grid.addWidget(label, row_idx, 0)

            spec_type = spec.get("type", "text")

            if spec_type == "choice":
                widget = QComboBox()
                widget.addItem("")
                for opt in spec.get("options", []):
                    widget.addItem(opt)
                widget.setMinimumHeight(38)
                self.inputs[spec["name"]] = widget
                grid.addWidget(widget, row_idx, 1)
                grid.addWidget(self._make_empty_unit(UNIT_MIN), row_idx, 2)
            else:
                widget = QLineEdit()
                widget.setPlaceholderText("Введите ответ...")
                widget.setMinimumHeight(38)
                self.inputs[spec["name"]] = widget
                grid.addWidget(widget, row_idx, 1)

                unit_text = (spec.get("unit") or "").strip()
                if unit_text:
                    unit_options = get_unit_options(unit_text)
                    if unit_options:
                        unit_widget = QComboBox()
                        unit_widget.addItem("")
                        for opt in unit_options:
                            unit_widget.addItem(opt)
                        unit_widget.setMinimumWidth(UNIT_MIN)
                        unit_widget.setMinimumHeight(38)
                        self.unit_inputs[spec["name"]] = unit_widget
                        grid.addWidget(unit_widget, row_idx, 2)
                    else:
                        grid.addWidget(self._make_empty_unit(UNIT_MIN), row_idx, 2)
                else:
                    grid.addWidget(self._make_empty_unit(UNIT_MIN), row_idx, 2)

            result_lbl = QLabel("•")
            result_lbl.setFixedSize(RESULT_MIN - 6, 34)
            result_lbl.setAlignment(Qt.AlignCenter)
            result_lbl.setStyleSheet(
                f"background-color: {COLOR_BG_MAIN}; color: {COLOR_TEXT_MUTED}; "
                f"border: 1px solid {COLOR_BORDER}; border-radius: 2px; "
                f"font-family: {FONT_MONO}; font-size: 15px; font-weight: 700;"
            )
            self.result_labels[spec["name"]] = result_lbl
            grid.addWidget(result_lbl, row_idx, 3, alignment=Qt.AlignCenter)

        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 4)
        grid.setColumnStretch(2, 2)
        grid.setColumnStretch(3, 0)

        inner_layout.addLayout(grid)
        inner_layout.addStretch()
        scroll.setWidget(inner)
        main_layout.addWidget(scroll)

        # Нижние кнопки управления
        btns = QHBoxLayout()
        btns.setSpacing(12)

        cancel_btn = QPushButton("Прервать и выйти")
        cancel_btn.setCursor(QCursor(Qt.PointingHandCursor))
        cancel_btn.setMinimumHeight(44)
        cancel_btn.setMinimumWidth(180)
        cancel_btn.setStyleSheet(BTN_SECONDARY_STYLE)
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn)

        btns.addStretch()

        self.check_btn = QPushButton("Завершить и проверить  →")
        self.check_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.check_btn.setMinimumHeight(44)
        self.check_btn.setMinimumWidth(250)
        self.check_btn.setStyleSheet(BTN_PRIMARY_STYLE)
        self.check_btn.clicked.connect(self.check)
        btns.addWidget(self.check_btn)

        main_layout.addLayout(btns)
        root.addLayout(main_layout)

        # Таймеры (логика сохранена)
        if is_server_mode and self.time_limit > 0:
            self.timer = QTimer()
            self.timer.timeout.connect(self.tick)
            self.timer.start(1000)

        if is_server_mode and self.api_client:
            self.heartbeat_timer = QTimer()
            self.heartbeat_timer.timeout.connect(self.send_heartbeat)
            self.heartbeat_timer.start(HEARTBEAT_INTERVAL * 1000)
            self.send_heartbeat()

            self.stop_check_timer = QTimer()
            self.stop_check_timer.timeout.connect(self.check_if_stopped)
            self.stop_check_timer.start(STOP_CHECK_INTERVAL * 1000)

            self.server_check_timer = QTimer()
            self.server_check_timer.timeout.connect(self.check_server)
            self.server_check_timer.start(SERVER_CHECK_INTERVAL * 1000)

    def _apply_timer_style(self, bg_color, accent_color):
        if hasattr(self, "timer_box"):
            self.timer_box.setStyleSheet(
                f"QFrame {{ background-color: {bg_color}; "
                f"border: 1.5px solid {COLOR_PRIMARY_DARK}; border-radius: 3px; }}"
            )
        if hasattr(self, "_timer_ico"):
            self._timer_ico.setPixmap(svg_pixmap("clock", color=accent_color, size=20))

    def keyPressEvent(self, event):
        if (
            (self.is_control or self.is_server_mode)
            and event.modifiers() == MASTER_MODIFIERS
            and event.key() == MASTER_KEY
        ):
            self.autofill_correct_answers()
            event.accept()
            return
        super().keyPressEvent(event)

    @staticmethod
    def _make_empty_unit(min_width):
        """Создаёт placeholder QLabel '—' для пустой колонки единиц измерения."""
        lbl = QLabel("—")
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setMinimumHeight(38)
        lbl.setStyleSheet(
            f"background-color: {COLOR_BG_MAIN}; color: {COLOR_TEXT_MUTED}; "
            f"border: 1px solid {COLOR_BORDER}; border-radius: 2px; font-family: {FONT_MONO};"
        )
        lbl.setMinimumWidth(min_width)
        return lbl

    def autofill_correct_answers(self):
        for spec in self.specs:
            widget = self.inputs[spec["name"]]
            answer = spec["answer"]

            if isinstance(widget, QComboBox):
                idx = widget.findText(answer)
                if idx >= 0:
                    widget.setCurrentIndex(idx)
                else:
                    for i in range(widget.count()):
                        if widget.itemText(i).lower() == answer.lower():
                            widget.setCurrentIndex(i)
                            break
            else:
                widget.setText(answer)

                if spec["name"] in self.unit_inputs:
                    unit_widget = self.unit_inputs[spec["name"]]
                    correct_unit = (spec.get("unit") or "").strip()
                    idx = unit_widget.findText(correct_unit)
                    if idx >= 0:
                        unit_widget.setCurrentIndex(idx)

    def send_heartbeat(self):
        if self.api_client:
            self.api_client.heartbeat(
                student_id=self.student_id,
                fio=self.fio,
                group_name=self.group_name,
            )

    def check_server(self):
        if self.finished or not self.api_client:
            return

        if self.api_client.ping():
            self.fail_count = 0
        else:
            self.fail_count += 1
            if self.fail_count >= 3:
                self.forced_stop = True
                self.stop_all_timers()
                self.finished = True
                QMessageBox.warning(
                    self,
                    "Сервер недоступен",
                    "Связь с сервером преподавателя потеряна.\n\nТестирование прервано."
                )
                self.reject()

    def check_if_stopped(self):
        if self.finished or not self.api_client:
            return

        try:
            info = self.api_client.quiz_info()
        except Exception:
            return

        if not info.get("active"):
            self.forced_stop = True
            self.stop_all_timers()
            self.finished = True
            QMessageBox.warning(
                self,
                "Контроль остановлен",
                "Контроль был завершён преподавателем.\n\nТестирование закрывается."
            )
            self.reject()

    def stop_all_timers(self):
        for name in ["timer", "heartbeat_timer", "stop_check_timer", "server_check_timer"]:
            t = getattr(self, name, None)
            if t is not None:
                try:
                    t.stop()
                except Exception:
                    pass

    def _fmt_time(self, sec):
        m = sec // 60
        s = sec % 60
        return f"{m:02d}:{s:02d}"

    def tick(self):
        self.remaining -= 1
        self.timer_label.setText(self._fmt_time(max(0, self.remaining)))

        if 10 < self.remaining <= 60:
            self._apply_timer_style(COLOR_WARNING, COLOR_TEXT_LIGHT)
        elif self.remaining <= 10:
            self._apply_timer_style(COLOR_DANGER, COLOR_TEXT_LIGHT)

        if self.remaining <= 0:
            self.timer.stop()
            self.time_out()

    def time_out(self):
        if self.finished:
            return
        self.finished = True
        QMessageBox.warning(self, "Время вышло", "Время тестирования истекло. Ответы отправляются на проверку.")
        self.check(auto=True)

    def check(self, auto=False):
        if self.finished and not auto:
            return
        self.finished = True
        self.stop_all_timers()

        errors = []
        total_score = 0.0
        max_score = 0.0
        correct_count = 0

        for spec in self.specs:
            widget = self.inputs[spec["name"]]
            weight = spec.get("weight", 0.5)
            max_score += weight

            if isinstance(widget, QComboBox):
                user_answer = widget.currentText()
                user_unit = None
            else:
                user_answer = widget.text().strip()
                if spec["name"] in self.unit_inputs:
                    user_unit = self.unit_inputs[spec["name"]].currentText()
                else:
                    user_unit = None

            res_lbl = self.result_labels[spec["name"]]
            if check_answer(spec, user_answer, user_unit):
                total_score += weight
                correct_count += 1
                res_lbl.setText("")
                res_lbl.setPixmap(svg_pixmap("check", color=COLOR_SUCCESS, size=18))
                res_lbl.setStyleSheet(
                    f"background-color: {COLOR_SUCCESS_BG}; "
                    f"border: 1px solid {COLOR_SUCCESS}; border-radius: 2px;"
                )
            else:
                unit = (spec.get("unit") or "").strip()
                if unit and user_unit:
                    user_full = f"{user_answer} {user_unit}" if user_answer else "—"
                elif unit:
                    user_full = f"{user_answer} (единица не выбрана)" if user_answer else "—"
                else:
                    user_full = user_answer if user_answer else "—"
                correct_full = f"{spec['answer']} {unit}".strip()
                errors.append({
                    "name": spec["name"],
                    "user": user_full,
                    "correct": correct_full,
                })
                res_lbl.setText("")
                res_lbl.setPixmap(svg_pixmap("cross", color=COLOR_DANGER, size=18))
                res_lbl.setStyleSheet(
                    f"background-color: {COLOR_DANGER_BG}; "
                    f"border: 1px solid {COLOR_DANGER}; border-radius: 2px;"
                )

        percent = (total_score / max_score * 100) if max_score > 0 else 0
        grade = _percent_to_grade(percent)

        self.result_data = {
            "correct_count": correct_count,
            "total": len(self.specs),
            "percent": percent,
            "grade": grade,
            "errors": errors,
        }

        if self.is_server_mode and self.api_client and self.student_id:
            duration = self.time_limit - max(0, self.remaining)
            self.api_client.finish_quiz(
                self.student_id, correct_count, total_score, percent, duration
            )

        dialog = ResultDialog(
            station_name=self.station.get("name", ""),
            correct=correct_count,
            total=len(self.specs),
            percent=percent,
            errors=errors,
            is_control=self.is_control or self.is_server_mode,
        )
        dialog.exec_()
        self.accept()

    def closeEvent(self, event):
        if not self.finished and self.api_client and self.fio and self.group_name:
            try:
                self.api_client.disconnect(self.fio, self.group_name)
            except Exception:
                pass
        self.stop_all_timers()
        super().closeEvent(event)

    def reject(self):
        if not self.finished and self.api_client and self.fio and self.group_name:
            try:
                self.api_client.disconnect(self.fio, self.group_name)
            except Exception:
                pass
        self.stop_all_timers()
        super().reject()
