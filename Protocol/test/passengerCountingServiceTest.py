import unittest
from xml.etree import ElementTree as ET

from Utils import ibisXml
from Protocol.publish.ibisHttpServer import Dispatcher
from Protocol.publish.countingStateTracker import CountingStateTracker
from Protocol.publish.subscriptionManager import SubscriptionManager
from Protocol.publish.passengerCountingService import (
    PassengerCountingService, APPROACH_CUMULATIVE, counts_by_class)

_TIMESTAMP = "2026-06-03T09:03:05+02:00"

_COUNTS = {
    "Global In": 30, "Global Out": 20,
    "Adult In": 12, "Adult Out": 8,
    "Kid In": 4, "Kid Out": 2,
    "WheelChair In": 1, "WheelChair Out": 0,
    "BabyBuggy In": 2, "BabyBuggy Out": 1,
    "Bicycle In": 3, "Bicycle Out": 1,
    "Unknown In": 8, "Unknown Out": 8,
}

# What the core returns, under its VDV 301-2-8 names: Adult = Adult + Unknown (12+8, 8+8).
_CORE_BY_CLASS = {
    "Adult": (20, 16),
    "Child": (4, 2),
    "Bike": (3, 1),
    "WheelChair": (1, 0),
    "Pram": (2, 1),
}

_ZERO_BY_CLASS = dict((object_class, (0, 0)) for object_class in _CORE_BY_CLASS)


def _as_text(by_class):
    return dict((object_class, (str(entered), str(left))) for object_class, (entered, left) in by_class.items())


class _FakeCore(object):
    def __init__(self, result=True, door_state="Opened", stopped=False):
        self.calls = []
        self._result = result
        self._door_state = door_state
        self._stopped = stopped

    def start_counting(self):
        self.calls.append("start_counting")
        return self._result

    def stop_count(self):
        self.calls.append("stop_count")
        return self._result

    def start_count(self):
        self.calls.append("start_count")
        return self._result

    def reset_counts(self):
        self.calls.append("reset_counts")
        return self._result

    def counts_dict(self):
        self.calls.append("counts_dict")
        return getattr(self, "counts", _COUNTS)

    def read_door_state(self):
        return self._door_state

    def core_is_stopped(self):
        return self._stopped


def _find_local(root, localname):
    for element in root.iter():
        if element.tag.split("}")[-1] == localname:
            return element
    return None


def _counts_by_class(root):
    result = {}
    for count in root.iter():
        if count.tag.split("}")[-1] != "Count":
            continue
        object_class = None
        in_value = None
        out_value = None
        for child in count:
            name = child.tag.split("}")[-1]
            if name == "ObjectClass":
                object_class = child.text
            elif name == "In":
                in_value = ibisXml.first_value(child)
            elif name == "Out":
                out_value = ibisXml.first_value(child)
        result[object_class] = (in_value, out_value)
    return result


def _door_id_of(root):
    return ibisXml.first_value(_find_local(root, "DoorID"))


def _accepted_of(root):
    return ibisXml.first_value(_find_local(root, "DataAccepted"))


def _build_service(core=None, report=None, approach=None, tracker=None, manager=None):
    kwargs = {}
    if approach is not None:
        kwargs["counting_approach"] = approach
    return PassengerCountingService(
        door_id="1",
        core=core or _FakeCore(),
        timestamp_provider=lambda: _TIMESTAMP,
        report=report,
        subscription_manager=manager,
        counting_state_tracker=tracker,
        **kwargs)


def _record(manager, method_name):
    # Replaces a manager method on the instance so no HTTP or Timer runs; returns the call log.
    calls = []
    setattr(manager, method_name, lambda *args, **kwargs: calls.append(args))
    return calls


def _subscribe_body(operation):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<PassengerCountingService.{}Request>'
        '<Client-IP-Address><Value>192.168.4.10</Value></Client-IP-Address>'
        '<ReplyPort><Value>8765</Value></ReplyPort>'
        '<ReplyPath><Value>/PassengerCountingService/AllData</Value></ReplyPath>'
        '</PassengerCountingService.{}Request>'
    ).format(operation, operation)


def _set_counter_body(door_id="1", object_class="Adult", entered="5", left="3"):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<PassengerCountingService.SetCounterDataRequest>'
        '<DoorSetList>'
        '<DoorID><Value>{}</Value></DoorID>'
        '<CountSet><ObjectClass>{}</ObjectClass>'
        '<In><Value>{}</Value></In><Out><Value>{}</Value></Out></CountSet>'
        '</DoorSetList>'
        '</PassengerCountingService.SetCounterDataRequest>'
    ).format(door_id, object_class, entered, left)


def _retrieve_body(door_id):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<PassengerCountingService.RetrieveSpecificDoorDataRequest>'
        '<DoorID><Value>{}</Value></DoorID>'
        '</PassengerCountingService.RetrieveSpecificDoorDataRequest>'
    ).format(door_id)


class TestCountsByClass(unittest.TestCase):
    print "TestCountsByClass" #NOSONAR

    def test_classes_pass_core_values_through(self):
        print "test_classes_pass_core_values_through" #NOSONAR
        self.assertEqual(counts_by_class(_COUNTS), _CORE_BY_CLASS)

    def test_unknown_is_added_to_adult(self):
        print "test_unknown_is_added_to_adult" #NOSONAR
        counts = {"Adult In": 5, "Adult Out": 1, "Unknown In": 2, "Unknown Out": 3}
        self.assertEqual(counts_by_class(counts)["Adult"], (7, 4))

    def test_unknown_alone_counts_as_adult(self):
        print "test_unknown_alone_counts_as_adult" #NOSONAR
        self.assertEqual(counts_by_class({"Unknown In": 2, "Unknown Out": 1})["Adult"], (2, 1))

    def test_global_is_not_used(self):
        print "test_global_is_not_used" #NOSONAR
        counts = dict(_COUNTS)
        counts["Global In"] = 999
        counts["Global Out"] = 999
        self.assertEqual(counts_by_class(counts), _CORE_BY_CLASS)

    def test_empty_counts_are_zero(self):
        print "test_empty_counts_are_zero" #NOSONAR
        self.assertEqual(counts_by_class({}), _ZERO_BY_CLASS)


class TestPassengerCountingServiceMethods(unittest.TestCase):
    print "TestPassengerCountingServiceMethods" #NOSONAR

    def test_start_counting_calls_core_and_accepts(self):
        print "test_start_counting_calls_core_and_accepts" #NOSONAR
        core = _FakeCore()
        root = ET.fromstring(_build_service(core).start_counting(""))
        self.assertEqual(core.calls, ["start_counting"])
        self.assertEqual(ibisXml.operation_name(root), "PassengerCountingService.StartCountingResponse")
        self.assertEqual(_accepted_of(root), "true")
        self.assertIsNone(_find_local(root, "ErrorInformation"))

    def test_stop_counting_calls_core(self):
        print "test_stop_counting_calls_core" #NOSONAR
        core = _FakeCore()
        _build_service(core).stop_counting("")
        self.assertEqual(core.calls, ["stop_count"])

    def test_start_counting_rejected_when_core_fails(self):
        print "test_start_counting_rejected_when_core_fails" #NOSONAR
        root = ET.fromstring(_build_service(_FakeCore(result=False)).start_counting(""))
        self.assertEqual(_accepted_of(root), "false")
        self.assertIsNotNone(ibisXml.first_value(_find_local(root, "ErrorInformation")))

    def test_stop_counting_rejected_carries_error_information(self):
        print "test_stop_counting_rejected_carries_error_information" #NOSONAR
        root = ET.fromstring(_build_service(_FakeCore(result=False)).stop_counting(""))
        self.assertEqual(_accepted_of(root), "false")
        self.assertIsNotNone(ibisXml.first_value(_find_local(root, "ErrorInformation")))

    def test_get_all_data_wraps_alldata(self):
        print "test_get_all_data_wraps_alldata" #NOSONAR
        root = ET.fromstring(_build_service().get_all_data())
        self.assertEqual(ibisXml.operation_name(root), "PassengerCountingService.GetAllDataResponse")
        self.assertIsNotNone(_find_local(root, "AllData"))
        self.assertEqual(_door_id_of(root), "1")

    def test_get_all_data_per_stop_reads_the_stop_counts(self):
        print "test_get_all_data_per_stop_reads_the_stop_counts" #NOSONAR
        core = _FakeCore()
        counts = _counts_by_class(ET.fromstring(_build_service(core).get_all_data()))
        self.assertIn("counts_dict", core.calls)
        self.assertEqual(counts, _as_text(_CORE_BY_CLASS))

    def test_get_all_data_cumulative_reads_core(self):
        print "test_get_all_data_cumulative_reads_core" #NOSONAR
        core = _FakeCore()
        counts = _counts_by_class(ET.fromstring(_build_service(core, approach=APPROACH_CUMULATIVE).get_all_data()))
        self.assertIn("counts_dict", core.calls)
        self.assertEqual(counts, _as_text(_CORE_BY_CLASS))

    def test_retrieve_specific_door_data_wraps_specificdoordata(self):
        print "test_retrieve_specific_door_data_wraps_specificdoordata" #NOSONAR
        root = ET.fromstring(_build_service().retrieve_specific_door_data(""))
        self.assertEqual(ibisXml.operation_name(root), "PassengerCountingService.RetrieveSpecificDoorDataResponse")
        self.assertIsNotNone(_find_local(root, "SpecificDoorData"))

    def test_retrieve_sends_every_core_class_as_is(self):
        print "test_retrieve_sends_every_core_class_as_is" #NOSONAR
        core = _FakeCore()
        counts = _counts_by_class(ET.fromstring(_build_service(core).retrieve_specific_door_data("")))
        self.assertIn("counts_dict", core.calls)
        self.assertEqual(counts, _as_text(_CORE_BY_CLASS))

    def test_retrieve_answers_requested_door(self):
        print "test_retrieve_answers_requested_door" #NOSONAR
        root = ET.fromstring(_build_service().retrieve_specific_door_data(_retrieve_body("7")))
        self.assertEqual(_door_id_of(root), "7")

    def test_retrieve_without_door_uses_configured_door(self):
        print "test_retrieve_without_door_uses_configured_door" #NOSONAR
        root = ET.fromstring(_build_service().retrieve_specific_door_data("not xml"))
        self.assertEqual(_door_id_of(root), "1")

    def test_retrieve_does_not_reset_the_stop_counts(self):
        print "test_retrieve_does_not_reset_the_stop_counts" #NOSONAR
        service = _build_service()
        service.retrieve_specific_door_data("")
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        self.assertEqual(counts["Adult"], ("20", "16"))

    def test_set_counter_data_sets_the_counts_of_its_class(self):
        print "test_set_counter_data_sets_the_counts_of_its_class" #NOSONAR
        service = _build_service()
        root = ET.fromstring(service.set_counter_data(_set_counter_body(entered="5", left="3")))
        self.assertEqual(_accepted_of(root), "true")
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        self.assertEqual(counts["Adult"], ("5", "3"))
        self.assertEqual(counts["Child"], ("4", "2"))

    def test_counts_after_set_counter_data_add_up(self):
        print "test_counts_after_set_counter_data_add_up" #NOSONAR
        core = _FakeCore()
        service = _build_service(core)
        service.set_counter_data(_set_counter_body(entered="0", left="0"))
        core.counts = dict(_COUNTS, **{"Adult In": 15, "Adult Out": 9})
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        self.assertEqual(counts["Adult"], ("3", "1"))

    def test_start_counting_clears_set_counter_data(self):
        print "test_start_counting_clears_set_counter_data" #NOSONAR
        service = _build_service()
        service.set_counter_data(_set_counter_body(entered="0", left="0"))
        service.start_counting("")
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        self.assertEqual(counts["Adult"], ("20", "16"))

    def test_set_counter_data_all_zeros_publishes_zeros(self):
        print "test_set_counter_data_all_zeros_publishes_zeros" #NOSONAR
        service = _build_service()
        service.set_counter_data(_set_counter_body(entered="5", left="3"))
        service.set_counter_data(_set_counter_body(entered="0", left="0"))
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        self.assertEqual(counts["Adult"], ("0", "0"))

    def test_set_counter_data_copies_door_id(self):
        print "test_set_counter_data_copies_door_id" #NOSONAR
        service = _build_service()
        service.set_counter_data(_set_counter_body(door_id="3"))
        self.assertEqual(_door_id_of(ET.fromstring(service.get_all_data())), "3")

    def test_set_counter_data_child_class(self):
        print "test_set_counter_data_child_class" #NOSONAR
        service = _build_service()
        service.set_counter_data(_set_counter_body(object_class="Child", entered="2", left="1"))
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        self.assertEqual(counts["Child"], ("2", "1"))
        self.assertEqual(counts["Adult"], ("20", "16"))

    def test_set_counter_data_invalid_number_keeps_previous(self):
        print "test_set_counter_data_invalid_number_keeps_previous" #NOSONAR
        service = _build_service()
        service.set_counter_data(_set_counter_body(entered="5", left="3"))
        service.set_counter_data(_set_counter_body(entered="x", left="4"))
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        self.assertEqual(counts["Adult"], ("5", "4"))

    def test_set_counter_data_unknown_class_is_ignored(self):
        print "test_set_counter_data_unknown_class_is_ignored" #NOSONAR
        service = _build_service()
        root = ET.fromstring(service.set_counter_data(_set_counter_body(object_class="Unidentified")))
        self.assertEqual(_accepted_of(root), "true")
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        self.assertEqual(counts, _as_text(_CORE_BY_CLASS))

    def test_set_counter_data_accepts_every_published_class(self):
        print "test_set_counter_data_accepts_every_published_class" #NOSONAR
        service = _build_service()
        for object_class in ("Bike", "WheelChair", "Pram"):
            service.set_counter_data(_set_counter_body(object_class=object_class, entered="2", left="1"))
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        for object_class in ("Bike", "WheelChair", "Pram"):
            self.assertEqual(counts[object_class], ("2", "1"))
        self.assertEqual(counts["Adult"], ("20", "16"))

    def test_set_counter_data_empty_body_accepts_without_change(self):
        print "test_set_counter_data_empty_body_accepts_without_change" #NOSONAR
        core = _FakeCore()
        service = _build_service(core)
        service.set_counter_data(_set_counter_body(entered="5", left="3"))
        root = ET.fromstring(service.set_counter_data(""))
        self.assertEqual(_accepted_of(root), "true")
        counts = _counts_by_class(ET.fromstring(service.get_all_data()))
        self.assertEqual(counts["Adult"], ("5", "3"))

    def test_set_counter_data_no_body_accepts(self):
        print "test_set_counter_data_no_body_accepts" #NOSONAR
        root = ET.fromstring(_build_service().set_counter_data(None))
        self.assertEqual(_accepted_of(root), "true")

    def test_set_counter_data_bad_xml_accepts(self):
        print "test_set_counter_data_bad_xml_accepts" #NOSONAR
        root = ET.fromstring(_build_service().set_counter_data("<broken"))
        self.assertEqual(_accepted_of(root), "true")

    def test_one_stop_sequence(self):
        print "test_one_stop_sequence" #NOSONAR
        core = _FakeCore()
        service = _build_service(core)
        service.start_counting("")
        service.stop_counting("")
        # VDV approach 2: read the stop on leaving it, then set the counters back to zero.
        door = _counts_by_class(ET.fromstring(service.retrieve_specific_door_data(_retrieve_body("1"))))
        all_data = _counts_by_class(ET.fromstring(service.get_all_data()))
        service.set_counter_data(_set_counter_body(entered="0", left="0"))
        after_reset = _counts_by_class(ET.fromstring(service.retrieve_specific_door_data(_retrieve_body("1"))))
        self.assertEqual(core.calls[:2], ["start_counting", "stop_count"])
        self.assertEqual(door["Adult"], ("20", "16"))
        self.assertEqual(all_data["Adult"], ("20", "16"))
        self.assertEqual(after_reset["Adult"], ("0", "0"))

    def test_reports_every_core_class_in_vdv_order(self):
        print "test_reports_every_core_class_in_vdv_order" #NOSONAR
        root = ET.fromstring(_build_service().get_all_data())
        classes = [element.text for element in root.iter() if element.tag.split("}")[-1] == "ObjectClass"]
        self.assertEqual(classes, ["Adult", "Child", "Bike", "WheelChair", "Pram"])

    def test_state_open_and_operation(self):
        print "test_state_open_and_operation" #NOSONAR
        state = _find_local(ET.fromstring(_build_service().get_all_data()), "State")
        open_state = None
        operation_state = None
        for child in state:
            name = child.tag.split("}")[-1]
            if name == "OpenState":
                open_state = ibisXml.first_value(child)
            elif name == "OperationState":
                operation_state = ibisXml.first_value(child)
        self.assertEqual(open_state, "SingleDoorOpen")
        self.assertEqual(operation_state, "Normal")

    def test_state_closed_when_door_closed(self):
        print "test_state_closed_when_door_closed" #NOSONAR
        core = _FakeCore(door_state="Closed")
        state = _find_local(ET.fromstring(_build_service(core).get_all_data()), "State")
        open_state = ibisXml.first_value(_find_local(state, "OpenState"))
        self.assertEqual(open_state, "SingleDoorClosed")

    def test_count_quality_defect_when_core_stopped(self):
        print "test_count_quality_defect_when_core_stopped" #NOSONAR
        core = _FakeCore(stopped=True)
        count = _find_local(ET.fromstring(_build_service(core).get_all_data()), "Count")
        quality = None
        for child in count:
            if child.tag.split("}")[-1] == "CountQuality":
                quality = child.text
        self.assertEqual(quality, "Defect")

    def test_retrieve_triggers_report_with_counts(self):
        print "test_retrieve_triggers_report_with_counts" #NOSONAR
        reported = {}
        _build_service(report=lambda counts: reported.update({"counts": counts})).retrieve_specific_door_data("")
        self.assertEqual(reported["counts"], _COUNTS)

    def test_get_all_data_does_not_trigger_report(self):
        print "test_get_all_data_does_not_trigger_report" #NOSONAR
        calls = []
        _build_service(report=lambda counts: calls.append(counts)).get_all_data()
        self.assertEqual(calls, [])

    def test_register_wires_routes(self):
        print "test_register_wires_routes" #NOSONAR
        dispatcher = Dispatcher()
        _build_service().register(dispatcher)
        self.assertEqual(dispatcher.dispatch("GET", "/PassengerCountingService/GetAllData", "")[0], 200)
        for operation in ("RetrieveSpecificDoorData", "StartCounting", "StopCounting", "SetCounterData"):
            self.assertEqual(dispatcher.dispatch("POST", "/PassengerCountingService/" + operation, "")[0], 200)

    def test_get_all_data_by_post_is_404(self):
        print "test_get_all_data_by_post_is_404" #NOSONAR
        dispatcher = Dispatcher()
        _build_service().register(dispatcher)
        self.assertEqual(dispatcher.dispatch("POST", "/PassengerCountingService/GetAllData", "")[0], 404)

    def test_get_counting_state_accepts_get_and_post(self):
        print "test_get_counting_state_accepts_get_and_post" #NOSONAR
        dispatcher = Dispatcher()
        _build_service(tracker=CountingStateTracker("1")).register(dispatcher)
        for method in ("GET", "POST"):
            self.assertEqual(dispatcher.dispatch(method, "/PassengerCountingService/GetCountingState", "")[0], 200)

    def test_unknown_route_is_404(self):
        print "test_unknown_route_is_404" #NOSONAR
        dispatcher = Dispatcher()
        _build_service().register(dispatcher)
        self.assertEqual(dispatcher.dispatch("POST", "/PassengerCountingService/Foo", "")[0], 404)

    def test_subscriptions_registered_in_per_stop_reset(self):
        print "test_subscriptions_registered_in_per_stop_reset" #NOSONAR
        manager = SubscriptionManager()
        notify_later = _record(manager, "notify_later")
        dispatcher = Dispatcher()
        _build_service(tracker=CountingStateTracker("1"), manager=manager).register(dispatcher)
        for topic in ("AllData", "CountingState"):
            status, _, payload = dispatcher.dispatch(
                "POST", "/PassengerCountingService/Subscribe" + topic, _subscribe_body("Subscribe" + topic))
            root = ET.fromstring(payload)
            self.assertEqual(status, 200)
            self.assertEqual(ibisXml.operation_name(root),
                             "PassengerCountingService.Subscribe{}Response".format(topic))
            self.assertEqual(ibisXml.first_value(_find_local(root, "Active")), "true")
            self.assertTrue(manager.has_subscribers(topic))
        self.assertEqual([call[0] for call in notify_later], ["AllData", "CountingState"])
        for topic in ("AllData", "CountingState"):
            status, _, _ = dispatcher.dispatch(
                "POST", "/PassengerCountingService/Unsubscribe" + topic, _subscribe_body("Unsubscribe" + topic))
            self.assertEqual(status, 200)
            self.assertFalse(manager.has_subscribers(topic))

    def test_subscribe_all_data_initial_notification_uses_stop_counts(self):
        print "test_subscribe_all_data_initial_notification_uses_stop_counts" #NOSONAR
        manager = SubscriptionManager()
        notify_later = _record(manager, "notify_later")
        core = _FakeCore()
        service = _build_service(core=core, manager=manager)
        service.subscribe_all_data(_subscribe_body("SubscribeAllData"))
        build_xml = notify_later[0][1]
        root = ET.fromstring(build_xml())
        self.assertEqual(ibisXml.operation_name(root), "PassengerCountingService.GetAllDataResponse")
        self.assertIn("counts_dict", core.calls)

    def test_set_counter_data_notifies_all_data_subscribers(self):
        print "test_set_counter_data_notifies_all_data_subscribers" #NOSONAR
        manager = SubscriptionManager()
        manager.subscribe("AllData", "192.168.4.10", "8765", "/PassengerCountingService/AllData")
        notify_later = _record(manager, "notify_later")
        service = _build_service(manager=manager)
        service.set_counter_data(_set_counter_body(entered="7", left="2"))
        self.assertEqual(len(notify_later), 1)
        topic, build_xml = notify_later[0][0], notify_later[0][1]
        self.assertEqual(topic, "AllData")
        self.assertEqual(_counts_by_class(ET.fromstring(build_xml()))["Adult"], ("7", "2"))

    def test_set_counter_data_without_subscribers_does_not_notify(self):
        print "test_set_counter_data_without_subscribers_does_not_notify" #NOSONAR
        manager = SubscriptionManager()
        notify_later = _record(manager, "notify_later")
        _build_service(manager=manager).set_counter_data(_set_counter_body())
        self.assertEqual(notify_later, [])


if __name__ == "__main__":
    unittest.main()
