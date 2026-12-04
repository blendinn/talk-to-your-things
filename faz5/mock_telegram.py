"""Faz 5 -- Telegram Bot API'yi taklit eden küçük sunucu (yalnızca test için; gerçek Telegram'a hiçbir şey gitmez).

Sohbet kimliğine göre davranır:
  FAIL -> 400 {"ok":false,"description":"Bad Request: chat not found"}
  RATE -> 429 {"ok":false,...,"parameters":{"retry_after":7}}
  SLOW -> 3 sn bekler, sonra başarılı döner (zaman aşımı sınamak için)
  diğer -> 200 {"ok":true,"result":{"message_id":N}}
Gelen her istek self.log listesine {path, body} olarak eklenir.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class MockTelegram:
    def __init__(self, port=8099, host="127.0.0.1"):
        self.log = []
        self._lock = threading.Lock()
        self._next_id = 1000
        mock = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):   # sessiz
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                try:
                    body = json.loads(raw.decode("utf-8"))
                except ValueError:
                    body = {"_raw": raw.decode("utf-8", "replace")}
                with mock._lock:
                    mock.log.append({"t": time.time(), "path": self.path, "body": body})
                    mock._next_id += 1
                    mid = mock._next_id
                chat = str(body.get("chat_id", ""))
                status, payload = 200, {"ok": True, "result": {"message_id": mid}}
                if chat == "FAIL":
                    status, payload = 400, {"ok": False, "error_code": 400, "description": "Bad Request: chat not found"}
                elif chat == "RATE":
                    status, payload = 429, {"ok": False, "error_code": 429, "description": "Too Many Requests: retry after 7",
                                            "parameters": {"retry_after": 7}}
                elif chat == "SLOW":
                    time.sleep(3)
                data = json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except OSError:
                    pass

        self.server = ThreadingHTTPServer((host, port), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def messages(self, chat=None):
        with self._lock:
            out = [m for m in self.log if chat is None or str(m["body"].get("chat_id")) == chat]
        return out


if __name__ == "__main__":
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8099
    srv = MockTelegram(port).start()
    print(f"sahte Telegram dinliyor: http://127.0.0.1:{port}  (Ctrl+C ile durdurun)")
    seen = 0
    try:
        while True:
            time.sleep(0.5)
            msgs = srv.messages()
            for m in msgs[seen:]:
                print(json.dumps(m["body"], ensure_ascii=False))
            seen = len(msgs)
    except KeyboardInterrupt:
        srv.stop()
