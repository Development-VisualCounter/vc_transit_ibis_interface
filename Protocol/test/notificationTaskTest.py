import unittest
from mock import patch, MagicMock, PropertyMock
from Protocol.publish.notificationTask import NotificationTask, TRIGGER_INCREMENT, TRIGGER_INTERVAL, TRIGGER_DOOR_CLOSE, TRIGGER_LEAVING_STOP
from Protocol.publish.subscriptionManager import SubscriptionManager
from Protocol.publish.countingStateTracker import CountingStateTracker


def _make_pcs_service(counts=None, door_state="Closed"):
    pcs = MagicMock()
    pcs.get_all_data.return_value = "<AllData/>"
    pcs._timestamp.return_value = "2024-01-01T00:00:00+01:00"
    pcs._core = MagicMock()
    pcs._core.counts_dict.return_value = counts or {}
    pcs._core.read_door_state.return_value = door_state
    return pcs


class TestNotificationTaskInterval(unittest.TestCase):

    def test_interval_notifies_when_subscribers_exist(self):
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        pcs = _make_pcs_service()
        tracker = CountingStateTracker("1")
        task = NotificationTask(mgr, pcs, tracker, trigger=TRIGGER_INTERVAL, interval_secs=1)

        with patch.object(mgr, "notify_all_data") as mock_notify:
            task.execute()
            mock_notify.assert_called_once()

    def test_interval_does_not_notify_without_subscribers(self):
        mgr = SubscriptionManager()
        pcs = _make_pcs_service()
        tracker = CountingStateTracker("1")
        task = NotificationTask(mgr, pcs, tracker, trigger=TRIGGER_INTERVAL)
        with patch.object(mgr, "notify_all_data") as mock_notify:
            task.execute()
            mock_notify.assert_not_called()


class TestNotificationTaskIncrement(unittest.TestCase):

    def test_increment_notifies_on_change(self):
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        pcs = _make_pcs_service(counts={"Adult In": 5})
        tracker = CountingStateTracker("1")
        task = NotificationTask(mgr, pcs, tracker, trigger=TRIGGER_INCREMENT)

        with patch.object(mgr, "notify_all_data") as mock_notify:
            task.execute()
            mock_notify.assert_called_once()

    def test_increment_does_not_notify_when_unchanged(self):
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        pcs = _make_pcs_service(counts={"Adult In": 5})
        tracker = CountingStateTracker("1")
        task = NotificationTask(mgr, pcs, tracker, trigger=TRIGGER_INCREMENT)

        with patch.object(mgr, "notify_all_data") as mock_notify:
            task.execute()
            mock_notify.reset_mock()
            task.execute()
            mock_notify.assert_not_called()


class TestNotificationTaskDoorClose(unittest.TestCase):

    def test_door_close_notifies_on_transition(self):
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        pcs = _make_pcs_service(door_state="Opened")
        tracker = CountingStateTracker("1")
        task = NotificationTask(mgr, pcs, tracker, trigger=TRIGGER_DOOR_CLOSE)

        with patch.object(mgr, "notify_all_data") as mock_notify:
            task.execute()
            mock_notify.assert_not_called()
            pcs._core.read_door_state.return_value = "Closed"
            task.execute()
            mock_notify.assert_called_once()

    def test_door_close_does_not_notify_if_already_closed(self):
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        pcs = _make_pcs_service(door_state="Closed")
        tracker = CountingStateTracker("1")
        task = NotificationTask(mgr, pcs, tracker, trigger=TRIGGER_DOOR_CLOSE)

        with patch.object(mgr, "notify_all_data") as mock_notify:
            task.execute()
            task.execute()
            mock_notify.assert_not_called()


class TestNotificationTaskLeavingStop(unittest.TestCase):

    def test_leaving_stop_notifies_on_stop_change(self):
        mgr = SubscriptionManager()
        mgr.subscribe_all_data("10.0.0.1", "8080", "/cb")
        pcs = _make_pcs_service()
        tracker = CountingStateTracker("1")
        context = {"stop_ref": "STOP_A"}
        task = NotificationTask(mgr, pcs, tracker, trigger=TRIGGER_LEAVING_STOP,
                                journey_context_provider=lambda: context)

        with patch.object(mgr, "notify_all_data") as mock_notify:
            task.execute()
            mock_notify.assert_not_called()
            context["stop_ref"] = "STOP_B"
            task.execute()
            mock_notify.assert_called_once()


class TestNotificationTaskCountingState(unittest.TestCase):

    def test_counting_state_notifies_on_change(self):
        mgr = SubscriptionManager()
        mgr.subscribe_counting_state("10.0.0.1", "8080", "/state")
        pcs = _make_pcs_service()
        tracker = CountingStateTracker("1")
        task = NotificationTask(mgr, pcs, tracker, trigger=TRIGGER_INTERVAL)

        with patch.object(mgr, "notify_counting_state") as mock_notify:
            task.execute()
            mock_notify.assert_called_once()
            mock_notify.reset_mock()
            task.execute()
            mock_notify.assert_not_called()
            tracker.request_start(True)
            task.execute()
            mock_notify.assert_called_once()


if __name__ == "__main__":
    unittest.main()
