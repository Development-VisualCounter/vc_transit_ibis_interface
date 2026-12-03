import os
import subprocess
import tempfile

from Utils.logSupport import log


class SftpSender(object):

    _ERROR_MARKERS = ("No such file", "Permission denied", "Couldn't")

    def __init__(self, host, port, user, password, dest_path):
        self._host = host
        self._port = port
        self._user = user
        self._password = password
        self._dest_path = dest_path

    def send(self, filename, data):
        local_path = os.path.join(tempfile.gettempdir(), filename)
        with open(local_path, "wb") as handle:
            handle.write(data)
        try:
            return self._put(local_path, filename)
        finally:
            if os.path.exists(local_path):
                os.remove(local_path)

    def _put(self, local_path, filename):
        remote_path = "{}/{}".format(self._dest_path, filename)
        args = ["sshpass", "-p", self._password, "sftp",
                "-o", "ConnectTimeout=15", "-o", "StrictHostKeyChecking=no",
                "-P", str(self._port), "{}@{}".format(self._user, self._host)]
        commands = 'put "{}" "{}"\nexit\n'.format(local_path, remote_path)
        process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout, stderr = process.communicate(commands)
        output = (stderr or "") + (stdout or "")
        if process.returncode == 0 and not any(marker in output for marker in self._ERROR_MARKERS):
            log.info("{} --> sent {} to {}:{}".format(self.__class__.__name__, filename, self._host, remote_path))
            return True
        log.error("{} --> failed sending {}: {}".format(self.__class__.__name__, filename, output.strip()))
        return False
