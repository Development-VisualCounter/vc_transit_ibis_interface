import json

from Utils.logSupport import log
from Utils.IPUtils import get_door_by_ip, get_ip
from Utils.clockSupport import Clock
from Config.config import appConfig, pcsConfig, pcsConfigMap, VERSION, BASE_CONFIG_DIR
from Corehandler.classCoreHandler import CoreHandler
from Protocol.publish.taskIbisServer import IbisServerTask, service_versions
from Protocol import vdvVersions
from Protocol.consume.taskTimeSync import TimeSyncTask, DEFAULT_POLL_SECONDS as DEFAULT_TIME_SYNC_SECONDS
from Protocol.consume.taskGnss import GnssListenerTask
from Protocol.consume.taskCis import (
    CisConsumerTask, MODE_SUBSCRIBE, DEFAULT_POLL_SECONDS, DEFAULT_RESUBSCRIBE_SECONDS)
from WebConfig.configSchema import DEFAULT_WEB_PORT
from WebConfig.configStore import ConfigStore
from WebConfig.configWebApp import ConfigWebApp
from WebConfig.taskConfigWeb import ConfigWebTask, restart_service


_discovery = None


def _project_display_name():
    return appConfig.get('project_name', 'transitIBISInterface')


def init_service(): # pragma: no cover
    door_name = get_door_by_ip() # pragma: no cover
    core_handler = CoreHandler() # pragma: no cover
    config_web = build_config_web(door_name, core_handler)  # pragma: no cover
    if config_web is not None:  # pragma: no cover
        _launch_tasks([config_web])  # pragma: no cover
    if door_name is None:  # pragma: no cover
        log.critical("Door not found for IP {}. Check pcs_config.json".format(get_ip()))  # pragma: no cover
        # Keep running with only the configuration page, so the door can be fixed from it.
        return None if config_web is not None else False  # pragma: no cover
    dump_versions_to_file(door_name, core_handler)  # pragma: no cover
    tasks = initialize_service(door_name, core_handler) # pragma: no cover
    _init_clock()  # pragma: no cover
    _publish_discovery(door_name)  # pragma: no cover
    _launch_tasks(tasks)  # pragma: no cover
    log.info('Main --> PCS initialized correctly')  # pragma: no cover

def build_config_web(door_name, core_handler, config_dir=BASE_CONFIG_DIR):
    """The configuration page task, or None when config_web.enabled is false."""
    web_config = appConfig.get('config_web', {})
    if web_config.get('enabled', True) is False:
        log.info('Main --> Configuration page disabled')
        return None
    info = _config_web_info(door_name, core_handler)
    app = ConfigWebApp(ConfigStore(config_dir), restart_service, info_provider=lambda: info)
    return ConfigWebTask(app, port=web_config.get('port', DEFAULT_WEB_PORT))


def _config_web_info(door_name, core_handler):
    info = {'version': VERSION, 'door': door_name}
    try:
        info['ip'] = get_ip()
        info['ip_forth_octet'] = int(info['ip'].split('.')[3])
    except Exception as error:
        log.warning('Main --> IP address not available for the configuration page: {}'.format(error))
    try:
        info['serial_number'] = core_handler.get_serial_number()
    except Exception as error:
        log.warning('Main --> Serial number not available for the configuration page: {}'.format(error))
    return info


def initialize_service(door_name, core_handler):
    log.info('#### {} V{} ####'.format(_project_display_name(), str(VERSION)))
    log.info('Main --> Main Config file version is {}'.format(appConfig['APP_CONFIG_VERSION']))
    log.info('Main --> PCS Config file version is {}'.format(pcsConfig['PCS_CONFIG_VERSION']))
    log.info('Main --> IBIS-IP versions: {}, CustomerInformationService {} (read)'.format(
        ', '.join('{} {}'.format(name, version) for name, version in service_versions(appConfig)),
        vdvVersions.cis_version(appConfig)))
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
    cis_task = _build_cis_task(ibis_config)
    cis_tasks = [cis_task] if cis_task is not None else []

    counting_approach = appConfig.get('counting_approach', 'per_stop_reset')
    subscription_config = appConfig.get('subscription', {})
    log.info('Main --> Counting approach: {}'.format(counting_approach))

    ibis_server = IbisServerTask(
        get_ip(), ibis_config['http_port'], door_id, device_info, core_handler,
        journey_context_provider=cis_task.context if cis_task is not None else None,
        counting_approach=counting_approach,
        subscription_config=subscription_config,
        notification_receivers=cis_tasks)

    tasks = [ibis_server] + _vehicle_service_tasks(core_handler, ibis_config) + cis_tasks

    notification_task = ibis_server.get_notification_task()
    if notification_task is not None:
        tasks.append(notification_task)
        log.info('Main --> Subscription notifications enabled (trigger={})'.format(
            subscription_config.get('notification_trigger', 'interval')))

    return tasks

def _enabled(section):
    """Optional blocks of app_config.json (time_sync, gnss, cis) are on unless "enabled" is false."""
    return appConfig.get(section, {}).get('enabled', True) is not False


def _vehicle_service_tasks(core_handler, ibis_config):
    tasks = []
    if _enabled('time_sync'):
        tasks.append(TimeSyncTask(core_handler, poll_seconds=appConfig.get('time_sync', {}).get(
            'poll_secs', DEFAULT_TIME_SYNC_SECONDS), sntp_override=ibis_config.get('sntp_override')))
    else:
        log.info('Main --> TimeService disabled: the clock is not synchronised')
    if _enabled('gnss'):
        tasks.append(GnssListenerTask(ibis_config['gnss_multicast'], ibis_config['gnss_port']))
    else:
        log.info('Main --> GNSS position disabled')
    return tasks


def _build_cis_task(ibis_config):
    # Optional "cis" block in app_config.json; by default subscribe and fall back to GetAllData.
    if not _enabled('cis'):
        log.info('Main --> CustomerInformationService disabled: no journey data')
        return None
    cis_config = appConfig.get('cis', {})
    mode = cis_config.get('mode', MODE_SUBSCRIBE)
    language = cis_config.get('language') or None
    log.info('Main --> CIS consumer mode: {}, language: {}'.format(mode, language or 'DefaultLanguage of the CIS'))
    return CisConsumerTask(
        reply_host=get_ip(), reply_port=ibis_config['http_port'], mode=mode,
        poll_seconds=cis_config.get('poll_secs', DEFAULT_POLL_SECONDS),
        resubscribe_seconds=cis_config.get('resubscribe_secs', DEFAULT_RESUBSCRIBE_SECONDS),
        language=language, version=vdvVersions.cis_version(appConfig))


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
    _discovery = IbisDiscovery(door_name, get_ip(), ibis_config['http_port'], service_versions(appConfig)) # pragma: no cover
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
