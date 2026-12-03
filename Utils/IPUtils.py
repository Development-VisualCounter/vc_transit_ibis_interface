import subprocess as sub
from Config.config import pcsConfigMap


def get_ip(iface='eth0'):
    _res = str(sub.check_output(['ifconfig', '-a', iface]))
    return _res.split('inet addr:')[1].split(' ')[0]

def get_door_by_ip():
    door_name = None
    _ip = get_ip()
    _ip_forth_octet = int(_ip.split('.')[3])

    for _door_aux in pcsConfigMap:
        if pcsConfigMap[_door_aux]['ip_forth_octet'] == _ip_forth_octet:
            door_name = _door_aux
            break

    return door_name