"""
Сетевой модуль клиента.
"""
import socket
import time
import os
import sys
import requests


BROADCAST_PORT = 5001
CLIENT_SEARCH_TIMEOUT = 3
BROADCAST_MAGIC = "RRS_TRAINER_SERVER"

API_PING = "/api/ping"
API_QUIZ_INFO = "/api/quiz_info"
API_START = "/api/start"
API_FINISH = "/api/finish"
API_HEARTBEAT = "/api/heartbeat"
API_REGISTER = "/api/register"
API_DISCONNECT = "/api/disconnect"
API_SYNC_BUNDLE = "/api/sync/bundle"
API_ADMIN_SYNC = "/api/admin/sync_config"

SERVER_PORT = 5000

NO_PROXY = {"http": None, "https": None}


class ServerFinder:

    def __init__(self):
        self.found_ip = None
        self.found_port = None

    def find(self, timeout=None):
        if timeout is None:
            timeout = CLIENT_SEARCH_TIMEOUT

        self.found_ip = None
        self.found_port = None

        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind(("", BROADCAST_PORT))
            sock.settimeout(timeout)

            start = time.time()
            while time.time() - start < timeout:
                try:
                    data, addr = sock.recvfrom(1024)
                except socket.timeout:
                    break

                try:
                    message = data.decode("utf-8")
                except Exception:
                    continue

                if message.startswith(BROADCAST_MAGIC + ":"):
                    parts = message.split(":")
                    if len(parts) >= 3:
                        ip = parts[1]
                        port = int(parts[2])
                        self.found_ip = ip
                        self.found_port = port
                        return True
        except Exception as e:
            print(f"[Finder] Ошибка: {e}")
        finally:
            if sock:
                try:
                    sock.close()
                except Exception:
                    pass

        return False


def try_direct_ip(ip, port=None):
    if port is None:
        port = SERVER_PORT

    ip = (ip or "").strip()
    if not ip:
        return None

    ip = ip.replace("http://", "").replace("https://", "").strip("/")
    if ":" in ip:
        try:
            ip, p = ip.split(":", 1)
            port = int(p)
        except Exception:
            pass

    api = ApiClient(ip, port)
    if api.ping():
        return (ip, port)
    return None


class ApiClient:

    def __init__(self, ip, port):
        self.base_url = f"http://{ip}:{port}"
        self.timeout = 10
        self.proxies = NO_PROXY
        self.session = requests.Session()
        self.session.proxies.update(NO_PROXY)
        self.session.trust_env = False

    def ping(self):
        try:
            r = self.session.get(
                self.base_url + API_PING,
                timeout=self.timeout,
            )
            return r.json().get("status") == "ok"
        except Exception as e:
            print(f"[API] ping: {e}")
            return False

    def quiz_info(self):
        try:
            r = self.session.get(
                self.base_url + API_QUIZ_INFO,
                timeout=self.timeout,
            )
            return r.json()
        except Exception as e:
            print(f"[API] quiz_info: {e}")
            return {"active": False}

    def register(self, fio, group_name):
        try:
            r = self.session.post(
                self.base_url + API_REGISTER,
                json={"fio": fio, "group": group_name},
                timeout=self.timeout,
            )
            return r.status_code == 200
        except Exception as e:
            print(f"[API] register: {e}")
            return False

    def disconnect(self, fio, group_name):
        try:
            self.session.post(
                self.base_url + API_DISCONNECT,
                json={"fio": fio, "group": group_name},
                timeout=self.timeout,
            )
        except Exception:
            pass

    def start_quiz(self, fio, group_name):
        try:
            r = self.session.post(
                self.base_url + API_START,
                json={"fio": fio, "group": group_name},
                timeout=self.timeout,
            )
            return r.status_code, r.json()
        except Exception as e:
            print(f"[API] start_quiz: {e}")
            return 0, {"status": "error", "message": str(e)}

    def finish_quiz(self, student_id, correct_count, score, percent, duration, grade=None):
        try:
            payload = {
                "student_id": student_id,
                "correct_count": correct_count,
                "score": score,
                "percent": percent,
                "duration": duration,
            }
            if grade is not None:
                payload["grade"] = int(grade)
            r = self.session.post(
                self.base_url + API_FINISH,
                json=payload,
                timeout=self.timeout,
            )
            return r.status_code == 200
        except Exception as e:
            print(f"[API] finish_quiz: {e}")
            return False

    def get_sync_bundle(self, timeout=30):
        """Скачивает полный пакет конфигурации (stations, settings, фото) с сервера."""
        try:
            r = self.session.get(
                self.base_url + API_SYNC_BUNDLE,
                timeout=timeout,
            )
            if r.status_code == 200:
                return r.json()
            return None
        except Exception as e:
            print(f"[API] get_sync_bundle: {e}")
            return None

    def push_admin_config(self, payload, timeout=30):
        """Отправляет обновлённую конфигурацию, фото и настройки на сервер преподавателя."""
        try:
            r = self.session.post(
                self.base_url + API_ADMIN_SYNC,
                json=payload,
                timeout=timeout,
            )
            try:
                data = r.json()
            except Exception:
                data = {"status": "error", "message": r.text}
            return r.status_code, data
        except Exception as e:
            print(f"[API] push_admin_config: {e}")
            return 0, {"status": "error", "message": str(e)}

    def heartbeat(self, student_id=None, fio=None, group_name=None):
        try:
            payload = {}
            if student_id:
                payload["student_id"] = student_id
            if fio:
                payload["fio"] = fio
            if group_name:
                payload["group"] = group_name

            self.session.post(
                self.base_url + API_HEARTBEAT,
                json=payload,
                timeout=self.timeout,
            )
        except Exception:
            pass


if __name__ == "__main__":
    print("Поиск сервера...")
    f = ServerFinder()
    if f.find():
        print(f"Сервер найден: {f.found_ip}:{f.found_port}")
        api = ApiClient(f.found_ip, f.found_port)
        print(f"Ping: {api.ping()}")
    else:
        print("Сервер не найден.")
