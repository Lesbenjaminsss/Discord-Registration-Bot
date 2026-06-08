# dashboard_api.py
# Embedded HTTP API for Discord Bot Control Panel

import os
import sys
import time
import json
import collections
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

start_time = time.time()
log_buffer = collections.deque(maxlen=200)

# Try to import psutil for real metrics, fallback to estimate if not installed
try:
    import psutil
    _process = psutil.Process(os.getpid())
    def get_metrics():
        try:
            cpu = _process.cpu_percent(interval=0.1)
            ram = _process.memory_info().rss / 1024 / 1024  # MB
        except Exception:
            cpu = 0
            ram = 0
        return {
            "status": "online",
            "uptime": int(time.time() - start_time),
            "cpu": round(cpu, 1),
            "ram": round(ram, 1)
        }
except ImportError:
    def get_metrics():
        return {
            "status": "online",
            "uptime": int(time.time() - start_time),
            "cpu": 0,
            "ram": 0
        }


# Stream redirector to capture print statements and console output
class LogRedirector:
    def __init__(self, original_stream, level):
        self.original_stream = original_stream
        self.level = level

    def write(self, text):
        self.original_stream.write(text)
        if text.strip():
            t_str = time.strftime('%H:%M:%S')
            log_buffer.append({
                "timestamp": t_str,
                "level": self.level,
                "message": text.strip()
            })

    def flush(self):
        self.original_stream.flush()

# Redirect stdout and stderr
sys.stdout = LogRedirector(sys.stdout, 'info')
sys.stderr = LogRedirector(sys.stderr, 'error')


def restart_bot():
    print("System: Restarting process in 1 second...")
    time.sleep(1)
    os.execv(sys.executable, [sys.executable] + sys.argv)


class DashboardHTTPHandler(BaseHTTPRequestHandler):

    def _send_cors_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')

    def _send_json(self, data, status_code=200):
        body = json.dumps(data).encode('utf-8')
        self.send_response(status_code)
        self._send_cors_headers()
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path == '/ping':
            self._send_json({"pong": True, "time": int(time.time())})

        elif self.path == '/status':
            self._send_json(get_metrics())

        elif self.path == '/logs':
            self._send_json(list(log_buffer))

        elif self.path == '/restart':
            self._send_json({"status": "restarting"})
            threading.Thread(target=restart_bot).start()

        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path == '/restart':
            self._send_json({"status": "restarting"})
            threading.Thread(target=restart_bot).start()
        elif self.path == '/form-submit':
            try:
                content_length = int(self.headers['Content-Length'])
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                if _form_submit_callback is not None:
                    _form_submit_callback(data)
                self._send_json({"success": True})
            except Exception as e:
                self._send_json({"error": str(e)}, 400)
        else:
            self._send_json({"error": "not found"}, 404)

    # Suppress default access logs to prevent infinite recursion
    def log_message(self, format, *args):
        pass


_form_submit_callback = None


def register_form_submit_callback(callback):
    global _form_submit_callback
    _form_submit_callback = callback


def start_api_server(port=8888):
    server = HTTPServer(('0.0.0.0', port), DashboardHTTPHandler)
    server_thread = threading.Thread(target=server.serve_forever)
    server_thread.daemon = True
    server_thread.start()
    print(f"Dashboard API sunucusu baslatildi: http://0.0.0.0:{port}")
