from Utils.classTask import Task
from Utils.logSupport import log


TRIGGER_INCREMENT = "increment"
TRIGGER_INTERVAL = "interval"
TRIGGER_DOOR_CLOSE = "door_close"
TRIGGER_LEAVING_STOP = "leaving_stop"


class NotificationTask(Task):

    def __init__(self, subscription_manager, pcs_service, counting_state_tracker,
                 trigger=TRIGGER_INTERVAL, interval_secs=5, journey_context_provider=None,
                 device_management=None):
        Task.__init__(self, name="Notification", time_sleep=interval_secs)
        self._manager = subscription_manager
        self._pcs_service = pcs_service
        self._state_tracker = counting_state_tracker
        self._trigger = trigger
        self._journey_context_provider = journey_context_provider
        self._device_management = device_management
        self._last_counts = {}
        self._last_door_state = None
        self._last_counting_state = None
        self._last_stop_ref = None

    def execute(self):
        self._check_all_data_notification()
        self._check_counting_state_notification()
        self._check_device_management_notification()

    def _check_device_management_notification(self):
        if self._device_management is None:
            return
        try:
            self._device_management.notify_status_changes()
        except Exception as error:
            log.error("NotificationTask --> DeviceManagement notification failed: {}".format(error))

    def _check_all_data_notification(self):
        if not self._manager.has_all_data_subscribers():
            return
        should_notify = self._evaluate_trigger()
        if should_notify:
            try:
                xml_data = self._pcs_service.get_all_data()
                self._manager.notify_all_data(xml_data)
            except Exception as error:
                log.error("NotificationTask --> AllData notification failed: {}".format(error))

    def _check_counting_state_notification(self):
        if not self._manager.has_counting_state_subscribers():
            return
        current_state = self._state_tracker.get_state()
        if current_state != self._last_counting_state:
            self._last_counting_state = current_state
            try:
                xml_data = self._state_tracker.build_counting_state_notification(
                    self._pcs_service._timestamp())
                self._manager.notify_counting_state(xml_data)
            except Exception as error:
                log.error("NotificationTask --> CountingState notification failed: {}".format(error))

    def _evaluate_trigger(self):
        if self._trigger == TRIGGER_INCREMENT:
            return self._trigger_on_increment()
        elif self._trigger == TRIGGER_DOOR_CLOSE:
            return self._trigger_on_door_close()
        elif self._trigger == TRIGGER_LEAVING_STOP:
            return self._trigger_on_leaving_stop()
        return True

    def _trigger_on_increment(self):
        try:
            counts = self._pcs_service._core.counts_dict()
            changed = counts != self._last_counts
            self._last_counts = counts
            return changed
        except Exception:
            return False

    def _trigger_on_door_close(self):
        try:
            door_state = self._pcs_service._core.read_door_state()
            was_open = self._last_door_state is not None and "Opened" in self._last_door_state
            is_closed = door_state is not None and "Closed" in door_state
            self._last_door_state = door_state
            return was_open and is_closed
        except Exception:
            return False

    def _trigger_on_leaving_stop(self):
        try:
            context = self._journey_context_provider() if self._journey_context_provider else None
            if context is None:
                return False
            current_stop = context.get("stop_ref")
            changed = current_stop != self._last_stop_ref and self._last_stop_ref is not None
            self._last_stop_ref = current_stop
            return changed
        except Exception:
            return False
