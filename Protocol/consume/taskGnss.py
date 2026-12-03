import socket
import struct
from xml.etree import ElementTree as ET

from Utils.classTask import Task
from Utils.logSupport import log
from Utils import ibisXml


class GnssListenerTask(Task):

    @staticmethod
    def _coordinate(root, tag):
        node = ibisXml.find(root, tag)
        if node is None:
            return None
        return {"degree": ibisXml.scalar(node, "Degree"),
                "direction": ibisXml.scalar(node, "Direction")}

    @staticmethod
    def parse(data):
        root = ET.fromstring(data)
        return {
            "latitude": GnssListenerTask._coordinate(root, "latitude"),
            "longitude": GnssListenerTask._coordinate(root, "longitude"),
            "speed": ibisXml.scalar(root, "SpeedOverGround"),
            "satellites": ibisXml.scalar(root, "NumberOfSatellites"),
        }

    def __init__(self, multicast_address, port):
        Task.__init__(self, name="GnssListener", time_sleep=0)
        self._multicast_address = multicast_address
        self._port = port
        self._socket = None
        self._latest = None

    def latest(self):
        return self._latest

    def execute(self):
        if self._socket is None:
            self._open_socket()
        try:
            data, _ = self._socket.recvfrom(4096)
            parsed = self.parse(data)
            if parsed != self._latest:
                log.info("{} --> {}".format(self.__class__.__name__, parsed))
            self._latest = parsed
        except socket.timeout:
            pass

    def _open_socket(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", self._port))
        membership = struct.pack("4sl", socket.inet_aton(self._multicast_address), socket.INADDR_ANY)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
        sock.settimeout(1)
        self._socket = sock
        log.info("{} --> listening on {}:{}".format(self.__class__.__name__, self._multicast_address, self._port))
