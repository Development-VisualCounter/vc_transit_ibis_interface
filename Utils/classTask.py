from abc import ABCMeta, abstractmethod
import threading
import time
from Utils.logSupport import log


class Task(threading.Thread):
    __metaclass__ = ABCMeta
    def __init__(self, name, time_sleep):
        threading.Thread.__init__(self, name=name)
        self.name = name
        self.daemon = True
        self._time_sleep = time_sleep

    @abstractmethod
    def execute(self):
        pass # pragma: no cover

    def run(self):
        while True:
            try:
                t0 = time.time()
                self.execute()
                elapsed = abs(time.time() - t0)
                remaining = self._time_sleep - elapsed
                if remaining > 0:
                    time.sleep(remaining)
            except Exception as e:
                log.error(e)