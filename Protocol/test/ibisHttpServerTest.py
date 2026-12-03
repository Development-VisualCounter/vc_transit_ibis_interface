import unittest
from cStringIO import StringIO
from mock import patch, MagicMock

from Protocol.publish.ibisHttpServer import Dispatcher, IbisHttpServer, _make_request_handler


class TestDispatcherMethods(unittest.TestCase):
    print "TestDispatcherMethods" #NOSONAR

    def test_dispatch_known_get(self):
        print "test_dispatch_known_get" #NOSONAR
        dispatcher = Dispatcher()
        dispatcher.register("GET", "/PassengerCountingService/GetAllData", lambda body: "OK")
        self.assertEqual(
            dispatcher.dispatch("GET", "/PassengerCountingService/GetAllData", ""),
            (200, "text/xml", "OK"))

    def test_dispatch_strips_query_string(self):
        print "test_dispatch_strips_query_string" #NOSONAR
        dispatcher = Dispatcher()
        dispatcher.register("GET", "/X", lambda body: "OK")
        status, _, payload = dispatcher.dispatch("GET", "/X?foo=1", "")
        self.assertEqual((status, payload), (200, "OK"))

    def test_dispatch_unknown_returns_404(self):
        print "test_dispatch_unknown_returns_404" #NOSONAR
        dispatcher = Dispatcher()
        status, _, _ = dispatcher.dispatch("GET", "/nope", "")
        self.assertEqual(status, 404)

    def test_dispatch_post_passes_body_to_handler(self):
        print "test_dispatch_post_passes_body_to_handler" #NOSONAR
        captured = {}

        def handler(body):
            captured["body"] = body
            return "ack"

        dispatcher = Dispatcher()
        dispatcher.register("POST", "/Start", handler)
        dispatcher.dispatch("POST", "/Start", "payload")
        self.assertEqual(captured["body"], "payload")

    def test_dispatch_handler_error_returns_500(self):
        print "test_dispatch_handler_error_returns_500" #NOSONAR
        dispatcher = Dispatcher()

        def boom(body):
            raise ValueError("kaboom")

        dispatcher.register("GET", "/boom", boom)
        status, _, _ = dispatcher.dispatch("GET", "/boom", "")
        self.assertEqual(status, 500)

    def test_method_distinguishes_routes(self):
        print "test_method_distinguishes_routes" #NOSONAR
        dispatcher = Dispatcher()
        dispatcher.register("GET", "/X", lambda body: "get")
        dispatcher.register("POST", "/X", lambda body: "post")
        self.assertEqual(dispatcher.dispatch("GET", "/X", "")[2], "get")
        self.assertEqual(dispatcher.dispatch("POST", "/X", "")[2], "post")

    def test_success_logged_at_info_by_default(self):
        print "test_success_logged_at_info_by_default" #NOSONAR
        dispatcher = Dispatcher()
        dispatcher.register("POST", "/X", lambda body: "ok")
        with patch("Protocol.publish.ibisHttpServer.log") as log:
            dispatcher.dispatch("POST", "/X", "")
        log.info.assert_called_once_with("Dispatcher --> POST /X -> 200")
        self.assertFalse(log.debug.called)

    def test_quiet_route_logs_success_at_debug(self):
        print "test_quiet_route_logs_success_at_debug" #NOSONAR
        dispatcher = Dispatcher()
        dispatcher.register("POST", "/X", lambda body: "ok", quiet=True)
        with patch("Protocol.publish.ibisHttpServer.log") as log:
            dispatcher.dispatch("POST", "/X", "")
        log.debug.assert_called_once_with("Dispatcher --> POST /X -> 200")
        self.assertFalse(log.info.called)

    def test_quiet_route_still_logs_errors(self):
        print "test_quiet_route_still_logs_errors" #NOSONAR
        dispatcher = Dispatcher()

        def boom(body):
            raise ValueError("kaboom")

        dispatcher.register("POST", "/X", boom, quiet=True)
        with patch("Protocol.publish.ibisHttpServer.log") as log:
            status, _, _ = dispatcher.dispatch("POST", "/X", "")
        self.assertEqual(status, 500)
        self.assertTrue(log.error.called)


class _FakeHeaders(object):
    def __init__(self, content_length=None):
        self._content_length = content_length

    def getheader(self, name):
        return self._content_length


def _build_handler(dispatcher, path, body=None):
    base_cls = _make_request_handler(dispatcher)

    class _UninitializedHandler(base_cls):
        def __init__(self):
            pass

    handler = _UninitializedHandler()
    handler.path = path
    handler.rfile = StringIO(body or "")
    handler.wfile = StringIO()
    handler.headers = _FakeHeaders(str(len(body)) if body else None)
    handler.send_response = MagicMock()
    handler.send_header = MagicMock()
    handler.end_headers = MagicMock()
    return handler


class TestRequestHandler(unittest.TestCase):
    print "TestRequestHandler" #NOSONAR

    def test_do_get_writes_payload(self):
        print "test_do_get_writes_payload" #NOSONAR
        dispatcher = Dispatcher()
        dispatcher.register("GET", "/X", lambda body: "PAYLOAD")
        handler = _build_handler(dispatcher, "/X")
        handler.do_GET()
        handler.send_response.assert_called_once_with(200)
        self.assertIn("PAYLOAD", handler.wfile.getvalue())

    def test_do_post_reads_body(self):
        print "test_do_post_reads_body" #NOSONAR
        captured = {}

        def echo(body):
            captured["body"] = body
            return "ack"

        dispatcher = Dispatcher()
        dispatcher.register("POST", "/Start", echo)
        handler = _build_handler(dispatcher, "/Start", body="hello")
        handler.do_POST()
        self.assertEqual(captured["body"], "hello")

    def test_unknown_route_sends_404(self):
        print "test_unknown_route_sends_404" #NOSONAR
        handler = _build_handler(Dispatcher(), "/nope")
        handler.do_GET()
        handler.send_response.assert_called_once_with(404)

    def test_log_message_is_silenced(self):
        print "test_log_message_is_silenced" #NOSONAR
        handler = _build_handler(Dispatcher(), "/X")
        self.assertIsNone(handler.log_message("ignored %s", "arg"))


class TestIbisHttpServer(unittest.TestCase):
    print "TestIbisHttpServer" #NOSONAR

    @patch("Protocol.publish.ibisHttpServer._ThreadingHttpServer")
    def test_handle_request_binds_once(self, server_cls):
        print "test_handle_request_binds_once" #NOSONAR
        server = IbisHttpServer("127.0.0.1", 0, Dispatcher())
        server.handle_request()
        server.handle_request()
        self.assertEqual(server_cls.call_count, 1)
        self.assertEqual(server_cls.return_value.handle_request.call_count, 2)

    @patch("Protocol.publish.ibisHttpServer._ThreadingHttpServer")
    def test_stop_closes_server(self, server_cls):
        print "test_stop_closes_server" #NOSONAR
        server = IbisHttpServer("127.0.0.1", 0, Dispatcher())
        server.handle_request()
        server.stop()
        self.assertEqual(server_cls.return_value.server_close.call_count, 1)

    def test_stop_without_bind_is_noop(self):
        print "test_stop_without_bind_is_noop" #NOSONAR
        IbisHttpServer("127.0.0.1", 0, Dispatcher()).stop()


if __name__ == "__main__":
    unittest.main()
