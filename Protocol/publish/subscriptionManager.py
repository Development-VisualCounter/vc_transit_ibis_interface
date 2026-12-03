import urllib2
from threading import Lock, Timer

from Utils import ibisXml
from Utils.logSupport import log

ALL_DATA = "AllData"
COUNTING_STATE = "CountingState"

INITIAL_NOTIFICATION_DELAY_SECS = 0.5


class Subscriber(object):

    def __init__(self, client_ip, reply_port, reply_path):
        self.client_ip = client_ip
        self.reply_port = int(reply_port)
        self.reply_path = reply_path
        self.url = "http://{}:{}{}".format(client_ip, reply_port, reply_path)

    def matches(self, client_ip, reply_port, reply_path):
        return (self.client_ip == client_ip
                and self.reply_port == int(reply_port)
                and self.reply_path == reply_path)


class SubscriptionManager(object):

    def __init__(self):
        self._lock = Lock()
        self._subscribers = {}

    def subscribe(self, topic, client_ip, reply_port, reply_path):
        with self._lock:
            subscribers = self._subscribers.setdefault(topic, [])
            for sub in subscribers:
                if sub.matches(client_ip, reply_port, reply_path):
                    log.info("SubscriptionManager --> {} subscriber already registered: {}".format(topic, sub.url))
                    return True
            subscriber = Subscriber(client_ip, reply_port, reply_path)
            subscribers.append(subscriber)
            log.info("SubscriptionManager --> {} subscriber added: {}".format(topic, subscriber.url))
            return True

    def unsubscribe(self, topic, client_ip, reply_port, reply_path):
        with self._lock:
            subscribers = self._subscribers.get(topic, [])
            remaining = [s for s in subscribers if not s.matches(client_ip, reply_port, reply_path)]
            self._subscribers[topic] = remaining
            removed = len(subscribers) - len(remaining)
            log.info("SubscriptionManager --> {} unsubscribe: removed={} remaining={}".format(
                topic, removed, len(remaining)))
            return removed > 0

    def has_subscribers(self, topic):
        with self._lock:
            return len(self._subscribers.get(topic, [])) > 0

    def notify(self, topic, xml_data):
        with self._lock:
            subscribers = list(self._subscribers.get(topic, []))
        for subscriber in subscribers:
            self._post(subscriber.url, xml_data, topic)

    def notify_later(self, topic, build_xml, subscriber=None):
        def send():
            try:
                xml_data = build_xml()
            except Exception as error:
                log.error("SubscriptionManager --> {} notification build failed: {}".format(topic, error))
                return
            if subscriber is None:
                self.notify(topic, xml_data)
            else:
                self._post(subscriber.url, xml_data, topic)

        timer = Timer(INITIAL_NOTIFICATION_DELAY_SECS, send)
        timer.daemon = True
        timer.start()

    def handle_subscribe(self, service, topic, body, build_xml):
        info = self.subscriber_info(body)
        accepted = info is not None and self.subscribe(topic, *info)
        log.info("{} --> Subscribe{} from {} accepted={}".format(service, topic, info, accepted))
        if accepted:
            self.notify_later(topic, build_xml, Subscriber(*info))
        return ibisXml.subscription_response(service, "Subscribe" + topic, active=accepted)

    def handle_unsubscribe(self, service, topic, body):
        info = self.subscriber_info(body)
        removed = info is not None and self.unsubscribe(topic, *info)
        log.info("{} --> Unsubscribe{} from {} removed={}".format(service, topic, info, removed))
        return ibisXml.subscription_response(service, "Unsubscribe" + topic, active=removed)

    def subscribe_all_data(self, client_ip, reply_port, reply_path):
        return self.subscribe(ALL_DATA, client_ip, reply_port, reply_path)

    def unsubscribe_all_data(self, client_ip, reply_port, reply_path):
        return self.unsubscribe(ALL_DATA, client_ip, reply_port, reply_path)

    def subscribe_counting_state(self, client_ip, reply_port, reply_path):
        return self.subscribe(COUNTING_STATE, client_ip, reply_port, reply_path)

    def unsubscribe_counting_state(self, client_ip, reply_port, reply_path):
        return self.unsubscribe(COUNTING_STATE, client_ip, reply_port, reply_path)

    def has_all_data_subscribers(self):
        return self.has_subscribers(ALL_DATA)

    def has_counting_state_subscribers(self):
        return self.has_subscribers(COUNTING_STATE)

    def notify_all_data(self, xml_data):
        self.notify(ALL_DATA, xml_data)

    def notify_counting_state(self, xml_data):
        self.notify(COUNTING_STATE, xml_data)

    @staticmethod
    def _post(url, xml_data, label):
        try:
            request = urllib2.Request(url, xml_data, {"Content-Type": "text/xml"})
            response = urllib2.urlopen(request, timeout=5)
            response.close()
            log.info("SubscriptionManager --> {} notification sent to {}".format(label, url))
        except Exception as error:
            log.error("SubscriptionManager --> {} notification to {} failed: {}".format(label, url, error))

    @staticmethod
    def parse_subscriber_info(body):
        root = ibisXml.parse_request(body)
        client_ip = ibisXml.scalar(root, "Client-IP-Address")
        reply_port = ibisXml.scalar(root, "ReplyPort")
        reply_path = ibisXml.scalar(root, "ReplyPath")
        return client_ip, reply_port, reply_path

    @staticmethod
    def subscriber_info(body):
        try:
            client_ip, reply_port, reply_path = SubscriptionManager.parse_subscriber_info(body)
            int(reply_port)
        except Exception as error:
            log.warning("SubscriptionManager --> invalid subscription request: {}".format(error))
            return None
        if not client_ip or not reply_path:
            log.warning("SubscriptionManager --> subscription request without Client-IP-Address or ReplyPath")
            return None
        return client_ip.strip(), reply_port.strip(), reply_path.strip()
