"""
Диалог фото-контроля (определение станции по внешнему виду) в стиле «Инженерное КБ».
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QWidget, QSizePolicy, QMessageBox, QFrame,
    QRadioButton, QButtonGroup
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QCursor

from logic.data_loader import get_cached_pixmap
from ui.result_dialog import ResultDialog
from ui.learning_window import ImageViewerDialog

from styles import (
    COLOR_PRIMARY, COLOR_PRIMARY_DARK,
    COLOR_PRIMARY_PALE, COLOR_BG_MAIN, COLOR_CHROME, COLOR_CARD_BG, COLOR_CARD_BG_ALT,
    COLOR_BORDER, COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED, COLOR_TEXT_LIGHT,
    COLOR_SUCCESS, COLOR_SUCCESS_BG, COLOR_WARNING, COLOR_DANGER, COLOR_WHITE,
    FONT_DISPLAY, FONT_MONO,
    BTN_PRIMARY_STYLE, BTN_SECONDARY_STYLE,
    svg_pixmap, set_result_mark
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


class PhotoQuizDialog(QDialog):
    """Тестирование распознавания радиорелейных и спутниковых станций по фото."""

    def __init__(
        self,
        station_name="Фото-контроль",
        photo_specs=None,
        time_limit=None,
        student_id=None,
        api_client=None,
        fio=None,
        group_name=None,
        parent=None,
    ):
        super().__init__(parent)

        self.api_client = api_client
        self.student_id = student_id
        self.fio = fio
        self.group_name = group_name
        self.photo_specs = photo_specs or []
        self.station_name = station_name

        self.remaining = time_limit or 0
        self.time_limit = time_limit or 0
        self.finished = False
        self.forced_stop = False
        self.fail_count = 0
        self.result_data = None

        self.photo_groups = {}
        self.photo_result_labels = {}

        self.setWindowTitle("Визуальный контроль: Распознавание станций")
        self.resize(1060, 840)
        self.setMinimumSize(880, 620)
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
        strip_lay.setContentsMargins(18, 0, 18, 0)
        strip_lay.setSpacing(10)

        bar = QFrame()
        bar.setFixedSize(7, 16)
        bar.setStyleSheet(f"background-color: {COLOR_PRIMARY}; border: none;")
        strip_lay.addWidget(bar)

        strip_lbl = QLabel("ВИЗУАЛЬНЫЙ КОНТРОЛЬ  ·  РАСПОЗНАВАНИЕ СТАНЦИЙ")
        strip_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none;"
        )
        strip_lay.addWidget(strip_lbl)
        strip_lay.addStretch()

        cnt_lbl = QLabel(f"ВОПРОСОВ: {len(self.photo_specs)}")
        cnt_lbl.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none;"
        )
        strip_lay.addWidget(cnt_lbl)
        root.addWidget(top_strip)

        # Основной блок
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(24, 18, 24, 20)
        main_layout.setSpacing(14)

        # Шапка
        header_card = QFrame()
        header_card.setStyleSheet(f"""
            QFrame#PhotoHeader {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        header_card.setObjectName("PhotoHeader")
        h_layout = QHBoxLayout(header_card)
        h_layout.setContentsMargins(20, 14, 20, 14)
        h_layout.setSpacing(16)

        title_col = QVBoxLayout()
        title_col.setSpacing(6)

        pill = QFrame()
        pill.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_SUCCESS_BG}; "
            f"border: 1px solid {COLOR_SUCCESS}; border-radius: 2px; }}"
        )
        pill_lay = QHBoxLayout(pill)
        pill_lay.setContentsMargins(10, 3, 10, 3)
        pill_lay.setSpacing(6)
        cam_ico = QLabel()
        cam_ico.setPixmap(svg_pixmap("camera", color=COLOR_SUCCESS, size=14))
        cam_ico.setStyleSheet("border: none; background: transparent;")
        pill_lay.addWidget(cam_ico)
        pill_txt = QLabel("ФОТО-РАСПОЗНАВАНИЕ")
        pill_txt.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_SUCCESS}; border: none; background: transparent;"
        )
        pill_lay.addWidget(pill_txt)
        title_col.addWidget(pill, 0, Qt.AlignLeft)

        title = QLabel(f"Определите комплекс по внешнему виду ({len(self.photo_specs)} вопросов)")
        title.setWordWrap(True)
        title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; color: {COLOR_PRIMARY_DARK}; "
            "font-size: 20px; font-weight: 700; border: none;"
        )
        title_col.addWidget(title)
        h_layout.addLayout(title_col, 1)

        if self.time_limit > 0:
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

        # Область прокрутки с фото-вопросами
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        scroll.setStyleSheet(
            f"QScrollArea {{ border: 1.5px solid {COLOR_PRIMARY_DARK}; "
            f"border-radius: 3px; background-color: {COLOR_BG_MAIN}; }}"
        )

        inner = QWidget()
        inner.setStyleSheet(f"background-color: {COLOR_BG_MAIN};")
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(14, 14, 14, 14)
        inner_layout.setSpacing(14)

        for idx, photo in enumerate(self.photo_specs):
            self._add_photo_question(inner_layout, idx, photo)

        inner_layout.addStretch()
        scroll.setWidget(inner)
        main_layout.addWidget(scroll)

        # Кнопки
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
        if self.time_limit > 0:
            self.timer = QTimer()
            self.timer.timeout.connect(self.tick)
            self.timer.start(1000)

        if self.api_client:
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

    def _add_photo_question(self, parent_layout, idx, photo):
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame#PhotoCard {{
                background-color: {COLOR_CARD_BG};
                border: 1.5px solid {COLOR_PRIMARY_DARK};
                border-radius: 3px;
            }}
        """)
        card.setObjectName("PhotoCard")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(18, 14, 18, 16)
        c_layout.setSpacing(12)

        header_row = QHBoxLayout()
        header_row.setSpacing(10)

        q_title = QLabel(
            f"Вопрос №{idx + 1}: {photo.get('question', 'Какая станция изображена на фотографии?')}"
        )
        q_title.setWordWrap(True)
        q_title.setStyleSheet(
            f"font-family: {FONT_DISPLAY}; font-size: 16px; font-weight: 700; "
            f"color: {COLOR_PRIMARY_DARK}; border: none; background: transparent;"
        )
        header_row.addWidget(q_title, 1)

        idx_pill = QLabel(f"#{idx + 1}/{len(self.photo_specs)}")
        idx_pill.setStyleSheet(
            f"font-family: {FONT_MONO}; font-size: 11px; font-weight: 700; "
            f"color: {COLOR_TEXT_MUTED}; background-color: {COLOR_CARD_BG_ALT}; "
            f"border: 1px solid {COLOR_BORDER}; border-radius: 2px; padding: 3px 8px;"
        )
        header_row.addWidget(idx_pill)

        res_lbl = QLabel("")
        res_lbl.setFixedSize(32, 26)
        res_lbl.setStyleSheet("border: none;")
        res_lbl.hide()
        self.photo_result_labels[idx] = res_lbl
        header_row.addWidget(res_lbl)
        c_layout.addLayout(header_row)

        content_row = QHBoxLayout()
        content_row.setSpacing(18)

        # Фото на контрастном белом фоне с перелистыванием
        img_frame = QFrame()
        img_frame.setStyleSheet(
            f"QFrame {{ background-color: {COLOR_WHITE}; "
            f"border: 1px solid {COLOR_PRIMARY_DARK}; border-radius: 2px; }}"
        )
        f_layout = QVBoxLayout(img_frame)
        f_layout.setContentsMargins(8, 8, 8, 8)
        f_layout.setSpacing(6)

        image_label = QLabel()
        image_label.setAlignment(Qt.AlignCenter)
        image_label.setMinimumHeight(210)
        image_label.setMinimumWidth(360)
        image_label.setStyleSheet("border: none; background: transparent;")

        raw_imgs = photo.get("images")
        if isinstance(raw_imgs, list) and raw_imgs:
            img_paths = [p for p in raw_imgs if p]
        else:
            img_paths = [photo["image"]] if photo.get("image") else []

        pixmaps = []
        for p in img_paths:
            px = get_cached_pixmap(p)
            if px and not px.isNull():
                pixmaps.append(px)

        state = {"idx": 0}

        if pixmaps:
            image_label.setPixmap(pixmaps[0].scaled(420, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            image_label.setCursor(QCursor(Qt.PointingHandCursor))
            image_label.setToolTip("Нажмите на фото для просмотра во весь экран")
        else:
            image_label.setText("(фотография отсутствует)")
            image_label.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; border: none;")

        f_layout.addWidget(image_label)

        if pixmaps:
            cnt_lbl = QLabel(f"1 / {len(pixmaps)}") if len(pixmaps) > 1 else None
            if cnt_lbl:
                cnt_lbl.setStyleSheet(
                    f"font-family: {FONT_MONO}; font-size: 12px; font-weight: 700; "
                    f"color: {COLOR_PRIMARY_DARK}; border: none; background: transparent;"
                )

            def _step(delta, lbl=image_label, c_lbl=cnt_lbl, pxs=pixmaps, st=state):
                if len(pxs) <= 1:
                    return
                st["idx"] = (st["idx"] + delta) % len(pxs)
                lbl.setPixmap(pxs[st["idx"]].scaled(420, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                if c_lbl:
                    c_lbl.setText(f"{st['idx'] + 1} / {len(pxs)}")

            def _open_full(event=None, pxs=pixmaps, q_idx=idx, st=state, lbl=image_label, c_lbl=cnt_lbl):
                dlg = ImageViewerDialog(
                    pxs,
                    f"Вопрос №{q_idx + 1}",
                    self,
                    start_index=st["idx"]
                )
                dlg.exec_()
                if dlg.current_idx != st["idx"]:
                    st["idx"] = dlg.current_idx
                    lbl.setPixmap(pxs[st["idx"]].scaled(420, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                    if c_lbl:
                        c_lbl.setText(f"{st['idx'] + 1} / {len(pxs)}")

            image_label.mousePressEvent = _open_full

            action_row = QHBoxLayout()
            action_row.setContentsMargins(4, 2, 4, 2)
            action_row.setSpacing(8)

            if len(pixmaps) > 1:
                prev_btn = QPushButton("◀")
                prev_btn.setToolTip("Предыдущее фото")
                prev_btn.setCursor(QCursor(Qt.PointingHandCursor))
                prev_btn.setFixedSize(32, 28)
                prev_btn.setStyleSheet(BTN_SECONDARY_STYLE)
                prev_btn.clicked.connect(lambda: _step(-1))
                action_row.addWidget(prev_btn)

                action_row.addWidget(cnt_lbl)

                next_btn = QPushButton("▶")
                next_btn.setToolTip("Следующее фото")
                next_btn.setCursor(QCursor(Qt.PointingHandCursor))
                next_btn.setFixedSize(32, 28)
                next_btn.setStyleSheet(BTN_SECONDARY_STYLE)
                next_btn.clicked.connect(lambda: _step(1))
                action_row.addWidget(next_btn)

            action_row.addStretch()

            zoom_btn = QPushButton("⛶  Во весь экран")
            zoom_btn.setToolTip("Раскрыть фото на весь экран для детального изучения")
            zoom_btn.setCursor(QCursor(Qt.PointingHandCursor))
            zoom_btn.setMinimumHeight(28)
            zoom_btn.setStyleSheet(f"""
                QPushButton {{
                    font-family: {FONT_DISPLAY};
                    font-size: 11px;
                    font-weight: 700;
                    color: {COLOR_PRIMARY_DARK};
                    background-color: {COLOR_CARD_BG};
                    border: 1px solid {COLOR_PRIMARY_DARK};
                    border-radius: 3px;
                    padding: 4px 10px;
                }}
                QPushButton:hover {{
                    background-color: {COLOR_PRIMARY_PALE};
                }}
            """)
            zoom_btn.clicked.connect(_open_full)
            action_row.addWidget(zoom_btn)

            f_layout.addLayout(action_row)

        content_row.addWidget(img_frame, 1)

        # Варианты ответа
        options_col = QVBoxLayout()
        options_col.setSpacing(8)
        btn_group = QButtonGroup(self)

        for opt_idx, option in enumerate(photo.get("options", [])):
            radio = QRadioButton(option)
            radio.setCursor(QCursor(Qt.PointingHandCursor))
            radio.setMinimumHeight(42)
            radio.setStyleSheet(f"""
                QRadioButton {{
                    font-size: 13px;
                    font-weight: 600;
                    color: {COLOR_TEXT_PRIMARY};
                    padding: 8px 14px;
                    background-color: {COLOR_BG_MAIN};
                    border: 1px solid {COLOR_BORDER};
                    border-radius: 2px;
                }}
                QRadioButton:hover {{
                    border-color: {COLOR_PRIMARY_DARK};
                    background-color: {COLOR_CARD_BG_ALT};
                }}
                QRadioButton:checked {{
                    border: 2px solid {COLOR_PRIMARY};
                    font-weight: 700;
                    color: {COLOR_PRIMARY_DARK};
                    background-color: {COLOR_PRIMARY_PALE};
                }}
            """)
            btn_group.addButton(radio, opt_idx)
            options_col.addWidget(radio)

        options_col.addStretch()
        content_row.addLayout(options_col, 1)
        c_layout.addLayout(content_row)

        self.photo_groups[idx] = btn_group
        parent_layout.addWidget(card)

    def keyPressEvent(self, event):
        if event.modifiers() == MASTER_MODIFIERS and event.key() == MASTER_KEY:
            self.autofill_correct_answers()
            event.accept()
            return
        super().keyPressEvent(event)

    @staticmethod
    def _extract_answer(photo):
        """Извлекает эталонный ответ из вопроса фото-контроля."""
        return (photo.get("answer") or photo.get("correct_answer") or "").strip()

    def autofill_correct_answers(self):
        for idx, photo in enumerate(self.photo_specs):
            correct = self._extract_answer(photo)
            group = self.photo_groups.get(idx)
            if not group:
                continue
            for btn in group.buttons():
                if btn.text().strip().lower() == correct.lower():
                    btn.setChecked(True)
                    break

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
                    self, "Сервер недоступен",
                    "Связь с сервером преподавателя потеряна.\n\nРабота остановлена."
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
                self, "Контроль завершён",
                "Контроль завершён преподавателем.\n\nРабота остановлена."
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
        correct_count = 0
        total = len(self.photo_specs)

        for idx, photo in enumerate(self.photo_specs):
            group = self.photo_groups.get(idx)
            selected_btn = group.checkedButton() if group else None
            user_ans = selected_btn.text().strip() if selected_btn else ""
            correct_ans = self._extract_answer(photo)

            if user_ans and correct_ans and user_ans.lower() == correct_ans.lower():
                correct_count += 1
                if idx in self.photo_result_labels:
                    self.photo_result_labels[idx].show()
                    set_result_mark(self.photo_result_labels[idx], "ok")
            else:
                label_hint = photo.get("station_name") or photo.get("question") or "Определение станции"
                errors.append({
                    "name": f"Вопрос №{idx + 1} ({label_hint})",
                    "user": user_ans if user_ans else "Не выбран",
                    "correct": correct_ans,
                })
                if idx in self.photo_result_labels:
                    self.photo_result_labels[idx].show()
                    set_result_mark(self.photo_result_labels[idx], "err")

        percent = (correct_count / total * 100) if total > 0 else 0
        grade = _percent_to_grade(percent)

        self.result_data = {
            "correct_count": correct_count,
            "total": total,
            "percent": percent,
            "grade": grade,
            "errors": errors,
        }

        if self.api_client and self.student_id:
            duration = self.time_limit - max(0, self.remaining)
            self.api_client.finish_quiz(
                self.student_id, correct_count, float(correct_count), percent, duration
            )

        dialog = ResultDialog(
            station_name="Фото-контроль станций",
            correct=correct_count,
            total=total,
            percent=percent,
            errors=errors,
            is_control=True,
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
