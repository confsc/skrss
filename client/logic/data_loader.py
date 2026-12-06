"""
Загрузчик каталога станций и кэш изображений.
Поддерживает горячую перезагрузку после редактирования конфигурации или синхронизации.
"""

import json
import os
import sys

try:
    from admin_config import resolve_data_dir, resolve_images_dir
except ImportError:
    _shared = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "shared"))
    if os.path.isdir(_shared) and _shared not in sys.path:
        sys.path.insert(0, _shared)
    from admin_config import resolve_data_dir, resolve_images_dir

_stations_cache = None
_stations_mtime = None
_pixmaps_cache = {}


def resource_path(relative_path):
    """Возвращает полный путь к ресурсу в _internal/ (onedir), _MEIPASS или dev-каталоге."""
    norm = (relative_path or "").replace("/", os.sep).replace("\\", os.sep).lstrip(os.sep)
    if norm.startswith(f"data{os.sep}"):
        sub = norm[len(f"data{os.sep}"):]
        return os.path.join(resolve_data_dir("client"), sub)
    if norm.startswith(f"images{os.sep}"):
        sub = norm[len(f"images{os.sep}"):]
        return os.path.join(resolve_images_dir("client"), sub)
    if norm == "data":
        return resolve_data_dir("client")
    if norm == "images":
        return resolve_images_dir("client")

    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        internal_candidate = os.path.join(exe_dir, "_internal", norm)
        if os.path.exists(internal_candidate):
            return internal_candidate
        exe_candidate = os.path.join(exe_dir, norm)
        if os.path.exists(exe_candidate):
            return exe_candidate
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, norm)
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, norm)


def reload_stations():
    """Сбрасывает кэш станций и изображений и загружает обновлённый stations.json."""
    global _stations_cache, _stations_mtime, _pixmaps_cache
    _stations_cache = None
    _stations_mtime = None
    _pixmaps_cache.clear()
    return load_stations()


def get_cached_pixmap(relative_path):
    """Возвращает кэшированный QPixmap для переданного относительного пути к изображению."""
    global _pixmaps_cache
    if not relative_path:
        return None
    if relative_path not in _pixmaps_cache:
        from PyQt5.QtGui import QPixmap
        full_path = resource_path(relative_path)
        if os.path.exists(full_path):
            pix = QPixmap(full_path)
            _pixmaps_cache[relative_path] = pix if not pix.isNull() else None
        else:
            _pixmaps_cache[relative_path] = None
    return _pixmaps_cache[relative_path]


def get_station_images(station):
    """Возвращает список относительных путей ко всем изображениям станции."""
    if not station:
        return []
    imgs = station.get("images")
    if isinstance(imgs, list) and imgs:
        return [p for p in imgs if p]
    img = station.get("image")
    return [img] if img else []


def load_stations():
    """Загружает список станций из JSON с автоматическим отслеживанием изменений файла."""
    global _stations_cache, _stations_mtime
    path = resource_path(os.path.join("data", "stations.json"))
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = None
    if _stations_cache is not None and mtime == _stations_mtime:
        return _stations_cache
    with open(path, "r", encoding="utf-8") as f:
        _stations_cache = json.load(f)
    _stations_mtime = mtime
    return _stations_cache
