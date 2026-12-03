"""Web server of the configuration page, on its own port (config_web.port, 8081 by default)."""
import os
import socket
import subprocess
import threading
import time
from BaseHTTPServer import HTTPServer, BaseHTTPRequestHandler
from SocketServer import ThreadingMixIn

from Utils.classTask import Task
from Utils.logSupport import log
from WebConfig.configSchema import DEFAULT_WEB_PORT

SERVICE_NAME = "transitIBISInterface.service"
RESTART_DELAY_SECS = 1
BIND_RETRY_SECS = 30


def restart_service(delay_secs=RESTART_DELAY_SECS):
    """Restarts the service a moment later, so the page gets its answer first."""
    def _restart():
        time.sleep(delay_secs)
        log.info("ConfigWeb --> restarting {}".format(SERVICE_NAME))
        try:
            subprocess.Popen(["systemctl", "restart", SERVICE_NAME])
        except OSError as error:
            # Without systemctl, leave and let systemd (Restart=always) start the service again.
            log.error("ConfigWeb --> systemctl failed ({}), exiting to be restarted".format(error))
            os._exit(1)
    worker = threading.Thread(target=_restart, name="ConfigWebRestart")
    worker.daemon = True
    worker.start()


class _ThreadingHttpServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_request_handler(app):

    class _RequestHandler(BaseHTTPRequestHandler):

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def _handle(self, method):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length > 0 else b""
            status, content_type, payload, headers = app.handle(
                method, self.path, self.headers, body, client=self.client_address[0])
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, fmt, *args):
            pass

    return _RequestHandler


class ConfigWebTask(Task):

    def __init__(self, app, port=DEFAULT_WEB_PORT, host=""):
        Task.__init__(self, name="ConfigWeb", time_sleep=0)
        self._app = app
        self._host = host
        self._port = port
        self._server = None

    def execute(self):
        if self._server is None:
            try:
                self._server = _ThreadingHttpServer((self._host, self._port), make_request_handler(self._app))
            except socket.error as error:
                log.error("{} --> cannot open port {}: {}. Retrying in {} s".format(
                    self.__class__.__name__, self._port, error, BIND_RETRY_SECS))
                time.sleep(BIND_RETRY_SECS)
                return
            log.info("{} --> configuration page on port {}".format(self.__class__.__name__, self._port))
        self._server.handle_request()
