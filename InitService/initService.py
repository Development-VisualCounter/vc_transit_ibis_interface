import json

from Utils.logSupport import log
from Utils.IPUtils import get_door_by_ip, get_ip
from Utils.clockSupport import Clock
from Config.config import appConfig, pcsConfig, pcsConfigMap, VERSION
from Corehandler.classCoreHandler import CoreHandler
from Protocol.publish.taskIbisServer import IbisServerTask, IBIS_SERVICES
from Protocol.consume.taskTimeSync import TimeSyncTask
from Protocol.consume.taskGnss import GnssListenerTask
from Protocol.consume.taskCis import CisConsumerTask


_discovery = None


def _project_display_name():
    return appConfig.get('project_name', 'transitIBISInterface')


def init_service(): # pragma: no cover
    door_name = get_door_by_ip() # pragma: no cover
    core_handler = CoreHandler() # pragma: no cover
    if door_name is None:  # pragma: no cover
        log.critical("Door not found for IP {}. Check pcs_config.json".format(get_ip()))  # pragma: no cover
        return False  # pragma: no cover
    dump_versions_to_file(door_name, core_handler)  # pragma: no cover
    tasks = initialize_service(door_name, core_handler) # pragma: no cover
    _init_clock()  # pragma: no cover
    _publish_discovery(door_name)  # pragma: no cover
    _launch_tasks(tasks)  # pragma: no cover
    log.info('Main --> PCS initialized correctly')  # pragma: no cover

def initialize_service(door_name, core_handler):
    log.info('#### {} V{} ####'.format(_project_display_name(), str(VERSION)))
    log.info('Main --> Main Config file version is {}'.format(appConfig['APP_CONFIG_VERSION']))
    log.info('Main --> PCS Config file version is {}'.format(pcsConfig['PCS_CONFIG_VERSION']))
    log.info('Main --> VDV Version: {}'.format(appConfig.get('vdv_version', 'N/A')))
    log.info('Main --> Log Level: {}'.format(log.log_level))
    log.info('Main --> Starting ...')

    if door_name:
        return _create_tasks(door_name, core_handler)
    else:
        log.critical("Door not found. Please check your configuration at pcs_config.json")
        return None

def _create_tasks(door_name, core_handler):
    ibis_config = appConfig['ibis_ip']
    door_id = _door_id(door_name)
    device_info = _build_device_info(door_name, core_handler)
    cis_task = CisConsumerTask()

    counting_approach = appConfig.get('counting_approach', 'per_stop_reset')
    subscription_config = appConfig.get('subscription', {})
    log.info('Main --> Counting approach: {}'.format(counting_approach))

    ibis_server = IbisServerTask(
        get_ip(), ibis_config['http_port'], door_id, device_info, core_handler,
        journey_context_provider=cis_task.context,
        counting_approach=counting_approach,
        subscription_config=subscription_config)

    tasks = [
        ibis_server,
        TimeSyncTask(core_handler, sntp_override=ibis_config.get('sntp_override')),
        GnssListenerTask(ibis_config['gnss_multicast'], ibis_config['gnss_port']),
        cis_task,
    ]

    notification_task = ibis_server.get_notification_task()
    if notification_task is not None:
        tasks.append(notification_task)
        log.info('Main --> Subscription notifications enabled (trigger={})'.format(
            subscription_config.get('notification_trigger', 'interval')))

    return tasks

def _door_id(door_name):
    door = pcsConfigMap[door_name]
    return str(door.get('door_id', door['door_number']))


def _build_device_info(door_name, core_handler):
    ibis_config = appConfig['ibis_ip']
    core_version = core_handler.get_version()
    return {
        'device_name': ibis_config['device_name'],
        'manufacturer': ibis_config['manufacturer'],
        'device_class': ibis_config['device_class'],
        'web_interface_address': ibis_config['web_interface_address'],
        'serial_number': core_handler.get_serial_number(),
        'device_id': str(pcsConfigMap[door_name]['door_number']),
        'data_versions': [
            ('Software', core_version['SOFTWARE']),
            ('Firmware', core_version['FIRMWARE']),
            ('Algorithm', core_version['ALGORITHM']),
        ],
    }

def _publish_discovery(door_name): # pragma: no cover
    from Protocol.publish.ibisDiscovery import IbisDiscovery # pragma: no cover
    global _discovery # pragma: no cover
    ibis_config = appConfig['ibis_ip'] # pragma: no cover
    _discovery = IbisDiscovery(door_name, get_ip(), ibis_config['http_port'], IBIS_SERVICES) # pragma: no cover
    _discovery.publish() # pragma: no cover

def _launch_tasks(tasks): # pragma: no cover
    for t in tasks: # pragma: no cover
        t.start() # pragma: no cover
        log.info('Main --> {} created properly'.format(t.name)) # pragma: no cover

def dump_versions_to_file(door_name, core_handler):
    serial_number = core_handler.get_serial_number()
    core_version = core_handler.get_version()
    file_path = '/root/versions_' + serial_number + '.json'

    version = {
        'profile': pcsConfigMap[door_name]['profile'],
        'pcs_version': VERSION,
        'serial_number': serial_number,
        'software': core_version['SOFTWARE'],
        'firmware': core_version['FIRMWARE'],
        'algorithm': core_version['ALGORITHM'],
    }

    log.info("dumpVersionsToFile --> writing {}".format(file_path))
    with open(file_path, 'w+') as fd:
        json.dump(version, fd, indent=4)

def _init_clock(): # pragma: no cover
    clock = Clock() # pragma: no cover
    clock.start() # pragma: no cover
