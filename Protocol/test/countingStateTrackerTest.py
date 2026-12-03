import unittest
from Protocol.publish.countingStateTracker import CountingStateTracker, STOPPED, STARTED, START_REQUESTED, STOP_REQUESTED


class TestCountingStateTracker(unittest.TestCase):

    def test_initial_state_is_stopped(self):
        tracker = CountingStateTracker("1")
        self.assertEqual(tracker.get_state(), STOPPED)

    def test_request_start_success(self):
        tracker = CountingStateTracker("1")
        tracker.request_start(True)
        self.assertEqual(tracker.get_state(), STARTED)

    def test_request_start_failure_stays_stopped(self):
        tracker = CountingStateTracker("1")
        tracker.request_start(False)
        self.assertEqual(tracker.get_state(), STOPPED)

    def test_request_stop_success(self):
        tracker = CountingStateTracker("1")
        tracker.request_start(True)
        tracker.request_stop(True)
        self.assertEqual(tracker.get_state(), STOPPED)

    def test_request_stop_failure_stays_started(self):
        tracker = CountingStateTracker("1")
        tracker.request_start(True)
        tracker.request_stop(False)
        self.assertEqual(tracker.get_state(), STARTED)

    def test_build_counting_state_response(self):
        tracker = CountingStateTracker("5")
        xml = tracker.build_counting_state_response("2024-01-01T00:00:00+01:00")
        self.assertIn("GetCountingStateResponse", xml)
        self.assertIn("<Data>", xml)
        self.assertIn("<CountingStates>", xml)
        self.assertIn("<CountingState>Stopped</CountingState>", xml)
        self.assertIn("<Value>5</Value>", xml)

    def test_build_counting_state_notification(self):
        tracker = CountingStateTracker("3")
        tracker.request_start(True)
        xml = tracker.build_counting_state_notification("2024-01-01T00:00:00+01:00")
        self.assertIn("CountingStateNotification", xml)
        self.assertIn("<CountingState>Started</CountingState>", xml)

    def test_manual_state_transitions(self):
        tracker = CountingStateTracker("1")
        tracker.on_start_requested()
        self.assertEqual(tracker.get_state(), START_REQUESTED)
        tracker.on_started()
        self.assertEqual(tracker.get_state(), STARTED)
        tracker.on_stop_requested()
        self.assertEqual(tracker.get_state(), STOP_REQUESTED)
        tracker.on_stopped()
        self.assertEqual(tracker.get_state(), STOPPED)


if __name__ == "__main__":
    unittest.main()
