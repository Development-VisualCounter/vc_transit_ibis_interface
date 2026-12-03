import socket
from zeroconf import Zeroconf, ServiceInfo

from Utils.logSupport import log

SERVICE_TYPE = "_ibisip_http._tcp.local."


class IbisDiscovery(object):

    def __init__(self, hostname, ip_address, port, service_names, version="2.1"):
        """service_names: names, announced with version, or (name, version) pairs, each with its own."""
        self._server = hostname + ".local."
        self._ip_address = ip_address
        self._port = port
        self._services = [item if isinstance(item, tuple) else (item, version) for item in service_names]
        self._zeroconf = None
        self._infos = []

    def publish(self):
        self._zeroconf = Zeroconf()
        for name, version in self._services:
            info = ServiceInfo(
                type_=SERVICE_TYPE,
                name=name + "." + SERVICE_TYPE,
                port=self._port,
                weight=0,
                priority=0,
                properties={"version": version},
                server=self._server,
                address=socket.inet_aton(self._ip_address))
            self._zeroconf.register_service(info)
            self._infos.append(info)
            log.info("{} --> announced {} (version {}) on {} at {}:{}".format(
                self.__class__.__name__, name, version, SERVICE_TYPE, self._ip_address, self._port))

    def close(self):
        if self._zeroconf is None:
            return
        for info in self._infos:
            self._zeroconf.unregister_service(info)
        self._zeroconf.close()
        self._zeroconf = None
