"""
Генерация HTML-таблицы тактико-технических характеристик (ТТХ)
в стиле «Инженерное КБ» (совместимо с движком QTextBrowser Qt5).
"""

import html as _html

try:
    from styles import (
        COLOR_PRIMARY,
        COLOR_PRIMARY_DARK,
        COLOR_BORDER,
        COLOR_CARD_BG,
        COLOR_CARD_BG_ALT,
        COLOR_TEXT_PRIMARY,
        COLOR_TEXT_SECONDARY,
        COLOR_WHITE,
        FONT_DISPLAY,
        FONT_MONO,
        FONT_UI,
    )
except ImportError:
    from ui.styles import (
        COLOR_PRIMARY,
        COLOR_PRIMARY_DARK,
        COLOR_BORDER,
        COLOR_CARD_BG,
        COLOR_CARD_BG_ALT,
        COLOR_TEXT_PRIMARY,
        COLOR_TEXT_SECONDARY,
        COLOR_WHITE,
        FONT_DISPLAY,
        FONT_MONO,
        FONT_UI,
    )


def build_specs_html(station):
    """Формирует HTML-таблицу ТТХ с явным чередованием строк для QTextBrowser."""
    specs = station["specs"]

    rows_html = []
    for idx, spec in enumerate(specs):
        unit = (spec.get("unit") or "").strip()
        raw_name = f"{spec['name']}, {unit}" if unit else spec["name"]
        name = _html.escape(str(raw_name))
        answer = _html.escape(str(spec.get("answer") or "—"))
        row_bg = COLOR_CARD_BG_ALT if idx % 2 == 0 else COLOR_CARD_BG
        rows_html.append(
            f"<tr style='background-color: {row_bg};'>"
            f"<td class='name'>{name}</td>"
            f"<td class='value'>{answer}</td>"
            f"</tr>"
        )

    html = f"""
    <style>
        body {{
            font-family: {FONT_UI};
            color: {COLOR_TEXT_PRIMARY};
            background-color: transparent;
            margin: 0;
            padding: 2px;
        }}
        h3 {{
            font-family: {FONT_DISPLAY};
            color: {COLOR_PRIMARY_DARK};
            font-size: 16px;
            font-weight: 700;
            margin: 4px 0 10px 0;
            padding-bottom: 6px;
            border-bottom: 2px solid {COLOR_PRIMARY};
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 4px;
            border: 1px solid {COLOR_PRIMARY_DARK};
        }}
        th {{
            background-color: {COLOR_PRIMARY_DARK};
            color: {COLOR_WHITE};
            font-family: {FONT_MONO};
            padding: 9px 12px;
            text-align: left;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.4px;
        }}
        td {{
            padding: 9px 12px;
            border-bottom: 1px solid {COLOR_BORDER};
            vertical-align: middle;
            font-size: 13px;
        }}
        td.name {{
            color: {COLOR_TEXT_SECONDARY};
            font-weight: 500;
            width: 58%;
        }}
        td.value {{
            font-family: {FONT_MONO};
            color: {COLOR_PRIMARY_DARK};
            font-weight: 700;
            text-align: right;
            width: 42%;
        }}
    </style>
    <h3>Тактико-технические характеристики (ТТХ)</h3>
    <table width="100%" cellspacing="0" cellpadding="0">
        <tr>
            <th style='width: 58%;'>ХАРАКТЕРИСТИКА</th>
            <th style='width: 42%; text-align: right;'>ЗНАЧЕНИЕ</th>
        </tr>
        {''.join(rows_html)}
    </table>
    """
    return html
