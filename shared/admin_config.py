"""
Единый менеджер конфигурации, хранения станций, параметров контроля,
PBKDF2-авторизации преподавателя, ZIP-пакетов и синхронизации по ЛВС.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import zipfile
from typing import Any

from config import (
    GRADE_3,
    GRADE_4,
    GRADE_5,
    PHOTO_OPTIONS_COUNT,
    PHOTO_QUESTIONS_ALL,
    PHOTO_QUESTIONS_RADIO,
    PHOTO_QUESTIONS_SATELLITE,
    QUIZ_MAX_QUESTIONS,
    QUIZ_MIN_QUESTIONS,
    QUIZ_PERCENT,
    SCORE_PER_QUESTION,
)

# Единственное представление стартового пароля (необратимый PBKDF2-HMAC-SHA256 хэш).
# Открытый пароль в коде и ресурсах программы не хранится.
DEFAULT_ADMIN_HASH = (
    "pbkdf2_sha256:600000:"
    "2959482ee92226d850addd98de989e66:"
    "4262d4a80aabde820e2ae23837132ca5c8293a8e8085ce027c8f51496d796914"
)
_PBKDF2_PREFIX = "pbkdf2_sha256"
_PBKDF2_ITERS = 600_000

SETTINGS_FILENAME = "settings.json"
AUTH_FILENAME = "admin_auth.json"
STATIONS_FILENAME = "stations.json"

DEFAULT_SETTINGS: dict[str, Any] = {
    "score_per_question": SCORE_PER_QUESTION,
    "grade_5": GRADE_5,
    "grade_4": GRADE_4,
    "grade_3": GRADE_3,
    "quiz_min_questions": QUIZ_MIN_QUESTIONS,
    "quiz_max_questions": QUIZ_MAX_QUESTIONS,
    "quiz_percent": QUIZ_PERCENT,
    "photo_options_count": PHOTO_OPTIONS_COUNT,
    "photo_questions_all": PHOTO_QUESTIONS_ALL,
    "photo_questions_radio": PHOTO_QUESTIONS_RADIO,
    "photo_questions_satellite": PHOTO_QUESTIONS_SATELLITE,
}

_VALID_SPEC_TYPES = ("text", "number", "range", "choice")
_VALID_CATEGORIES = ("radio", "satellite")
_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")

_TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


# ==============================================================================
# ПУТИ ХРАНЕНИЯ (_internal/ в сборке, client/data & client/images в dev)
# ==============================================================================
def get_runtime_base_dir(role: str = "client") -> str:
    """Возвращает постоянный базовый каталог ресурсов (для --onedir это _internal)."""
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        internal_dir = os.path.join(exe_dir, "_internal")
        if os.path.isdir(internal_dir):
            return internal_dir
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass and os.path.isdir(meipass):
            return meipass
        return exe_dir

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass and os.path.isdir(meipass):
        return meipass

    shared_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(shared_dir, ".."))
    return os.path.join(project_root, "client")


def resolve_data_dir(role: str = "client", custom_data_dir: str | None = None) -> str:
    """Возвращает путь к каталогу data/ (stations.json, settings.json, admin_auth.json)."""
    if custom_data_dir:
        return custom_data_dir
    return os.path.join(get_runtime_base_dir(role), "data")


def resolve_images_dir(role: str = "client", custom_images_dir: str | None = None) -> str:
    """Возвращает путь к каталогу images/."""
    if custom_images_dir:
        return custom_images_dir
    return os.path.join(get_runtime_base_dir(role), "images")


def atomic_write_bytes(target_path: str, payload: bytes) -> None:
    """Атомарно записывает бинарный файл через временный файл в той же директории."""
    parent = os.path.dirname(os.path.abspath(target_path))
    os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", dir=parent)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def atomic_write_json(target_path: str, data: Any) -> None:
    """Атомарно сохраняет JSON в UTF-8 без экранирования кириллицы."""
    raw = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    atomic_write_bytes(target_path, raw)


# ==============================================================================
# АВТОРИЗАЦИЯ ПРЕПОДАВАТЕЛЯ (Salted PBKDF2-HMAC-SHA256)
# ==============================================================================
def hash_password(password: str, iterations: int = _PBKDF2_ITERS) -> str:
    """Формирует salted PBKDF2-HMAC-SHA256 хэш в формате pbkdf2_sha256:iters:salt:hex."""
    if not password:
        raise ValueError("Пароль не может быть пустым.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{_PBKDF2_PREFIX}:{iterations}:{salt.hex()}:{dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Проверяет пароль за постоянное время относительно сохранённого PBKDF2-хэша."""
    if not password or not stored_hash:
        return False
    parts = stored_hash.strip().split(":")
    if len(parts) != 4 or parts[0] != _PBKDF2_PREFIX:
        return False
    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected_dk = bytes.fromhex(parts[3])
    except ValueError:
        return False
    actual_dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual_dk, expected_dk)


def load_admin_hash(data_dir: str | None = None) -> str:
    """Читает текущий хэш пароля администратора или возвращает встроенный по умолчанию."""
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    auth_path = os.path.join(ddir, AUTH_FILENAME)
    if os.path.exists(auth_path):
        try:
            with open(auth_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            h = (data.get("password_hash") or "").strip()
            if h.startswith(_PBKDF2_PREFIX + ":"):
                return h
        except Exception:
            pass
    return DEFAULT_ADMIN_HASH


def save_admin_hash(password_hash: str, data_dir: str | None = None) -> None:
    """Сохраняет новый PBKDF2-хэш пароля в <data_dir>/admin_auth.json."""
    parts = (password_hash or "").strip().split(":")
    if len(parts) != 4 or parts[0] != _PBKDF2_PREFIX:
        raise ValueError("Некорректный формат хэша пароля.")
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    atomic_write_json(
        os.path.join(ddir, AUTH_FILENAME),
        {"password_hash": password_hash.strip()},
    )


# ==============================================================================
# ПАРАМЕТРЫ КОНТРОЛЯ И ШКАЛА ОЦЕНОК
# ==============================================================================
def validate_settings(raw: dict[str, Any]) -> dict[str, Any]:
    """Нормализует и проверяет корректность параметров контроля и оценивания."""
    s = dict(DEFAULT_SETTINGS)
    if isinstance(raw, dict):
        for key in DEFAULT_SETTINGS:
            if key in raw and raw[key] is not None:
                s[key] = raw[key]

    s["score_per_question"] = max(5, min(600, int(s["score_per_question"])))
    s["grade_5"] = max(50, min(100, int(s["grade_5"])))
    s["grade_4"] = max(30, min(99, int(s["grade_4"])))
    s["grade_3"] = max(10, min(98, int(s["grade_3"])))

    if not (s["grade_5"] > s["grade_4"] > s["grade_3"]):
        raise ValueError("Пороги оценок должны убывать: 5 > 4 > 3.")

    s["quiz_min_questions"] = max(1, min(50, int(s["quiz_min_questions"])))
    s["quiz_max_questions"] = max(s["quiz_min_questions"], min(100, int(s["quiz_max_questions"])))
    s["quiz_percent"] = max(0.1, min(1.0, float(s["quiz_percent"])))

    s["photo_options_count"] = max(2, min(8, int(s["photo_options_count"])))
    s["photo_questions_all"] = max(1, min(50, int(s["photo_questions_all"])))
    s["photo_questions_radio"] = max(1, min(50, int(s["photo_questions_radio"])))
    s["photo_questions_satellite"] = max(1, min(50, int(s["photo_questions_satellite"])))
    return s


def load_settings(data_dir: str | None = None) -> dict[str, Any]:
    """Загружает параметры контроля из <data_dir>/settings.json с fallback на значения по умолчанию."""
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    path = os.path.join(ddir, SETTINGS_FILENAME)
    if not os.path.exists(path):
        return dict(DEFAULT_SETTINGS)
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return validate_settings(raw)
    except Exception:
        return dict(DEFAULT_SETTINGS)


def save_settings(settings_data: dict[str, Any], data_dir: str | None = None) -> dict[str, Any]:
    """Валидирует и атомарно записывает <data_dir>/settings.json."""
    clean = validate_settings(settings_data)
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    atomic_write_json(os.path.join(ddir, SETTINGS_FILENAME), clean)
    return clean


def percent_to_grade(percent: float, settings: dict[str, Any] | None = None, data_dir: str | None = None) -> int:
    """Переводит процент выполнения в 5-балльную оценку с учётом актуальных настроек."""
    s = settings if settings is not None else load_settings(data_dir=data_dir)
    if percent >= s["grade_5"]:
        return 5
    if percent >= s["grade_4"]:
        return 4
    if percent >= s["grade_3"]:
        return 3
    return 2


# ==============================================================================
# СТАНЦИИ, ТТХ И ФОТОГАЛЕРЕЯ
# ==============================================================================
def slugify_station_id(name: str, existing_ids: set[str] | None = None) -> str:
    """Генерирует безопасный уникальный ASCII ID из названия станции."""
    chars = []
    for ch in (name or "").lower().strip():
        if ch in _TRANSLIT:
            chars.append(_TRANSLIT[ch])
        elif ch.isascii() and ch.isalnum():
            chars.append(ch)
        elif ch in (" ", "-", "_", "."):
            chars.append("_")
    slug = re.sub(r"_+", "_", "".join(chars)).strip("_") or "station"
    if existing_ids is None:
        return slug
    candidate = slug
    idx = 2
    while candidate in existing_ids:
        candidate = f"{slug}_{idx}"
        idx += 1
    return candidate


def _normalize_rel_image(path: str) -> str:
    """Проверяет и нормализует относительный путь изображения к виду images/<name>."""
    p = (path or "").replace("\\", "/").strip().lstrip("/")
    if not p:
        return ""
    if ".." in p.split("/") or ":" in p:
        raise ValueError(f"Небезопасный путь к изображению: {path}")
    if not p.startswith("images/"):
        p = "images/" + os.path.basename(p)
    return p


def normalize_station(station: dict[str, Any]) -> dict[str, Any]:
    """Приводит объект станции и её список ТТХ/фотографий к строгому каноничному виду."""
    st_id = (station.get("id") or "").strip()
    name = (station.get("name") or "").strip()
    category = (station.get("category") or "radio").strip()
    purpose = (station.get("purpose") or "").strip()

    if not st_id:
        raise ValueError("Идентификатор станции (id) не может быть пустым.")
    if not name:
        raise ValueError(f"У станции «{st_id}» не указано название.")
    if category not in _VALID_CATEGORIES:
        raise ValueError(f"Некорректная категория станции «{name}»: {category}")

    raw_imgs = station.get("images")
    images: list[str] = []
    if isinstance(raw_imgs, list):
        for img in raw_imgs:
            norm = _normalize_rel_image(str(img))
            if norm and norm not in images:
                images.append(norm)
    primary = _normalize_rel_image(str(station.get("image") or ""))
    if primary and primary not in images:
        images.insert(0, primary)

    raw_specs = station.get("specs") or []
    if not raw_specs:
        raise ValueError(f"У станции «{name}» должна быть хотя бы одна характеристика (ТТХ).")

    specs = []
    seen_spec_names = set()
    for sp in raw_specs:
        sp_name = (sp.get("name") or "").strip()
        sp_type = (sp.get("type") or "text").strip()
        sp_answer = str(sp.get("answer") if sp.get("answer") is not None else "").strip()
        if not sp_name:
            raise ValueError(f"Станция «{name}»: обнаружена характеристика без названия.")
        if sp_name in seen_spec_names:
            raise ValueError(f"Станция «{name}»: повторяется характеристика «{sp_name}».")
        seen_spec_names.add(sp_name)
        if sp_type not in _VALID_SPEC_TYPES:
            raise ValueError(f"Станция «{name}», «{sp_name}»: неизвестный тип «{sp_type}».")
        if not sp_answer:
            raise ValueError(f"Станция «{name}», «{sp_name}»: эталонный ответ не может быть пустым.")

        item: dict[str, Any] = {
            "name": sp_name,
            "type": sp_type,
            "answer": sp_answer,
            "weight": float(sp.get("weight", 0.5)),
        }
        unit = (sp.get("unit") or "").strip()
        if unit:
            item["unit"] = unit

        if sp_type == "number":
            item["tolerance"] = float(sp.get("tolerance", 0) or 0)
        elif sp_type == "choice":
            opts = [str(o).strip() for o in (sp.get("options") or []) if str(o).strip()]
            if not opts:
                opts = [sp_answer]
            elif sp_answer not in opts:
                opts.insert(0, sp_answer)
            item["options"] = opts

        specs.append(item)

    result: dict[str, Any] = {
        "id": st_id,
        "name": name,
        "category": category,
        "purpose": purpose,
        "image": images[0] if images else "",
        "images": images,
        "specs": specs,
    }
    return result


def validate_stations_data(stations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Проверяет и нормализует полный каталог станций."""
    if not isinstance(stations, list) or not stations:
        raise ValueError("Список станций не может быть пустым.")
    normalized = []
    seen_ids = set()
    for st in stations:
        norm = normalize_station(st)
        if norm["id"] in seen_ids:
            raise ValueError(f"Повторяющийся ID станции: {norm['id']}")
        seen_ids.add(norm["id"])
        normalized.append(norm)
    return normalized


def load_stations_data(data_dir: str | None = None) -> list[dict[str, Any]]:
    """Загружает актуальный stations.json с диска."""
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    path = os.path.join(ddir, STATIONS_FILENAME)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_stations_data(stations: list[dict[str, Any]], data_dir: str | None = None) -> list[dict[str, Any]]:
    """Валидирует и атомарно записывает stations.json на диск."""
    clean = validate_stations_data(stations)
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    atomic_write_json(os.path.join(ddir, STATIONS_FILENAME), clean)
    return clean


def import_image_file(
    source_path: str,
    station_id: str,
    images_dir: str | None = None,
) -> str:
    """Копирует выбранное изображение в каталог images/ и возвращает относительный путь."""
    if not os.path.isfile(source_path):
        raise FileNotFoundError(f"Файл изображения не найден: {source_path}")
    ext = os.path.splitext(source_path)[1].lower()
    if ext not in _IMAGE_EXTENSIONS:
        raise ValueError(f"Неподдерживаемый формат изображения ({ext}). Допустимы: PNG, JPG, BMP, WEBP.")

    idir = resolve_images_dir(custom_images_dir=images_dir)
    os.makedirs(idir, exist_ok=True)

    safe_prefix = slugify_station_id(station_id or "station")
    base_name = f"{safe_prefix}{ext}"
    candidate = os.path.join(idir, base_name)
    if os.path.exists(candidate):
        # Если файл уже лежит в images_dir под тем же источником — переиспользуем
        if os.path.abspath(source_path) == os.path.abspath(candidate):
            return f"images/{base_name}"
        idx = 2
        while os.path.exists(os.path.join(idir, f"{safe_prefix}_{idx}{ext}")):
            idx += 1
        base_name = f"{safe_prefix}_{idx}{ext}"
        candidate = os.path.join(idir, base_name)

    shutil.copy2(source_path, candidate)
    return f"images/{base_name}"


# ==============================================================================
# ВЕРСИОНИРОВАНИЕ, ZIP-ПЕРЕНОС И СИНХРОНИЗАЦИЯ ПО ЛВС
# ==============================================================================
def compute_config_version(data_dir: str | None = None) -> str:
    """Вычисляет детерминированную версию конфигурации (SHA-256 первых 16 символов)."""
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    h = hashlib.sha256()
    stations_path = os.path.join(ddir, STATIONS_FILENAME)
    if os.path.exists(stations_path):
        with open(stations_path, "rb") as f:
            h.update(f.read())
    settings = load_settings(ddir)
    h.update(json.dumps(settings, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    return h.hexdigest()[:16]


def collect_referenced_images(stations: list[dict[str, Any]]) -> list[str]:
    """Возвращает уникальный упорядоченный список относительных путей ко всем фото станций."""
    paths: list[str] = []
    seen: set[str] = set()
    for st in stations:
        imgs = st.get("images") if isinstance(st.get("images"), list) else []
        candidates = list(imgs) + ([st["image"]] if st.get("image") else [])
        for rel in candidates:
            rel_norm = (rel or "").replace("\\", "/").strip()
            if rel_norm and rel_norm not in seen:
                seen.add(rel_norm)
                paths.append(rel_norm)
    return paths


def export_config_zip(
    zip_path: str,
    data_dir: str | None = None,
    images_dir: str | None = None,
    include_auth: bool = False,
) -> int:
    """Упаковывает stations.json, settings.json и все фото станций в переносной ZIP-архив."""
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    idir = resolve_images_dir(custom_images_dir=images_dir)
    stations = load_stations_data(ddir)
    settings = load_settings(ddir)

    count_files = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"data/{STATIONS_FILENAME}", json.dumps(stations, ensure_ascii=False, indent=2))
        count_files += 1
        zf.writestr(f"data/{SETTINGS_FILENAME}", json.dumps(settings, ensure_ascii=False, indent=2))
        count_files += 1

        if include_auth:
            auth_hash = load_admin_hash(ddir)
            zf.writestr(f"data/{AUTH_FILENAME}", json.dumps({"password_hash": auth_hash}, indent=2))
            count_files += 1

        for rel in collect_referenced_images(stations):
            fname = os.path.basename(rel)
            full_img = os.path.join(idir, fname)
            if os.path.isfile(full_img):
                zf.write(full_img, arcname=f"images/{fname}")
                count_files += 1

    return count_files


def import_config_zip(
    zip_path: str,
    data_dir: str | None = None,
    images_dir: str | None = None,
) -> dict[str, Any]:
    """Безопасно проверяет и распаковывает ZIP-конфигурацию в data/ и images/."""
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    idir = resolve_images_dir(custom_images_dir=images_dir)

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        if f"data/{STATIONS_FILENAME}" not in names:
            raise ValueError("В архиве отсутствует файл data/stations.json.")

        stations_raw = json.loads(zf.read(f"data/{STATIONS_FILENAME}").decode("utf-8"))
        stations = validate_stations_data(stations_raw)

        settings = None
        if f"data/{SETTINGS_FILENAME}" in names:
            settings_raw = json.loads(zf.read(f"data/{SETTINGS_FILENAME}").decode("utf-8"))
            settings = validate_settings(settings_raw)

        auth_hash = None
        if f"data/{AUTH_FILENAME}" in names:
            auth_raw = json.loads(zf.read(f"data/{AUTH_FILENAME}").decode("utf-8"))
            h = (auth_raw.get("password_hash") or "").strip()
            if h.startswith(_PBKDF2_PREFIX + ":") and len(h.split(":")) == 4:
                auth_hash = h

        os.makedirs(idir, exist_ok=True)
        imported_images = 0
        for member in names:
            norm = member.replace("\\", "/")
            if norm.startswith("images/") and not norm.endswith("/"):
                if ".." in norm.split("/"):
                    raise ValueError(f"Небезопасный путь в архиве: {member}")
                fname = os.path.basename(norm)
                if os.path.splitext(fname)[1].lower() in _IMAGE_EXTENSIONS:
                    atomic_write_bytes(os.path.join(idir, fname), zf.read(member))
                    imported_images += 1

    save_stations_data(stations, ddir)
    if settings is not None:
        save_settings(settings, ddir)
    if auth_hash is not None:
        save_admin_hash(auth_hash, ddir)

    return {
        "stations_count": len(stations),
        "images_count": imported_images,
        "version": compute_config_version(ddir),
    }


def build_sync_payload(
    data_dir: str | None = None,
    images_dir: str | None = None,
    include_images: bool = True,
) -> dict[str, Any]:
    """Формирует JSON-пакет синхронизации (stations, settings, base64 изображений)."""
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    idir = resolve_images_dir(custom_images_dir=images_dir)
    stations = load_stations_data(ddir)
    settings = load_settings(ddir)

    encoded_images: dict[str, str] = {}
    if include_images:
        for rel in collect_referenced_images(stations):
            fname = os.path.basename(rel)
            full_path = os.path.join(idir, fname)
            if os.path.isfile(full_path):
                with open(full_path, "rb") as f:
                    encoded_images[f"images/{fname}"] = base64.b64encode(f.read()).decode("ascii")

    return {
        "config_version": compute_config_version(ddir),
        "stations": stations,
        "settings": settings,
        "images": encoded_images,
    }


def apply_sync_payload(
    payload: dict[str, Any],
    data_dir: str | None = None,
    images_dir: str | None = None,
    allow_auth_update: bool = False,
) -> dict[str, Any]:
    """Применяет полученный пакет конфигурации (stations, settings, images) на диск."""
    ddir = resolve_data_dir(custom_data_dir=data_dir)
    idir = resolve_images_dir(custom_images_dir=images_dir)

    stations_raw = payload.get("stations")
    if not stations_raw:
        raise ValueError("Пакет синхронизации не содержит списка станций.")
    stations = validate_stations_data(stations_raw)

    settings_raw = payload.get("settings")
    settings = validate_settings(settings_raw) if settings_raw is not None else load_settings(ddir)

    images_map = payload.get("images") or {}
    os.makedirs(idir, exist_ok=True)
    saved_images = 0
    for rel_key, b64_data in images_map.items():
        norm = _normalize_rel_image(rel_key)
        if not norm:
            continue
        fname = os.path.basename(norm)
        if os.path.splitext(fname)[1].lower() not in _IMAGE_EXTENSIONS:
            continue
        raw_bytes = base64.b64decode(b64_data.encode("ascii"))
        atomic_write_bytes(os.path.join(idir, fname), raw_bytes)
        saved_images += 1

    save_stations_data(stations, ddir)
    save_settings(settings, ddir)

    new_auth_hash = (payload.get("new_auth_hash") or "").strip()
    if allow_auth_update and new_auth_hash:
        save_admin_hash(new_auth_hash, ddir)

    return {
        "stations_count": len(stations),
        "images_count": saved_images,
        "config_version": compute_config_version(ddir),
    }
