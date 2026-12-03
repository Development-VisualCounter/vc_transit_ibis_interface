import time
from datetime import datetime, timedelta
import os
import threading

_cached_datetime = datetime.now()
_datetime_lock = threading.Lock()

def get_date_time():
    global _cached_datetime
    with _datetime_lock:
        return _cached_datetime

def local_offset_seconds():
    if time.localtime().tm_isdst and time.daylight:
        return -time.altzone
    return -time.timezone


def set_date_time(new_datetime):
    global _cached_datetime
    with _datetime_lock:
        _cached_datetime = new_datetime
        formatted_time = new_datetime.strftime("%d-%m-%Y %H:%M:%S.") + "{:06d}".format(new_datetime.microsecond)
        os.environ['CURRENT_SYSTEM_TIME'] = formatted_time

        bashrc_path = os.path.expanduser("~/.bashrc")
        with open(bashrc_path, "r") as f:
            lines = f.readlines()

        for i, line in enumerate(lines):
            if line.startswith("export CURRENT_SYSTEM_TIME="):
                lines[i] = 'export CURRENT_SYSTEM_TIME="{}"\n'.format(os.environ['CURRENT_SYSTEM_TIME'])
                break

        with open(bashrc_path, "w") as f:
            f.writelines(lines)

class Clock(threading.Thread):

    def __init__(self):
        threading.Thread.__init__(self, name="Clock")
        self.daemon = True
        self.interval = 1.0

    def run(self):
        global _cached_datetime
        while True:
            time.sleep(self.interval)
            with _datetime_lock:
                _cached_datetime += timedelta(seconds=self.interval)