"""
Реэкспорт единых стилей из shared/kb_theme.py для клиентских модулей и тестов.
"""

import os
import sys

_ui_dir = os.path.dirname(os.path.abspath(__file__))
_meipass = getattr(sys, "_MEIPASS", None)
_shared_candidates = (
    [os.path.join(_meipass, "shared")] if _meipass else []
) + [os.path.abspath(os.path.join(_ui_dir, "..", "..", "shared"))]

for _candidate in _shared_candidates:
    if os.path.isdir(_candidate) and _candidate not in sys.path:
        sys.path.insert(0, _candidate)

from kb_theme import *  # noqa: F401, F403
