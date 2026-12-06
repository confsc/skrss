"""
Единая дизайн-система «Инженерное КБ» (Variant 3) для клиентского и серверного ПО.
Содержит цветовую палитру, типографические константы, глобальный QSS,
векторные SVG-пиктограммы (рендеринг через QSvgRenderer) и фабрики компонентов.
"""

from __future__ import annotations

import os
from PyQt5.QtCore import QByteArray, QRectF, Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import QLabel


# ==============================================================================
# ПАЛИТРА «ИНЖЕНЕРНОЕ КБ»
# ==============================================================================
PAL = {
    "bg": "#EAE6DD",           # Тёплый матовый ватман (основной фон окна)
    "chrome": "#E1DDD2",       # Панель управления / формулярная шапка
    "surface": "#F4F1EA",      # Лист / карточка / поле ввода
    "surface_alt": "#E7E2D7",  # Чередующиеся строки и вспомогательные плашки
    "ink": "#181917",          # Графитовая тушь (основной текст и чёткие рамки)
    "text_sec": "#403E38",     # Вторичный читаемый текст
    "muted": "#5E5C54",        # Метаданные и подписи
    "border": "#B8B2A6",       # Вторичные hairline-линии
    "accent": "#D94E1F",       # Инженерный оранжевый (ключевые CTA и маркеры)
    "accent_hover": "#B83F16", # Наведение на оранжевый
    "accent_press": "#963210", # Нажатие
    "accent_soft": "#F4DDD4",  # Мягкий оттенок оранжевого для выделений
    "green": "#245943",        # Хвойно-защитный (готовность / успех)
    "green_hover": "#1B4433",
    "green_soft": "#DDECE4",
    "warn": "#B45309",         # Предупреждение (таймер < 15с / в процессе)
    "warn_soft": "#F8E8CC",
    "danger": "#B91C1C",       # Аварийный / критический
    "danger_hover": "#991B1B",
    "danger_soft": "#F7DADA",
    "info": "#1D4ED8",         # Служебный инфо-синий
    "info_soft": "#E0E7FF",
    "light": "#F4F1EA",        # Светлый текст на тёмных/акцентных кнопках
    "white": "#FFFFFF",        # Контрастный белый для фотосхем с чёрными выносками
}

# Псевдонимы обратной совместимости для существующих модулей и тестов
COLOR_PRIMARY = PAL["accent"]
COLOR_PRIMARY_DARK = PAL["ink"]
COLOR_PRIMARY_HOVER = PAL["accent_hover"]
COLOR_PRIMARY_PALE = PAL["accent_soft"]

COLOR_BG_MAIN = PAL["bg"]
COLOR_CHROME = PAL["chrome"]
COLOR_CARD_BG = PAL["surface"]
COLOR_CARD_BG_ALT = PAL["surface_alt"]
COLOR_BORDER = PAL["border"]
COLOR_BORDER_HOVER = PAL["ink"]
COLOR_BORDER_INK = PAL["ink"]

COLOR_TEXT_PRIMARY = PAL["ink"]
COLOR_TEXT_SECONDARY = PAL["text_sec"]
COLOR_TEXT_MUTED = PAL["muted"]
COLOR_TEXT_LIGHT = PAL["light"]
COLOR_WHITE = PAL["white"]

COLOR_SUCCESS = PAL["green"]
COLOR_SUCCESS_BG = PAL["green_soft"]
COLOR_WARNING = PAL["warn"]
COLOR_WARNING_BG = PAL["warn_soft"]
COLOR_DANGER = PAL["danger"]
COLOR_DANGER_BG = PAL["danger_soft"]
COLOR_INFO = PAL["info"]
COLOR_INFO_BG = PAL["info_soft"]


# ==============================================================================
# ТИПОГРАФИКА
# ==============================================================================
FONT_DISPLAY = '"Bahnschrift", "Segoe UI", Arial, sans-serif'
FONT_UI = '"Segoe UI", Arial, sans-serif'
FONT_MONO = '"Consolas", "Courier New", monospace'


def setup_kb_font(app) -> None:
    """Регистрирует системные шрифты (для offscreen/headless) и задаёт базовый шрифт."""
    if not QFontDatabase().families():
        windir = os.environ.get("WINDIR", r"C:\Windows")
        fonts_dir = os.path.join(windir, "Fonts")
        for fname in (
            "bahnschrift.ttf",
            "segoeui.ttf",
            "segoeuib.ttf",
            "consola.ttf",
            "consolab.ttf",
        ):
            fp = os.path.join(fonts_dir, fname)
            if os.path.exists(fp):
                QFontDatabase.addApplicationFont(fp)
    if app is not None:
        app.setFont(QFont("Segoe UI", 10))


# ==============================================================================
# ВЕКТОРНЫЕ SVG-ПИКТОГРАММЫ (вместо Unicode-эмодзи)
# ==============================================================================
APP_SVGS: dict[str, str] = {
    "radar": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 20v-6"/><path d="M8.5 16.5L12 14l3.5 2.5"/><path d="M6 20h12"/>'
        '<path d="M7.5 11.5a6.5 6.5 0 0 1 9-9"/><path d="M10.2 10.2a3 3 0 0 1 4.2-4.2"/>'
        '<circle cx="13.5" cy="7.5" r="1.2" fill="{c}" stroke="none"/></svg>'
    ),
    "dish": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 10a8 8 0 0 0 11.3 11.3L4 10Z"/><path d="M9.7 15.7L15 10.4"/>'
        '<path d="M15 4a5 5 0 0 1 5 5"/><path d="M15 7a2 2 0 0 1 2 2"/><path d="M6 21h9"/></svg>'
    ),
    "book": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v17H6.5a2.5 2.5 0 0 0-2.5 2.5Z"/>'
        '<path d="M4 5.5V20"/><path d="M8 7h8"/><path d="M8 11h6"/></svg>'
    ),
    "shield": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 3l7 3v5c0 4.5-3 8.4-7 10-4-1.6-7-5.5-7-10V6l7-3Z"/>'
        '<path d="M9.5 12.2l1.8 1.8 3.6-3.8"/></svg>'
    ),
    "search": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>'
    ),
    "zoom": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>'
        '<path d="M11 8v6"/><path d="M8 11h6"/></svg>'
    ),
    "clock": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/></svg>'
    ),
    "camera": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 8h3l2-2h6l2 2h3v11H4V8Z"/><circle cx="12" cy="13.5" r="3.2"/></svg>'
    ),
    "play": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="6,4 20,12 6,20" fill="{c}"/></svg>'
    ),
    "stop": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="6" y="6" width="12" height="12" fill="{c}"/></svg>'
    ),
    "trash": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 7h16"/><path d="M9 7V4h6v3"/><path d="M7 7l1 13h8l1-13"/></svg>'
    ),
    "lan": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="9" y="3" width="6" height="5" rx="1"/>'
        '<rect x="3" y="16" width="6" height="5" rx="1"/>'
        '<rect x="15" y="16" width="6" height="5" rx="1"/>'
        '<path d="M12 8v4"/><path d="M6 16v-4h12v4"/></svg>'
    ),
    "check": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2.2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 12.5l4.5 4.5L19 7"/></svg>'
    ),
    "cross": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2.2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M6 6l12 12"/><path d="M18 6l-12 12"/></svg>'
    ),
    "info": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/>'
        '<circle cx="12" cy="7.8" r="0.9" fill="{c}" stroke="none"/></svg>'
    ),
    "back": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M19 12H5"/><path d="M11 6l-6 6 6 6"/></svg>'
    ),
    "history": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 5h16v14H4Z"/><path d="M8 9h8"/><path d="M8 13h8"/><path d="M8 17h5"/></svg>'
    ),
    "circle": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="6"/></svg>'
    ),
    "lock": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="5" y="11" width="14" height="10" rx="2"/>'
        '<path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>'
    ),
    "unlock": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="5" y="11" width="14" height="10" rx="2"/>'
        '<path d="M8 11V7a4 4 0 0 1 7.6-1.7"/></svg>'
    ),
    "plus": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 5v14"/><path d="M5 12h14"/></svg>'
    ),
    "save": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 3h11l3 3v15H5V3Z"/><path d="M8 3v6h8V3"/>'
        '<rect x="8" y="14" width="8" height="7"/></svg>'
    ),
    "upload": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 16V4"/><path d="M7 9l5-5 5 5"/>'
        '<path d="M4 20h16"/></svg>'
    ),
    "download": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 4v12"/><path d="M7 11l5 5 5-5"/>'
        '<path d="M4 20h16"/></svg>'
    ),
    "sliders": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 7h16"/><circle cx="9" cy="7" r="2" fill="{c}"/>'
        '<path d="M4 17h16"/><circle cx="15" cy="17" r="2" fill="{c}"/></svg>'
    ),
    "key": (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="7.5" cy="15.5" r="4.5"/><path d="M10.8 12.2L20 3"/>'
        '<path d="M16 7l3 3"/></svg>'
    ),
}


def svg_pixmap(name: str, color: str = COLOR_TEXT_PRIMARY, size: int = 18, dpr: float = 2.0) -> QPixmap:
    """Рендерит SVG-пиктограмму в чёткий HiDPI QPixmap."""
    svg_template = APP_SVGS.get(name, APP_SVGS["info"])
    xml_bytes = QByteArray(svg_template.format(c=color).encode("utf-8"))
    px_size = max(1, int(round(size * dpr)))
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.transparent)
    renderer = QSvgRenderer(xml_bytes)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, px_size, px_size))
    painter.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def svg_icon(name: str, color: str = COLOR_TEXT_PRIMARY, size: int = 18) -> QIcon:
    """Создаёт QIcon с чёткими растрами для 1x/2x экранов и disabled-состояния."""
    icon = QIcon()
    icon.addPixmap(svg_pixmap(name, color=color, size=size, dpr=2.0), QIcon.Normal)
    icon.addPixmap(svg_pixmap(name, color=COLOR_TEXT_MUTED, size=size, dpr=2.0), QIcon.Disabled)
    return icon


def make_svg_badge(
    name: str,
    bg: str = COLOR_TEXT_PRIMARY,
    icon_color: str = COLOR_TEXT_LIGHT,
    box_size: int = 36,
    icon_size: int = 18,
    border: str | None = None,
) -> QLabel:
    """Создаёт квадратный знак-блок с векторной пиктограммой."""
    lbl = QLabel()
    lbl.setFixedSize(box_size, box_size)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setPixmap(svg_pixmap(name, color=icon_color, size=icon_size))
    border_css = f"border: 1.5px solid {border};" if border else "border: none;"
    lbl.setStyleSheet(
        f"background-color: {bg}; {border_css} border-radius: 3px;"
    )
    return lbl


_CHEVRON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chevron_down.svg").replace("\\", "/")
_CHEVRON_UP_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chevron_up.svg").replace("\\", "/")

# ==============================================================================
# ГЛОБАЛЬНЫЙ СТИЛЬ ПРИЛОЖЕНИЯ (QSS)
# ==============================================================================
GLOBAL_APP_STYLE = f"""
QWidget {{
    background-color: {COLOR_BG_MAIN};
    color: {COLOR_TEXT_PRIMARY};
    font-family: {FONT_UI};
    font-size: 13px;
}}

QMainWindow, QDialog {{
    background-color: {COLOR_BG_MAIN};
}}

QLabel {{
    background-color: transparent;
    color: {COLOR_TEXT_PRIMARY};
}}

/* Скроллбары */
QScrollBar:vertical {{
    border: none;
    background: {COLOR_BG_MAIN};
    width: 10px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: {COLOR_BORDER};
    min-height: 28px;
    border-radius: 2px;
    margin: 2px;
}}
QScrollBar::handle:vertical:hover {{
    background: {COLOR_TEXT_MUTED};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    border: none;
    background: {COLOR_BG_MAIN};
    height: 10px;
    margin: 0px;
}}
QScrollBar::handle:horizontal {{
    background: {COLOR_BORDER};
    min-width: 28px;
    border-radius: 2px;
    margin: 2px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {COLOR_TEXT_MUTED};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

/* Поля ввода */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{
    background-color: {COLOR_CARD_BG};
    border: 1.5px solid {COLOR_BORDER};
    border-radius: 3px;
    padding: 7px 12px;
    min-height: 20px;
    font-size: 13px;
    color: {COLOR_TEXT_PRIMARY};
    selection-background-color: {COLOR_PRIMARY_PALE};
    selection-color: {COLOR_TEXT_PRIMARY};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    background-color: {COLOR_WHITE};
    border: 1.5px solid {COLOR_BORDER_INK};
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {{
    border-color: {COLOR_TEXT_MUTED};
}}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid {COLOR_BORDER};
    border-bottom: 1px solid {COLOR_BORDER};
    background-color: {COLOR_CHROME};
}}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 24px;
    border-left: 1px solid {COLOR_BORDER};
    background-color: {COLOR_CHROME};
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url({_CHEVRON_UP_PATH});
    width: 10px;
    height: 10px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url({_CHEVRON_PATH});
    width: 10px;
    height: 10px;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background-color: {COLOR_CARD_BG_ALT};
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 30px;
    border-left: 1px solid {COLOR_BORDER};
    background-color: {COLOR_CHROME};
    border-top-right-radius: 2px;
    border-bottom-right-radius: 2px;
}}
QComboBox::down-arrow {{
    image: url({_CHEVRON_PATH});
    width: 12px;
    height: 12px;
}}
QComboBox QAbstractItemView {{
    background-color: {COLOR_CARD_BG};
    border: 1.5px solid {COLOR_BORDER_INK};
    selection-background-color: {COLOR_PRIMARY_PALE};
    selection-color: {COLOR_TEXT_PRIMARY};
    outline: 0;
}}

/* Списки станций */
QListWidget {{
    background-color: {COLOR_CARD_BG};
    border: 1.5px solid {COLOR_BORDER_INK};
    border-radius: 3px;
    outline: 0;
    padding: 4px;
    font-size: 13px;
}}
QListWidget::item {{
    padding: 9px 10px;
    border-radius: 2px;
    margin-bottom: 2px;
    color: {COLOR_TEXT_PRIMARY};
}}
QListWidget::item:hover {{
    background-color: {COLOR_CARD_BG_ALT};
}}
QListWidget::item:selected {{
    background-color: {COLOR_PRIMARY_PALE};
    color: {COLOR_TEXT_PRIMARY};
    font-weight: 700;
    border-left: 4px solid {COLOR_PRIMARY};
}}

/* Таблицы (Мониторинг и История) */
QTableWidget {{
    background-color: {COLOR_CARD_BG};
    border: 1.5px solid {COLOR_BORDER_INK};
    border-radius: 3px;
    gridline-color: {COLOR_BORDER};
    outline: 0;
    font-size: 13px;
    alternate-background-color: {COLOR_CARD_BG_ALT};
}}
QTableWidget::item {{
    padding: 6px 10px;
    border-bottom: 1px solid {COLOR_CARD_BG_ALT};
}}
QTableWidget::item:selected {{
    background-color: {COLOR_PRIMARY_PALE};
    color: {COLOR_TEXT_PRIMARY};
}}
QHeaderView::section {{
    background-color: {COLOR_CHROME};
    color: {COLOR_TEXT_PRIMARY};
    padding: 9px 10px;
    border: none;
    border-bottom: 1.5px solid {COLOR_BORDER_INK};
    border-right: 1px solid {COLOR_BORDER};
    font-weight: 700;
    font-size: 11px;
}}

/* Вкладки (QTabWidget) — сохраняем достаточную ширину без усечения текста */
QTabWidget::pane {{
    border: 1.5px solid {COLOR_BORDER_INK};
    border-radius: 3px;
    background-color: {COLOR_CARD_BG};
    top: -1px;
}}
QTabBar::tab {{
    background-color: {COLOR_CHROME};
    color: {COLOR_TEXT_MUTED};
    border: 1.5px solid {COLOR_BORDER};
    border-bottom: none;
    border-top-left-radius: 3px;
    border-top-right-radius: 3px;
    padding: 10px 28px;
    margin-right: 4px;
    min-width: 260px;
    font-weight: 700;
    font-size: 13px;
}}
QTabBar::tab:selected {{
    background-color: {COLOR_CARD_BG};
    color: {COLOR_TEXT_PRIMARY};
    border: 1.5px solid {COLOR_BORDER_INK};
    border-top: 3px solid {COLOR_PRIMARY};
    border-bottom: 1px solid {COLOR_CARD_BG};
}}
QTabBar::tab:hover:!selected {{
    background-color: {COLOR_CARD_BG_ALT};
    color: {COLOR_TEXT_PRIMARY};
}}

/* Чекбоксы */
QCheckBox {{
    spacing: 10px;
    font-size: 13px;
    color: {COLOR_TEXT_PRIMARY};
    background: transparent;
}}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 2px;
    border: 1.5px solid {COLOR_BORDER_INK};
    background-color: {COLOR_CARD_BG};
}}
QCheckBox::indicator:checked {{
    background-color: {COLOR_PRIMARY};
    border-color: {COLOR_BORDER_INK};
}}
QCheckBox::indicator:hover {{
    border-color: {COLOR_PRIMARY};
}}

/* Подсказки (ToolTip) */
QToolTip {{
    background-color: {COLOR_TEXT_PRIMARY};
    color: {COLOR_TEXT_LIGHT};
    border: 1px solid {COLOR_BORDER};
    padding: 5px 9px;
    border-radius: 2px;
    font-size: 12px;
}}
"""


# ==============================================================================
# КОМПОНЕНТНЫЕ СТИЛИ
# ==============================================================================
BTN_PRIMARY_STYLE = f"""
QPushButton {{
    background-color: {COLOR_PRIMARY};
    color: {COLOR_TEXT_LIGHT};
    border: 1.5px solid {COLOR_BORDER_INK};
    border-radius: 3px;
    padding: 9px 18px;
    min-height: 20px;
    font-weight: 700;
    font-size: 13px;
}}
QPushButton:hover {{
    background-color: {COLOR_PRIMARY_HOVER};
}}
QPushButton:pressed {{
    background-color: {PAL["accent_press"]};
}}
QPushButton:disabled {{
    background-color: {COLOR_BORDER};
    color: {COLOR_TEXT_MUTED};
    border-color: {COLOR_BORDER};
}}
"""

BTN_DARK_STYLE = f"""
QPushButton {{
    background-color: {COLOR_TEXT_PRIMARY};
    color: {COLOR_TEXT_LIGHT};
    border: 1.5px solid {COLOR_BORDER_INK};
    border-radius: 3px;
    padding: 9px 18px;
    min-height: 20px;
    font-weight: 700;
    font-size: 13px;
}}
QPushButton:hover {{
    background-color: #2B2D2A;
}}
QPushButton:pressed {{
    background-color: #0E0F0D;
}}
QPushButton:disabled {{
    background-color: {COLOR_BORDER};
    color: {COLOR_TEXT_MUTED};
    border-color: {COLOR_BORDER};
}}
"""

BTN_SECONDARY_STYLE = f"""
QPushButton {{
    background-color: {COLOR_CARD_BG};
    color: {COLOR_TEXT_PRIMARY};
    border: 1.5px solid {COLOR_BORDER_INK};
    border-radius: 3px;
    padding: 8px 16px;
    min-height: 20px;
    font-weight: 700;
    font-size: 13px;
}}
QPushButton:hover {{
    background-color: {COLOR_CHROME};
}}
QPushButton:pressed {{
    background-color: {COLOR_CARD_BG_ALT};
}}
QPushButton:disabled {{
    background-color: {COLOR_BG_MAIN};
    color: {COLOR_TEXT_MUTED};
    border-color: {COLOR_BORDER};
}}
"""

BTN_DANGER_STYLE = f"""
QPushButton {{
    background-color: {COLOR_DANGER};
    color: {COLOR_TEXT_LIGHT};
    border: 1.5px solid {COLOR_BORDER_INK};
    border-radius: 3px;
    padding: 9px 18px;
    min-height: 20px;
    font-weight: 700;
    font-size: 13px;
}}
QPushButton:hover {{
    background-color: {PAL["danger_hover"]};
}}
QPushButton:disabled {{
    background-color: {COLOR_BORDER};
    color: {COLOR_TEXT_MUTED};
    border-color: {COLOR_BORDER};
}}
"""

BTN_SUCCESS_STYLE = f"""
QPushButton {{
    background-color: {COLOR_SUCCESS};
    color: {COLOR_TEXT_LIGHT};
    border: 1.5px solid {COLOR_BORDER_INK};
    border-radius: 3px;
    padding: 9px 18px;
    min-height: 20px;
    font-weight: 700;
    font-size: 13px;
}}
QPushButton:hover {{
    background-color: {PAL["green_hover"]};
}}
QPushButton:disabled {{
    background-color: {COLOR_BORDER};
    color: {COLOR_TEXT_MUTED};
    border-color: {COLOR_BORDER};
}}
"""

CARD_STYLE = f"""
QFrame {{
    background-color: {COLOR_CARD_BG};
    border: 1.5px solid {COLOR_BORDER_INK};
    border-radius: 3px;
}}
"""


def apply_shadow(widget, blur: int = 16, y_offset: int = 4, alpha: int = 20) -> None:
    """В стиле «Инженерное КБ» жёсткие рамки заменяют размытые тени."""
    _ = (widget, blur, y_offset, alpha)


def set_result_mark(label: QLabel, state: str) -> None:
    """Обновляет индикатор ответа ('ok', 'err', 'pending') векторной пиктограммой."""
    label.setAlignment(Qt.AlignCenter)
    if state == "ok":
        label.setText("")
        label.setPixmap(svg_pixmap("check", color=COLOR_SUCCESS, size=18))
        label.setStyleSheet(
            f"background-color: {COLOR_SUCCESS_BG}; "
            f"border: 1px solid {COLOR_SUCCESS}; border-radius: 2px;"
        )
    elif state == "err":
        label.setText("")
        label.setPixmap(svg_pixmap("cross", color=COLOR_DANGER, size=18))
        label.setStyleSheet(
            f"background-color: {COLOR_DANGER_BG}; "
            f"border: 1px solid {COLOR_DANGER}; border-radius: 2px;"
        )
    else:
        label.clear()
        label.setText("•")
        label.setStyleSheet(
            f"background-color: {COLOR_BG_MAIN}; color: {COLOR_TEXT_MUTED}; "
            f"border: 1px solid {COLOR_BORDER}; border-radius: 2px; "
            f"font-family: {FONT_MONO}; font-size: 15px; font-weight: 700;"
        )


def make_badge_html(text: str, bg_color: str, fg_color: str, border_color: str | None = None) -> str:
    """Формирует HTML для технического бейджа с чёткой рамкой."""
    b_col = border_color or fg_color
    return (
        f'<span style="background-color: {bg_color}; color: {fg_color}; '
        f'border: 1px solid {b_col}; font-family: {FONT_MONO}; '
        f'padding: 2px 8px; border-radius: 2px; font-weight: 700; font-size: 11px;">'
        f'{text}</span>'
    )
