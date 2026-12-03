import sys
import time
from InitService.initService import init_service

if __name__ == '__main__':
    if init_service() is False:
        sys.exit(1)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
