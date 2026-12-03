from BaseHTTPServer import HTTPServer, BaseHTTPRequestHandler
from SocketServer import ThreadingMixIn

from Utils.logSupport import log
from Utils import xsdValidator

DEFAULT_CONTENT_TYPE = "text/xml"


class Dispatcher(object):

    @staticmethod
    def _service_of(route):
        parts = route.split("/")
        return parts[1] if len(parts) > 1 else ""

    def __init__(self):
        self._routes = {}

    def register(self, method, path, handler, quiet=False):
        """quiet=True logs successful requests at DEBUG (e.g. periodic notifications we receive)."""
        self._routes[(method, path)] = (handler, quiet)

    def dispatch(self, method, path, body):
        route = path.split("?", 1)[0]
        handler, quiet = self._routes.get((method, route), (None, False))
        if handler is None:
            log.info("{} --> {} {} -> 404".format(self.__class__.__name__, method, route))
            return (404, "text/plain", "Not Found")
        try:
            payload = handler(body)
            xsdValidator.validate(payload, self._service_of(route))
            success = log.debug if quiet else log.info
            success("{} --> {} {} -> 200".format(self.__class__.__name__, method, route))
            return (200, DEFAULT_CONTENT_TYPE, payload)
        except Exception as error:
            log.error("{} --> {} {} failed: {}".format(self.__class__.__name__, method, route, error))
            return (500, "text/plain", "Internal Server Error")


class _ThreadingHttpServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _make_request_handler(dispatcher):

    class _RequestHandler(BaseHTTPRequestHandler):

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def _handle(self, method):
            status, content_type, payload = dispatcher.dispatch(method, self.path, self._read_body())
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _read_body(self):
            length = int(self.headers.getheader("Content-Length") or 0)
            if length > 0:
                return self.rfile.read(length)
            return ""

        def log_message(self, fmt, *args):
            pass

    return _RequestHandler


class IbisHttpServer(object):

    def __init__(self, host, port, dispatcher):
        self._host = host
        self._port = port
        self._dispatcher = dispatcher
        self._server = None

    def handle_request(self):
        if self._server is None:
            self._server = _ThreadingHttpServer((self._host, self._port), _make_request_handler(self._dispatcher))
            log.info("{} --> listening on {}:{}".format(self.__class__.__name__, self._host, self._port))
        self._server.handle_request()

    def stop(self):
        if self._server is not None:
            self._server.server_close()
