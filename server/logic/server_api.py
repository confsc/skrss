import os
import sys
import json
import random
from datetime import datetime
from flask import Flask, request, jsonify


def _setup_paths():
    if hasattr(sys, "_MEIPASS"):
        base = sys._MEIPASS
        if base not in sys.path:
            sys.path.insert(0, base)
        data_path = os.path.join(base, "data")
        shared = base
    else:
        current = os.path.dirname(os.path.abspath(__file__))
        root = os.path.abspath(os.path.join(current, "..", ".."))
        shared = os.path.join(root, "shared")
        data_path = os.path.join(root, "client", "data")
        if current not in sys.path:
            sys.path.insert(0, current)
        if shared not in sys.path:
            sys.path.insert(0, shared)

    return data_path


DATA_PATH = _setup_paths()

from config import (  # noqa: E402
    API_START, API_FINISH, API_HEARTBEAT,
    API_RESULTS, API_STUDENTS, API_PING,
    API_QUIZ_INFO, API_STOP_QUIZ,
    API_REGISTER, API_CONNECTED, API_DISCONNECT,
    STUDENT_TIMEOUT, CONNECTION_TIMEOUT,
    QUIZ_MIN_QUESTIONS, QUIZ_MAX_QUESTIONS,
    QUIZ_PERCENT, SCORE_PER_QUESTION,
    GRADE_5, GRADE_4, GRADE_3,
    PHOTO_OPTIONS_COUNT,
    PHOTO_QUESTIONS_ALL, PHOTO_QUESTIONS_RADIO, PHOTO_QUESTIONS_SATELLITE,
)
from database import Database  # noqa: E402


_stations_cache = None


def _load_stations():
    global _stations_cache
    if _stations_cache is not None:
        return _stations_cache
    path = os.path.join(DATA_PATH, "stations.json")
    with open(path, "r", encoding="utf-8") as f:
        _stations_cache = json.load(f)
    return _stations_cache


def _calculate_question_count(total):
    calc = round(QUIZ_PERCENT * total)
    count = max(QUIZ_MIN_QUESTIONS, min(QUIZ_MAX_QUESTIONS, calc))
    if count > total:
        count = total
    return count


def _calculate_grade(percent):
    if percent >= GRADE_5:
        return 5
    if percent >= GRADE_4:
        return 4
    if percent >= GRADE_3:
        return 3
    return 2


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


def _make_photo_questions(stations, count, category=None):
    if count <= 0:
        return []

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

        if len(same_cat) < PHOTO_OPTIONS_COUNT - 1:
            same_cat = [s for s in stations
                        if s["id"] != station["id"] and _get_station_images(s)]

        wrong_count = PHOTO_OPTIONS_COUNT - 1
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


def create_app():
    import logging
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    app = Flask(__name__)
    db = Database()

    @app.route(API_PING, methods=["GET"])
    def ping():
        return jsonify({"status": "ok", "server": "RRS_TRAINER"})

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
        if not quiz:
            return jsonify({"active": False})
        return jsonify({
            "active": True,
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

        stations = _load_stations()
        topic = quiz["topic"]

        # ============ ФОТО-КОНТРОЛЬ ============
        if _is_photo_topic(topic):
            if topic == "photo_radio":
                category = "radio"
                count = PHOTO_QUESTIONS_RADIO
            elif topic == "photo_satellite":
                category = "satellite"
                count = PHOTO_QUESTIONS_SATELLITE
            else:
                category = None
                count = PHOTO_QUESTIONS_ALL

            photo_specs = _make_photo_questions(stations, count, category)
            if not photo_specs:
                return jsonify({"status": "error",
                                "message": "Нет фото для контроля"}), 400

            total_questions = len(photo_specs)
            time_limit = total_questions * SCORE_PER_QUESTION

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
        question_count = _calculate_question_count(total_specs)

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

        time_limit = question_count * SCORE_PER_QUESTION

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

        grade = _calculate_grade(percent)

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

    return app, db


if __name__ == "__main__":
    app, _ = create_app()
    print("Запуск API...")
    app.run(host="0.0.0.0", port=5000, debug=False)
