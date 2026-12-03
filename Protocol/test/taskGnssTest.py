import socket
import unittest
from mock import patch, MagicMock

from Protocol.consume.taskGnss import GnssListenerTask


class TestGnssListenerTask(unittest.TestCase):
    print "TestGnssListenerTask" #NOSONAR

    def test_latest_starts_none(self):
        print "test_latest_starts_none" #NOSONAR
        self.assertIsNone(GnssListenerTask("224.85.85.85", 6004).latest())

    @patch("Protocol.consume.taskGnss.socket.socket")
    def test_open_socket_joins_multicast(self, socket_cls):
        print "test_open_socket_joins_multicast" #NOSONAR
        task = GnssListenerTask("224.85.85.85", 6004)
        task._open_socket()
        self.assertIsNotNone(task._socket)
        socket_cls.return_value.bind.assert_called_once_with(("", 6004))

    @patch("Protocol.consume.taskGnss.GnssListenerTask.parse", return_value={"speed": "0"})
    def test_execute_parses_datagram(self, parse):
        print "test_execute_parses_datagram" #NOSONAR
        task = GnssListenerTask("224.85.85.85", 6004)
        sock = MagicMock()
        sock.recvfrom.return_value = ("<x/>", None)
        task._socket = sock
        task.execute()
        self.assertEqual(task.latest(), {"speed": "0"})

    @patch("Protocol.consume.taskGnss.socket.socket")
    def test_execute_opens_socket_when_missing(self, socket_cls):
        print "test_execute_opens_socket_when_missing" #NOSONAR
        socket_cls.return_value.recvfrom.side_effect = socket.timeout()
        task = GnssListenerTask("224.85.85.85", 6004)
        task.execute()
        self.assertIsNotNone(task._socket)

    def test_execute_ignores_timeout(self):
        print "test_execute_ignores_timeout" #NOSONAR
        task = GnssListenerTask("224.85.85.85", 6004)
        sock = MagicMock()
        sock.recvfrom.side_effect = socket.timeout()
        task._socket = sock
        task.execute()
        self.assertIsNone(task.latest())


if __name__ == "__main__":
    unittest.main()
