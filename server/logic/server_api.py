import os
import sys
import json
import random
from datetime import datetime
from flask import Flask, request, jsonify


def _setup_paths():
    if hasattr(sys, "_MEIPASS"):
        base = sys._MEIPASS
        for candidate in (os.path.join(base, "shared"), base):
            if os.path.isdir(candidate) and candidate not in sys.path:
                sys.path.insert(0, candidate)
    else:
        current = os.path.dirname(os.path.abspath(__file__))
        root = os.path.abspath(os.path.join(current, "..", ".."))
        shared = os.path.join(root, "shared")
        if current not in sys.path:
            sys.path.insert(0, current)
        if shared not in sys.path:
            sys.path.insert(0, shared)


_setup_paths()

from config import (  # noqa: E402
    API_START, API_FINISH, API_HEARTBEAT,
    API_RESULTS, API_STUDENTS, API_PING,
    API_QUIZ_INFO, API_STOP_QUIZ,
    API_REGISTER, API_CONNECTED, API_DISCONNECT,
    API_SYNC_BUNDLE, API_ADMIN_SYNC,
    STUDENT_TIMEOUT, CONNECTION_TIMEOUT,
    QUIZ_MIN_QUESTIONS, QUIZ_MAX_QUESTIONS,
    QUIZ_PERCENT, SCORE_PER_QUESTION,
    GRADE_5, GRADE_4, GRADE_3,
    PHOTO_OPTIONS_COUNT,
    PHOTO_QUESTIONS_ALL, PHOTO_QUESTIONS_RADIO, PHOTO_QUESTIONS_SATELLITE,
)
from admin_config import (  # noqa: E402
    resolve_data_dir, resolve_images_dir,
    load_settings, percent_to_grade,
    verify_password, load_admin_hash,
    compute_config_version, build_sync_payload, apply_sync_payload,
)
from database import Database  # noqa: E402

DATA_PATH = resolve_data_dir("server")
IMAGES_PATH = resolve_images_dir("server")


_stations_cache = None
_stations_cache_key = None


def invalidate_stations_cache():
    global _stations_cache, _stations_cache_key
    _stations_cache = None
    _stations_cache_key = None


def _load_stations(data_dir=None):
    global _stations_cache, _stations_cache_key
    target_dir = data_dir or DATA_PATH
    path = os.path.join(target_dir, "stations.json")
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = None
    key = (path, mtime)
    if _stations_cache is not None and _stations_cache_key == key:
        return _stations_cache
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if data_dir is None:
        _stations_cache = data
        _stations_cache_key = key
    return data


def _calculate_question_count(total, settings=None, data_dir=None):
    s = settings or load_settings(data_dir or DATA_PATH)
    calc = round(s["quiz_percent"] * total)
    count = max(s["quiz_min_questions"], min(s["quiz_max_questions"], calc))
    if count > total:
        count = total
    return count


def _calculate_grade(percent, settings=None, data_dir=None):
    s = settings or load_settings(data_dir or DATA_PATH)
    return percent_to_grade(percent, settings=s)


def _choose_station_for_quiz(topic, quiz, stations):
    if topic == "single":
        return next((s for s in stations if s["id"] == quiz.get("station_id")), None)

    if topic == "radio":
        pool = [s for s in stations if s["category"] == "radio"]
        return random.choice(pool) if pool else None

    if topic == "satellite":
        pool = [s for s in stations if s["category"] == "satellite"]
        return random.choice(pool) if pool else None

    if topic == "multi":
        ids = quiz.get("station_ids") or []
        pool = [s for s in stations if s["id"] in ids]
        if not pool:
            pool = stations
        return random.choice(pool) if pool else None

    return random.choice(stations) if stations else None


def _is_photo_topic(topic):
    return topic in ("photo_all", "photo_radio", "photo_satellite")


def _get_station_images(station):
    imgs = station.get("images")
    if isinstance(imgs, list) and imgs:
        return [p for p in imgs if p]
    img = station.get("image")
    return [img] if img else []


def _make_photo_questions(stations, count, category=None, options_count=None):
    if count <= 0:
        return []

    opt_count = options_count if options_count is not None else PHOTO_OPTIONS_COUNT

    if category:
        pool = [s for s in stations if s["category"] == category and _get_station_images(s)]
    else:
        pool = [s for s in stations if _get_station_images(s)]

    if len(pool) < 2:
        return []

    random.shuffle(pool)
    selected = pool[:min(count, len(pool))]

    result = []
    for station in selected:
        correct_name = station["name"]
        st_images = _get_station_images(station)

        same_cat = [s for s in stations
                    if s["category"] == station["category"]
                    and s["id"] != station["id"]
                    and _get_station_images(s)]

        if len(same_cat) < opt_count - 1:
            same_cat = [s for s in stations
                        if s["id"] != station["id"] and _get_station_images(s)]

        wrong_count = max(1, opt_count - 1)
        wrong_pool = random.sample(same_cat, min(wrong_count, len(same_cat)))
        wrong_names = [s["name"] for s in wrong_pool]

        options = [correct_name] + wrong_names
        random.shuffle(options)

        result.append({
            "type": "photo",
            "question": "Какая это станция?",
            "image": st_images[0],
            "images": st_images,
            "answer": correct_name,
            "options": options,
            "weight": 1.0,
        })

    return result


def create_app(data_dir=None, images_dir=None, db_path=None):
    import logging
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 256 * 1024 * 1024
    active_data_dir = data_dir or DATA_PATH
    active_images_dir = images_dir or IMAGES_PATH
    db = Database(db_path) if db_path is not None else Database()

    @app.route(API_PING, methods=["GET"])
    def ping():
        return jsonify({
            "status": "ok",
            "server": "RRS_TRAINER",
            "config_version": compute_config_version(active_data_dir),
        })

    @app.route(API_REGISTER, methods=["POST"])
    def register():
        data = request.get_json(force=True, silent=True) or {}
        fio = (data.get("fio") or "").strip()
        group_name = (data.get("group") or "").strip()
        ip = (data.get("ip") or request.remote_addr or "").strip()

        if not fio or not group_name:
            return jsonify({"status": "error",
                            "message": "ФИО и группа обязательны"}), 400

        conn_id = db.register_connection(fio, group_name, ip)
        return jsonify({"status": "ok", "connection_id": conn_id})

    @app.route(API_CONNECTED, methods=["GET"])
    def connected():
        db.cleanup_connections(CONNECTION_TIMEOUT)
        return jsonify({"students": db.get_connected_students()})

    @app.route(API_DISCONNECT, methods=["POST"])
    def disconnect():
        data = request.get_json(force=True, silent=True) or {}
        fio = (data.get("fio") or "").strip()
        group_name = (data.get("group") or "").strip()

        if not fio or not group_name:
            return jsonify({"status": "error",
                            "message": "ФИО и группа обязательны"}), 400

        db.remove_connection(fio, group_name)
        return jsonify({"status": "ok"})

    @app.route(API_QUIZ_INFO, methods=["GET"])
    def quiz_info():
        quiz = db.get_active_quiz()
        cfg_ver = compute_config_version(active_data_dir)
        if not quiz:
            return jsonify({"active": False, "config_version": cfg_ver})
        return jsonify({
            "active": True,
            "config_version": cfg_ver,
            "quiz_id": quiz["id"],
            "topic": quiz["topic"],
            "station_id": quiz["station_id"],
            "station_name": quiz["station_name"],
            "station_ids": quiz.get("station_ids", []),
            "question_count": quiz["question_count"],
        })

    @app.route(API_START, methods=["POST"])
    def start_quiz():
        data = request.get_json(force=True, silent=True) or {}
        fio = (data.get("fio") or "").strip()
        group_name = (data.get("group") or "").strip()

        if not fio or not group_name:
            return jsonify({"status": "error",
                            "message": "ФИО и группа обязательны"}), 400

        quiz = db.get_active_quiz()
        if not quiz:
            return jsonify({"status": "error",
                            "message": "Контроль не запущен"}), 400

        existing = db.find_student(quiz["id"], fio, group_name)
        if existing and existing["status"] == "finished":
            return jsonify({"status": "error",
                            "message": "Вы уже сдали"}), 409

        stations = _load_stations(None if data_dir is None else active_data_dir)
        settings = load_settings(active_data_dir)
        topic = quiz["topic"]

        # ============ ФОТО-КОНТРОЛЬ ============
        if _is_photo_topic(topic):
            if topic == "photo_radio":
                category = "radio"
                count = settings["photo_questions_radio"]
            elif topic == "photo_satellite":
                category = "satellite"
                count = settings["photo_questions_satellite"]
            else:
                category = None
                count = settings["photo_questions_all"]

            photo_specs = _make_photo_questions(
                stations,
                count,
                category,
                options_count=settings["photo_options_count"],
            )
            if not photo_specs:
                return jsonify({"status": "error",
                                "message": "Нет фото для контроля"}), 400

            total_questions = len(photo_specs)
            time_limit = total_questions * settings["score_per_question"]

            if existing and existing["status"] in ("waiting", "in_progress"):
                student_id = existing["id"]
            else:
                student_id = db.add_student(quiz["id"], fio, group_name)

            db.update_student_start(
                student_id, "photo", "Фото-контроль", total_questions
            )

            return jsonify({
                "status": "ok",
                "mode": "photo",
                "student_id": student_id,
                "quiz_id": quiz["id"],
                "station_id": "photo",
                "station_name": "Фото-контроль",
                "time_limit": time_limit,
                "question_count": total_questions,
                "specs": [],
                "photo_specs": photo_specs,
            })

        # ============ ОБЫЧНЫЙ КОНТРОЛЬ ============
        station = _choose_station_for_quiz(topic, quiz, stations)
        if not station:
            return jsonify({"status": "error",
                            "message": "Станция не найдена"}), 400

        total_specs = len(station["specs"])
        question_count = _calculate_question_count(
            total_specs, settings=settings, data_dir=active_data_dir
        )

        all_specs = list(station["specs"])
        key_specs = [s for s in all_specs if s.get("weight", 0.5) == 1.0]
        if len(key_specs) >= question_count:
            selected_specs = random.sample(key_specs, question_count)
        else:
            remaining_pool = [s for s in all_specs if s not in key_specs]
            need = min(question_count - len(key_specs), len(remaining_pool))
            selected_specs = list(key_specs) + (random.sample(remaining_pool, need) if need > 0 else [])
        random.shuffle(selected_specs)

        prepared_specs = []
        for spec in selected_specs:
            item = {
                "name": spec["name"],
                "type": spec.get("type", "text"),
                "answer": spec["answer"],
                "weight": spec.get("weight", 0.5),
            }
            if spec.get("unit"):
                item["unit"] = spec["unit"]
            if spec.get("options"):
                item["options"] = spec["options"]
            if spec.get("tolerance"):
                item["tolerance"] = spec["tolerance"]
            prepared_specs.append(item)

        time_limit = question_count * settings["score_per_question"]

        if existing and existing["status"] in ("waiting", "in_progress"):
            student_id = existing["id"]
        else:
            student_id = db.add_student(quiz["id"], fio, group_name)

        db.update_student_start(
            student_id, station["id"], station["name"], question_count
        )

        return jsonify({
            "status": "ok",
            "mode": "quiz",
            "student_id": student_id,
            "quiz_id": quiz["id"],
            "station_id": station["id"],
            "station_name": station["name"],
            "time_limit": time_limit,
            "question_count": question_count,
            "specs": prepared_specs,
            "photo_specs": [],
        })

    @app.route(API_FINISH, methods=["POST"])
    def finish_quiz():
        data = request.get_json(force=True, silent=True) or {}
        student_id = data.get("student_id")
        correct_count = int(data.get("correct_count", 0))
        score = float(data.get("score", 0))
        percent = float(data.get("percent", 0))
        duration = int(data.get("duration", 0))

        if not student_id:
            return jsonify({"status": "error",
                            "message": "student_id обязателен"}), 400

        student = db.get_student_by_id(student_id)
        if not student:
            return jsonify({"status": "error",
                            "message": "Студент не найден"}), 404

        raw_grade = data.get("grade")
        grade = None
        if raw_grade is not None:
            try:
                parsed_grade = int(raw_grade)
                if 2 <= parsed_grade <= 5:
                    grade = parsed_grade
            except (TypeError, ValueError):
                grade = None
        if grade is None:
            grade = _calculate_grade(percent, data_dir=active_data_dir)

        db.update_student_finish(
            student_id, correct_count, score, percent, grade, duration
        )
        db.save_attempt(
            student["fio"], student["group_name"],
            student["station_id"], student["station_name"],
            score, percent, correct_count,
            student["question_count"], grade, duration,
        )

        return jsonify({"status": "ok", "grade": grade})

    @app.route(API_HEARTBEAT, methods=["POST"])
    def heartbeat():
        data = request.get_json(force=True, silent=True) or {}
        student_id = data.get("student_id")
        fio = (data.get("fio") or "").strip()
        group_name = (data.get("group") or "").strip()
        ip = (data.get("ip") or request.remote_addr or "").strip()

        if fio and group_name:
            db.register_connection(fio, group_name, ip)

        if student_id:
            db.update_heartbeat(student_id)

        if not student_id and not (fio and group_name):
            return jsonify({"status": "error"}), 400

        return jsonify({"status": "ok"})

    @app.route(API_STUDENTS, methods=["GET"])
    def students():
        quiz = db.get_active_quiz()
        if not quiz:
            return jsonify({"students": [], "active": False})
        db.check_timeouts(quiz["id"], STUDENT_TIMEOUT)
        return jsonify({
            "active": True,
            "quiz": quiz,
            "students": db.get_all_students(quiz["id"]),
        })

    @app.route(API_RESULTS, methods=["GET"])
    def results():
        return jsonify({"attempts": db.get_all_attempts()})

    @app.route(API_STOP_QUIZ, methods=["POST"])
    def stop_quiz():
        quiz = db.get_active_quiz()
        if not quiz:
            return jsonify({"status": "error",
                            "message": "Нет активного контроля"}), 400
        db.stop_quiz(quiz["id"])
        return jsonify({"status": "ok"})

    @app.route(API_SYNC_BUNDLE, methods=["GET"])
    def sync_bundle():
        try:
            bundle = build_sync_payload(
                data_dir=active_data_dir,
                images_dir=active_images_dir,
                include_images=True,
            )
            return jsonify({"status": "ok", **bundle})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    @app.route(API_ADMIN_SYNC, methods=["POST"])
    def admin_sync_config():
        data = request.get_json(force=True, silent=True) or {}
        password = data.get("password") or ""
        if not verify_password(password, load_admin_hash(active_data_dir)):
            return jsonify({
                "status": "error",
                "message": "Неверный пароль администратора.",
            }), 403
        try:
            result = apply_sync_payload(
                data,
                data_dir=active_data_dir,
                images_dir=active_images_dir,
                allow_auth_update=True,
            )
            invalidate_stations_cache()
            return jsonify({"status": "ok", **result})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 400

    return app, db


if __name__ == "__main__":
    app, _ = create_app()
    print("Запуск API...")
    app.run(host="0.0.0.0", port=5000, debug=False)
