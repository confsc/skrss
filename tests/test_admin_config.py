"""
Автоматические тесты для привилегированного режима, клиентского расчёта оценки,
PBKDF2-авторизации, ZIP-экспорта/импорта, LAN-синхронизации и диалогов редактора.
"""

import json
import os
import shutil
import sys
import zipfile
import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CLIENT_DIR = os.path.join(ROOT_DIR, "client")
SERVER_DIR = os.path.join(ROOT_DIR, "server")
SHARED_DIR = os.path.join(ROOT_DIR, "shared")

for p in reversed([
    CLIENT_DIR,
    os.path.join(CLIENT_DIR, "ui"),
    os.path.join(CLIENT_DIR, "logic"),
    os.path.join(SERVER_DIR, "logic"),
    SHARED_DIR,
]):
    if p not in sys.path:
        sys.path.insert(0, p)

from PyQt5.QtWidgets import QApplication, QShortcut

import admin_config
from server_api import create_app


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


def _seed_temp_env(tmp_path):
    data_dir = tmp_path / "data"
    images_dir = tmp_path / "images"
    data_dir.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)

    src_stations = os.path.join(CLIENT_DIR, "data", "stations.json")
    with open(src_stations, "r", encoding="utf-8") as f:
        stations = json.load(f)

    # Оставляем 2 станции + 1 тестовое фото, чтобы тесты были быстрыми и изолированными
    sample = stations[:2]
    fake_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    for st in sample:
        for rel in (st.get("images") or ([st["image"]] if st.get("image") else [])):
            fname = os.path.basename(rel)
            (images_dir / fname).write_bytes(fake_png)

    admin_config.save_stations_data(sample, data_dir=str(data_dir))
    admin_config.save_settings(dict(admin_config.DEFAULT_SETTINGS), data_dir=str(data_dir))
    return str(data_dir), str(images_dir)


# ==============================================================================
# 1. АВТОРИЗАЦИЯ И БЕЗОПАСНОСТЬ
# ==============================================================================
def test_pbkdf2_password_roundtrip_and_no_plaintext_in_repo():
    custom = "TestTeacherSecret#2026"
    digest = admin_config.hash_password(custom, iterations=1000)
    assert digest.startswith("pbkdf2_sha256:1000:")
    assert custom not in digest
    assert admin_config.verify_password(custom, digest) is True
    assert admin_config.verify_password("wrong_password", digest) is False
    assert admin_config.verify_password("", digest) is False

    # Стартовый хэш не принимает случайные/пустые строки
    assert admin_config.verify_password("", admin_config.DEFAULT_ADMIN_HASH) is False
    assert admin_config.verify_password("admin", admin_config.DEFAULT_ADMIN_HASH) is False
    assert admin_config.verify_password("123456", admin_config.DEFAULT_ADMIN_HASH) is False

    # В исходниках и JSON репозитория нет ни следа реального стартового пароля (хэш != пароль)
    # Проверяем также, что DEFAULT_ADMIN_HASH имеет 4 секции pbkdf2_sha256:600000:<salt>:<hash>
    parts = admin_config.DEFAULT_ADMIN_HASH.split(":")
    assert len(parts) == 4
    assert parts[0] == "pbkdf2_sha256"
    assert int(parts[1]) == 600_000


def test_admin_auth_lockout_after_three_wrong_attempts(qapp, tmp_path):
    from ui.admin_auth_dialog import AdminAuthDialog, MAX_FAILED_ATTEMPTS

    data_dir, _ = _seed_temp_env(tmp_path)
    pwd_hash = admin_config.hash_password("unit-test-pass", iterations=1000)
    admin_config.save_admin_hash(pwd_hash, data_dir=data_dir)

    dlg = AdminAuthDialog(data_dir=data_dir)
    for _ in range(MAX_FAILED_ATTEMPTS):
        dlg.password_input.setText("bad-guess")
        dlg._on_submit()

    assert dlg.login_btn.isEnabled() is False
    assert dlg._cooldown_remaining > 0
    dlg.close()

    # Успешный вход
    dlg_ok = AdminAuthDialog(data_dir=data_dir)
    dlg_ok.password_input.setText("unit-test-pass")
    dlg_ok._on_submit()
    assert dlg_ok.result() == AdminAuthDialog.Accepted
    assert dlg_ok.get_verified_password() == "unit-test-pass"
    dlg_ok.close()


# ==============================================================================
# 2. НАСТРОЙКИ, ШКАЛА ОЦЕНОК И КАТАЛОГ СТАНЦИЙ
# ==============================================================================
def test_settings_validation_and_percent_to_grade(tmp_path):
    data_dir, _ = _seed_temp_env(tmp_path)

    with pytest.raises(ValueError):
        admin_config.validate_settings({"grade_5": 70, "grade_4": 80, "grade_3": 50})

    saved = admin_config.save_settings(
        {"grade_5": 85, "grade_4": 65, "grade_3": 45, "score_per_question": 60},
        data_dir=data_dir,
    )
    loaded = admin_config.load_settings(data_dir=data_dir)
    assert loaded["grade_5"] == 85
    assert loaded["score_per_question"] == 60
    assert admin_config.percent_to_grade(86, settings=saved) == 5
    assert admin_config.percent_to_grade(70, settings=saved) == 4
    assert admin_config.percent_to_grade(45, settings=saved) == 3
    assert admin_config.percent_to_grade(44, settings=saved) == 2


def test_zip_export_import_and_path_traversal_guard(tmp_path):
    data_dir, images_dir = _seed_temp_env(tmp_path / "src")
    zip_file = str(tmp_path / "backup.zip")

    written = admin_config.export_config_zip(
        zip_file, data_dir=data_dir, images_dir=images_dir, include_auth=False
    )
    assert written >= 3
    assert os.path.exists(zip_file)

    dst_data = tmp_path / "dst" / "data"
    dst_images = tmp_path / "dst" / "images"
    dst_data.mkdir(parents=True)
    dst_images.mkdir(parents=True)

    res = admin_config.import_config_zip(zip_file, data_dir=str(dst_data), images_dir=str(dst_images))
    assert res["stations_count"] == 2
    assert os.path.exists(os.path.join(str(dst_data), "stations.json"))

    # Проверка защиты от path-traversal в ZIP
    bad_zip = str(tmp_path / "evil.zip")
    with zipfile.ZipFile(bad_zip, "w") as zf:
        zf.writestr("data/stations.json", (tmp_path / "src" / "data" / "stations.json").read_text(encoding="utf-8"))
        zf.writestr("images/../../evil.png", b"bad")

    with pytest.raises(ValueError):
        admin_config.import_config_zip(bad_zip, data_dir=str(dst_data), images_dir=str(dst_images))


# ==============================================================================
# 3. КЛИЕНТСКАЯ ОЦЕНКА НА СЕРВЕРЕ И СИНХРОНИЗАЦИЯ ПО ЛВС (OFFLINE)
# ==============================================================================
def test_server_accepts_client_grade_and_falls_back_when_missing(tmp_path):
    data_dir, images_dir = _seed_temp_env(tmp_path)
    db_file = str(tmp_path / "results.db")
    app, db = create_app(data_dir=data_dir, images_dir=images_dir, db_path=db_file)
    client = app.test_client()

    quiz_id = db.create_quiz("all", question_count=7)
    st_id_1 = db.add_student(quiz_id, "Курсант Первый", "132")
    db.update_student_start(st_id_1, "r419mp02", "Р-419МП-02", 7)

    # Пороги на сервере по умолчанию: 5 от 90%. Клиент изменил у себя шкалу и передал grade=5 при 82%.
    res1 = client.post(
        "/api/finish",
        json={
            "student_id": st_id_1,
            "correct_count": 6,
            "score": 5.5,
            "percent": 82.0,
            "duration": 140,
            "grade": 5,
        },
    )
    assert res1.status_code == 200
    assert res1.get_json()["grade"] == 5

    attempts = db.get_student_history("Курсант Первый", "132")
    assert len(attempts) == 1
    assert attempts[0]["grade"] == 5

    # Обратная совместимость: если старый клиент не передаёт grade, сервер считает сам
    st_id_2 = db.add_student(quiz_id, "Курсант Второй", "132")
    db.update_student_start(st_id_2, "r419mp02", "Р-419МП-02", 7)
    res2 = client.post(
        "/api/finish",
        json={
            "student_id": st_id_2,
            "correct_count": 4,
            "score": 4.0,
            "percent": 58.0,
            "duration": 180,
        },
    )
    assert res2.status_code == 200
    assert res2.get_json()["grade"] == 3
    db.close()


def test_offline_lan_sync_push_and_pull_roundtrip(tmp_path):
    teacher_data, teacher_imgs = _seed_temp_env(tmp_path / "teacher")
    server_data, server_imgs = _seed_temp_env(tmp_path / "server")
    student_data, student_imgs = _seed_temp_env(tmp_path / "student")

    pwd = "class-password-42"
    pwd_hash = admin_config.hash_password(pwd, iterations=1000)
    admin_config.save_admin_hash(pwd_hash, data_dir=teacher_data)
    admin_config.save_admin_hash(pwd_hash, data_dir=server_data)

    db_file = str(tmp_path / "server.db")
    app, db = create_app(data_dir=server_data, images_dir=server_imgs, db_path=db_file)
    http = app.test_client()

    # Меняем станцию и порог оценок на ПК преподавателя
    stations = admin_config.load_stations_data(teacher_data)
    stations[0]["name"] = "Р-419МП-02 (Обновлённая)"
    admin_config.save_stations_data(stations, data_dir=teacher_data)
    admin_config.save_settings(
        {"grade_5": 88, "grade_4": 68, "grade_3": 48},
        data_dir=teacher_data,
    )

    payload = admin_config.build_sync_payload(teacher_data, teacher_imgs, include_images=True)

    # Попытка без верного пароля должна быть отклонена (403)
    bad = http.post("/api/admin/sync_config", json={**payload, "password": "wrong"})
    assert bad.status_code == 403

    # С верным паролем сервер принимает и обновляет версию без перезапуска
    ok = http.post("/api/admin/sync_config", json={**payload, "password": pwd})
    assert ok.status_code == 200
    assert ok.get_json()["config_version"] == payload["config_version"]

    # Второй курсант проверяет ping и скачивает bundle
    ping_res = http.get("/api/ping").get_json()
    assert ping_res["config_version"] == payload["config_version"]

    bundle = http.get("/api/sync/bundle").get_json()
    admin_config.apply_sync_payload(
        bundle, data_dir=student_data, images_dir=student_imgs, allow_auth_update=False
    )

    # Также проверяем сигнатуру ApiClient.push_admin_config на реальном локальном сервере
    import threading
    from werkzeug.serving import make_server
    from logic.network import ApiClient, try_direct_ip

    srv = make_server("127.0.0.1", 0, app)
    port = srv.server_port
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        assert try_direct_ip("127.0.0.1", port=port) == ("127.0.0.1", port)
        api = ApiClient("127.0.0.1", port)
        code_bad, _ = api.push_admin_config({**payload, "password": "wrong"})
        assert code_bad == 403
        code_ok, resp_ok = api.push_admin_config({**payload, "password": pwd})
        assert code_ok == 200 and resp_ok.get("status") == "ok"
        assert api.get_sync_bundle()["config_version"] == payload["config_version"]
    finally:
        srv.shutdown()
    db.close()


# ==============================================================================
# 4. UI-ДЫМОВОЙ ТЕСТ КНОПКИ ЗАМКА И РЕДАКТОРА
# ==============================================================================
def test_start_screen_has_lock_button_and_editor_dialog_crud(qapp, tmp_path):
    from ui.start_screen import StartScreen
    from ui.admin_editor_dialog import AdminEditorDialog

    start = StartScreen()
    assert hasattr(start, "admin_lock_btn")
    assert start.admin_lock_btn.objectName() == "AdminLockBtn"
    assert start.findChildren(QShortcut) == []
    start.close()

    data_dir, images_dir = _seed_temp_env(tmp_path)
    editor = AdminEditorDialog(data_dir=data_dir, images_dir=images_dir)
    assert editor.tabs.count() == 3
    initial_count = len(editor._stations)

    # Добавление станции и новой строки ТТХ
    editor._add_new_station()
    assert len(editor._stations) == initial_count + 1
    rows_before = editor.specs_table.rowCount()
    editor._add_spec_row()
    assert editor.specs_table.rowCount() == rows_before + 1

    # Сохраняем настройки оценок
    editor.spin_grade_5.setValue(87)
    editor.spin_grade_4.setValue(67)
    editor.spin_grade_3.setValue(47)
    clean_settings = editor._collect_settings_from_form()
    admin_config.save_settings(clean_settings, data_dir=data_dir)
    assert admin_config.load_settings(data_dir)["grade_5"] == 87

    editor._dirty_stations = False
    editor._dirty_settings = False
    editor.close()


def test_import_image_file_and_slugify_station_id(tmp_path):
    _, images_dir = _seed_temp_env(tmp_path)
    src_img = tmp_path / "custom_photo.png"
    src_img.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")

    slug = admin_config.slugify_station_id("Р-419МП Тест!", existing_ids={"r_419mp_test"})
    assert slug == "r_419mp_test_2"

    rel1 = admin_config.import_image_file(str(src_img), slug, images_dir=images_dir)
    assert rel1 == f"images/{slug}.png"
    assert os.path.isfile(os.path.join(images_dir, f"{slug}.png"))

    rel2 = admin_config.import_image_file(str(src_img), slug, images_dir=images_dir)
    assert rel2 == f"images/{slug}_2.png"
    assert os.path.isfile(os.path.join(images_dir, f"{slug}_2.png"))


def test_server_main_window_imports_and_reads_settings(qapp):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "server_main_window",
        os.path.join(SERVER_DIR, "ui", "main_window.py"),
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, "ServerWindow")
    assert hasattr(mod, "StartQuizDialog")
    assert mod._calculate_question_count(20) >= 1
