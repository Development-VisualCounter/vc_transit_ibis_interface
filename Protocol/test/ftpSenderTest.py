import os
import tempfile
import unittest
from mock import patch

from Protocol.report.ftpSender import SftpSender


class TestSftpSender(unittest.TestCase):
    print "TestSftpSender" #NOSONAR

    @patch("Protocol.report.ftpSender.subprocess.Popen")
    def test_send_returns_true_on_success(self, popen):
        print "test_send_returns_true_on_success" #NOSONAR
        process = popen.return_value
        process.communicate.return_value = ("", "")
        process.returncode = 0
        sender = SftpSender("host", 22, "user", "pwd", "dest")
        self.assertTrue(sender.send("file.xml", "<x/>"))
        self.assertEqual(popen.call_count, 1)

    @patch("Protocol.report.ftpSender.subprocess.Popen")
    def test_send_returns_false_on_failure(self, popen):
        print "test_send_returns_false_on_failure" #NOSONAR
        process = popen.return_value
        process.communicate.return_value = ("", "permission denied")
        process.returncode = 1
        sender = SftpSender("host", 22, "user", "pwd", "dest")
        self.assertFalse(sender.send("file.xml", "<x/>"))

    @patch("Protocol.report.ftpSender.subprocess.Popen")
    def test_detects_silent_put_failure_in_output(self, popen):
        print "test_detects_silent_put_failure_in_output" #NOSONAR
        process = popen.return_value
        process.communicate.return_value = ('Couldn\'t write to remote file: No such file or directory', "")
        process.returncode = 0
        sender = SftpSender("host", 22, "user", "pwd", "dest")
        self.assertFalse(sender.send("file.xml", "<x/>"))

    @patch("Protocol.report.ftpSender.subprocess.Popen")
    def test_send_removes_temp_file(self, popen):
        print "test_send_removes_temp_file" #NOSONAR
        process = popen.return_value
        process.communicate.return_value = ("", "")
        process.returncode = 0
        sender = SftpSender("host", 22, "user", "pwd", "dest")
        sender.send("cleanup_probe.xml", "<x/>")
        self.assertFalse(os.path.exists(os.path.join(tempfile.gettempdir(), "cleanup_probe.xml")))


if __name__ == "__main__":
    unittest.main()
