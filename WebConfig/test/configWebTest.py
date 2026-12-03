import base64
import copy
import json
import os
import shutil
import tempfile
import unittest
from collections import OrderedDict

from WebConfig import configPage
from WebConfig.configAuth import Authenticator, check_password, hash_password, DEFAULT_PASSWORD
from WebConfig.configSchema import SCHEMA, SECRET_MASK, validate_app, validate_pcs
from WebConfig.configStore import ConfigStore, masked, restore_secrets
from WebConfig.configWebApp import ConfigWebApp, changed_paths

APP = OrderedDict([
    ("APP_CONFIG_VERSION", "00.00"),
    ("project_name", "Napoles Metro APC PCS"),
    ("vdv_version", "2.1"),
    ("log_level", 5),
    ("counting_approach", "cumulative"),
    ("subscription", OrderedDict([("notification_trigger", "door_close"), ("notification_interval_secs", 5)])),
    ("ibis_ip", OrderedDict([
        ("http_port", 8080), ("device_name", "APC"), ("manufacturer", "VisualCounter"), ("device_class", "APC"),
        ("web_interface_address", ""), ("gnss_multicast", "224.85.85.85"), ("gnss_port", 6004),
        ("sntp_override", "")])),
    ("ftp_upload", OrderedDict([
        ("enabled", False), ("url", ""), ("port", 22), ("user", ""), ("pwd", "secret-pwd"),
        ("dest_path", "/logs"), ("timeout_secs", 30), ("delay_secs", 1)])),
])

PCS = OrderedDict([
    ("PCS_CONFIG_VERSION", "1.0"),
    ("PCS", OrderedDict([("PCS01_D1", OrderedDict([
        ("ip_forth_octet", 55), ("door_number", 1), ("door_id", "1"), ("profile", "wide_door")]))])),
])


def _app(**changes):
    app = copy.deepcopy(APP)
    for dotted, value in changes.items():
        keys = dotted.split("__")
        target = app
        for key in keys[:-1]:
            target = target.setdefault(key, OrderedDict())
        target[keys[-1]] = value
    return app


def _basic(user, password):
    return "Basic " + base64.b64encode((user + ":" + password).encode("utf-8")).decode("ascii")


class TestConfigSchema(unittest.TestCase):

    def test_current_configurations_are_valid(self):
        self.assertEqual({}, validate_app(APP))
        self.assertEqual({}, validate_pcs(PCS))

    def test_project_configurations_in_the_repository_are_valid(self):
        root = os.path.join(os.path.dirname(__file__), "..", "..", "Config", "Project configurations")
        for project in os.listdir(root):
            with open(os.path.join(root, project, "app_config.json")) as fd:
                self.assertEqual({}, validate_app(json.load(fd)), project)
            with open(os.path.join(root, project, "pcs_config.json")) as fd:
                self.assertEqual({}, validate_pcs(json.load(fd)), project)

    def test_numbers_are_checked(self):
        errors = validate_app(_app(ibis_ip__http_port=70000, subscription__notification_interval_secs="5"))
        self.assertEqual("Must be between 1 and 65535", errors["ibis_ip.http_port"])
        self.assertEqual("Must be a whole number", errors["subscription.notification_interval_secs"])

    def test_true_is_not_a_number(self):
        self.assertIn("ibis_ip.gnss_port", validate_app(_app(ibis_ip__gnss_port=True)))

    def test_choices_are_checked(self):
        errors = validate_app(_app(counting_approach="sometimes", log_level=9, ibis_ip__device_class="Apc"))
        self.assertIn("counting_approach", errors)
        self.assertIn("log_level", errors)
        self.assertIn("ibis_ip.device_class", errors)

    def test_log_level_must_be_a_number_not_text(self):
        self.assertIn("log_level", validate_app(_app(log_level="5")))

    def test_formats_are_checked(self):
        errors = validate_app(_app(ibis_ip__gnss_multicast="192.168.1.1",
                                   ibis_ip__web_interface_address="ftp://x", ibis_ip__sntp_override="host:99999",
                                   ftp_upload__dest_path="logs"))
        for key in ("ibis_ip.gnss_multicast", "ibis_ip.web_interface_address",
                    "ibis_ip.sntp_override", "ftp_upload.dest_path"):
            self.assertIn(key, errors)

    def test_valid_optional_formats(self):
        app = _app(ibis_ip__web_interface_address="http://192.168.4.55:8081/",
                   ibis_ip__sntp_override="192.168.4.10:123", ftp_upload__url="sftp.example.com")
        self.assertEqual({}, validate_app(app))

    def test_required_text_cannot_be_empty(self):
        self.assertEqual("Required", validate_app(_app(project_name="  "))["project_name"])

    def test_missing_required_value(self):
        app = _app()
        del app["ibis_ip"]["device_name"]
        self.assertEqual("Missing", validate_app(app)["ibis_ip.device_name"])

    def test_optional_sections_can_be_missing(self):
        app = _app()
        self.assertNotIn("cis", app)
        self.assertNotIn("config_web", app)
        self.assertEqual({}, validate_app(app))

    def test_cis_values_are_checked_when_present(self):
        errors = validate_app(_app(cis__mode="push", cis__language="italiano"))
        self.assertIn("cis.mode", errors)
        self.assertIn("cis.language", errors)

    def test_upload_needs_server_and_user_when_enabled(self):
        errors = validate_app(_app(ftp_upload__enabled=True))
        self.assertIn("ftp_upload.url", errors)
        self.assertIn("ftp_upload.user", errors)
        self.assertEqual({}, validate_app(_app(ftp_upload__enabled=True, ftp_upload__url="10.0.0.1",
                                               ftp_upload__user="apc")))

    def test_page_port_must_differ_from_ibis_port(self):
        self.assertIn("config_web.port", validate_app(_app(config_web__port=8080)))
        self.assertIn("config_web.port", validate_app(_app(ibis_ip__http_port=8081)))

    def test_doors_are_checked(self):
        pcs = copy.deepcopy(PCS)
        pcs["PCS"]["bad name"] = OrderedDict([("ip_forth_octet", 55), ("door_number", 0), ("door_id", ""),
                                              ("profile", "wide_door")])
        errors = validate_pcs(pcs)
        self.assertIn("PCS.bad name", errors)
        self.assertEqual("Same IP number as door PCS01_D1", errors["PCS.bad name.ip_forth_octet"])
        self.assertIn("PCS.bad name.door_number", errors)
        self.assertIn("PCS.bad name.door_id", errors)

    def test_at_least_one_door(self):
        self.assertIn("PCS", validate_pcs(OrderedDict([("PCS_CONFIG_VERSION", "1.0"), ("PCS", {})])))

    def test_not_objects(self):
        self.assertIn("", validate_app([]))
        self.assertIn("", validate_pcs("x"))

    def test_vdv_settings_valid(self):
        app = _app(vdv__pcs_version="1.0", vdv__dms_version="2.4", cis__version="2.2",
                   vdv__object_classes=["Adult", "Child"],
                   time_sync__enabled=False, time_sync__poll_secs=600, gnss__enabled=False,
                   cis__enabled=True, cis__language="it")
        self.assertEqual({}, validate_app(app))

    def test_service_version_must_be_offered(self):
        errors = validate_app(_app(vdv__pcs_version="", vdv__dms_version="2.1", cis__version="2.4"))
        for key in ("vdv.pcs_version", "vdv.dms_version", "cis.version"):
            self.assertIn(key, errors)

    def test_object_classes_checked(self):
        for value, expected in [
                (["Person"], "cannot be sent"),
                (["Adult", "Unidentified"], "cannot be sent"),
                (["Adult", "Adult"], "listed twice"),
                ([], "at least one ObjectClass"),
                ({"Adult": ["Adult"]}, "Must be a list")]:
            error = validate_app(_app(vdv__object_classes=value)).get("vdv.object_classes", "")
            self.assertIn(expected, error, value)

    def test_fields_that_do_not_apply_are_not_checked(self):
        # Poll mode does not renew subscriptions, subscribe mode does not poll.
        self.assertEqual({}, validate_app(_app(cis__mode="poll", cis__resubscribe_secs=0)))
        self.assertIn("cis.poll_secs", validate_app(_app(cis__mode="poll", cis__poll_secs=0)))
        self.assertEqual({}, validate_app(_app(cis__mode="subscribe", cis__poll_secs=0)))
        self.assertIn("cis.resubscribe_secs", validate_app(_app(cis__resubscribe_secs=0)))
        self.assertEqual({}, validate_app(_app(cis__enabled=False, cis__mode="x", cis__language="italiano")))
        self.assertEqual({}, validate_app(_app(gnss__enabled=False, ibis_ip__gnss_multicast="1.2.3.4")))
        self.assertEqual({}, validate_app(_app(time_sync__enabled=False, time_sync__poll_secs=1)))

    def test_show_if_refers_to_fields_with_defaults(self):
        paths = dict((tuple(f["path"]), f) for section in SCHEMA["app"] for f in section["fields"])
        for section in SCHEMA["app"]:
            for field in section["fields"]:
                for path, _ in field.get("show_if", []):
                    self.assertIn("default", paths[tuple(path)], path)

    def test_language_format(self):
        self.assertIn("cis.language", validate_app(_app(cis__language="italiano")))
        self.assertEqual({}, validate_app(_app(cis__language="de-CH")))

    def test_time_sync_period_limits(self):
        self.assertIn("time_sync.poll_secs", validate_app(_app(time_sync__poll_secs=5)))

    def test_leaving_stop_needs_the_cis(self):
        errors = validate_app(_app(cis__enabled=False, subscription__notification_trigger="leaving_stop"))
        self.assertIn("subscription.notification_trigger", errors)
        self.assertEqual({}, validate_app(_app(cis__enabled=False)))

    def test_every_section_has_a_tab(self):
        for section in SCHEMA["app"]:
            self.assertIn(section["tab"], ("settings", "vdv", "access"), section["id"])

    def test_schema_is_json(self):
        json.dumps(SCHEMA)


class TestConfigStore(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.store = ConfigStore(self.directory)

    def tearDown(self):
        shutil.rmtree(self.directory)

    def test_save_and_load_keep_order_and_backup(self):
        self.store.save(APP, PCS)
        app = _app(project_name="Changed")
        self.store.save(app, PCS)
        loaded_app, loaded_pcs = self.store.load()
        self.assertEqual(list(APP.keys()), list(loaded_app.keys()))
        self.assertEqual("Changed", loaded_app["project_name"])
        self.assertEqual(PCS, loaded_pcs)
        with open(os.path.join(self.directory, "app_config.json.bak")) as fd:
            self.assertEqual("Napoles Metro APC PCS", json.load(fd)["project_name"])
        self.assertFalse(os.path.exists(os.path.join(self.directory, "app_config.json.tmp")))

    def test_non_ascii_text(self):
        self.store.save(_app(project_name=u"N\u00e1poles"), PCS)
        self.assertEqual(u"N\u00e1poles", self.store.load()[0]["project_name"])

    def test_missing_files_load_empty(self):
        self.assertEqual((OrderedDict(), OrderedDict()), self.store.load())

    def test_masked_hides_passwords(self):
        shown = masked(_app(config_web__password_hash="pbkdf2_sha256$1$a$b"))
        self.assertEqual(SECRET_MASK, shown["ftp_upload"]["pwd"])
        self.assertEqual(SECRET_MASK, shown["config_web"]["password_hash"])
        self.assertEqual("secret-pwd", APP["ftp_upload"]["pwd"])

    def test_empty_password_is_not_masked(self):
        self.assertEqual("", masked(_app(ftp_upload__pwd=""))["ftp_upload"]["pwd"])

    def test_restore_secrets(self):
        sent = masked(APP)
        self.assertEqual("secret-pwd", restore_secrets(sent, APP)["ftp_upload"]["pwd"])
        changed = _app(ftp_upload__pwd="new")
        self.assertEqual("new", restore_secrets(changed, APP)["ftp_upload"]["pwd"])


class TestConfigAuth(unittest.TestCase):

    def test_hash_and_check(self):
        stored = hash_password("s3cret!", iterations=10)
        self.assertTrue(check_password("s3cret!", stored))
        self.assertFalse(check_password("other", stored))
        self.assertFalse(check_password("s3cret!", "garbage"))

    def test_default_password_when_none_stored(self):
        self.assertTrue(check_password(DEFAULT_PASSWORD, ""))
        self.assertFalse(check_password("x", ""))

    def test_authenticator(self):
        auth = Authenticator("admin", hash_password("pass123", iterations=10))
        self.assertFalse(auth.uses_default_password)
        self.assertTrue(auth.check(_basic("admin", "pass123")))
        self.assertTrue(auth.check(_basic("admin", "pass123")))
        self.assertFalse(auth.check(_basic("admin", "wrong")))
        self.assertFalse(auth.check(_basic("root", "pass123")))
        self.assertFalse(auth.check(None))
        self.assertFalse(auth.check("Basic !!!"))
        self.assertFalse(auth.check("Bearer x"))


class _Headers(dict):
    pass


class TestConfigWebApp(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.store = ConfigStore(self.directory)
        self.store.save(APP, PCS)
        self.restarts = []
        self.app = ConfigWebApp(self.store, lambda: self.restarts.append(1),
                                info_provider=lambda: {"version": "1.0", "door": "PCS01_D1"})
        self.auth = _basic("admin", DEFAULT_PASSWORD)

    def tearDown(self):
        shutil.rmtree(self.directory)

    def _call(self, method, path, body=None, auth=True, content_type="application/json"):
        headers = _Headers()
        if auth:
            headers["Authorization"] = self.auth
        if body is not None:
            headers["Content-Type"] = content_type
            body = json.dumps(body).encode("utf-8")
        status, kind, payload, extra = self.app.handle(method, path, headers, body or b"", client="10.0.0.9")
        data = json.loads(payload.decode("utf-8")) if kind.startswith("application/json") else payload
        return status, data, extra

    def _save(self, app, pcs=PCS, **extra):
        body = {"app": app, "pcs": pcs}
        body.update(extra)
        return self._call("POST", "/api/config", body)

    def test_login_required(self):
        status, _, headers = self._call("GET", "/", auth=False)
        self.assertEqual(401, status)
        self.assertIn("Basic", headers["WWW-Authenticate"])

    def test_ping_needs_no_login(self):
        self.assertEqual(200, self._call("GET", "/api/ping", auth=False)[0])

    def test_page(self):
        status, payload, _ = self._call("GET", "/")
        self.assertEqual(200, status)
        self.assertIn(b"transitIBISInterface configuration", payload)

    def test_page_is_ascii(self):
        configPage.HTML.encode("ascii")

    def test_get_config_hides_passwords(self):
        status, data, _ = self._call("GET", "/api/config")
        self.assertEqual(200, status)
        self.assertEqual(SECRET_MASK, data["app"]["ftp_upload"]["pwd"])
        self.assertEqual(PCS["PCS"]["PCS01_D1"]["door_id"], data["pcs"]["PCS"]["PCS01_D1"]["door_id"])
        self.assertTrue(data["default_password"])
        self.assertEqual("PCS01_D1", data["info"]["door"])
        self.assertIn("app", data["schema"])

    def test_save_valid_change_restarts(self):
        app = masked(_app(ibis_ip__device_name="APC-2", cis__mode="poll"))
        status, data, _ = self._save(app)
        self.assertEqual(200, status)
        self.assertTrue(data["saved"])
        self.assertEqual(["ibis_ip.device_name", "cis"], data["changes"])
        self.assertIsNone(data["web_port"])
        self.assertEqual([1], self.restarts)
        stored, _ = self.store.load()
        self.assertEqual("APC-2", stored["ibis_ip"]["device_name"])
        self.assertEqual("poll", stored["cis"]["mode"])
        self.assertEqual("secret-pwd", stored["ftp_upload"]["pwd"])

    def test_changed_page_port_is_returned(self):
        status, data, _ = self._save(masked(_app(config_web__port=8090)))
        self.assertEqual(200, status)
        self.assertEqual(8090, data["web_port"])

    def test_save_without_changes_does_not_restart(self):
        status, data, _ = self._save(masked(APP))
        self.assertEqual(200, status)
        self.assertFalse(data["saved"])
        self.assertEqual([], self.restarts)

    def test_invalid_values_are_not_saved(self):
        pcs = copy.deepcopy(PCS)
        pcs["PCS"]["PCS01_D1"]["ip_forth_octet"] = 300
        status, data, _ = self._save(masked(_app(ibis_ip__http_port=0)), pcs)
        self.assertEqual(400, status)
        self.assertIn("ibis_ip.http_port", data["errors"])
        self.assertIn("pcs:PCS.PCS01_D1.ip_forth_octet", data["errors"])
        self.assertEqual([], self.restarts)
        self.assertEqual(8080, self.store.load()[0]["ibis_ip"]["http_port"])

    def test_unknown_keys_are_kept(self):
        app = masked(_app(extra_setting=OrderedDict([("a", 1)]), project_name="P2"))
        self.assertEqual(200, self._save(app)[0])
        self.assertEqual({"a": 1}, self.store.load()[0]["extra_setting"])

    def test_new_password(self):
        status, data, _ = self._save(masked(APP), new_password="newpass1")
        self.assertEqual(200, status)
        self.assertEqual(["config_web"], data["changes"])
        stored_hash = self.store.load()[0]["config_web"]["password_hash"]
        self.assertTrue(check_password("newpass1", stored_hash))
        self.assertNotIn("newpass1", json.dumps(self.store.load()[0]))
        # The hash is kept when the page sends it back masked.
        self.assertEqual(200, self._save(masked(self.store.load()[0]))[0])
        self.assertEqual(stored_hash, self.store.load()[0]["config_web"]["password_hash"])

    def test_short_password_is_refused(self):
        status, data, _ = self._save(masked(APP), new_password="abc")
        self.assertEqual(400, status)
        self.assertIn("new_password", data["errors"])

    def test_bad_json(self):
        headers = _Headers(Authorization=self.auth)
        headers["Content-Type"] = "application/json"
        status, _, payload, _ = self.app.handle("POST", "/api/config", headers, b"{not json")
        self.assertEqual(400, status)
        self.assertIn(b"Not valid JSON", payload)

    def test_post_needs_json_content_type(self):
        status, _, _ = self._call("POST", "/api/config", {"app": APP, "pcs": PCS}, content_type="text/plain")
        self.assertEqual(415, status)

    def test_restart(self):
        status, data, _ = self._call("POST", "/api/restart", {})
        self.assertEqual(200, status)
        self.assertEqual([1], self.restarts)

    def test_write_error_is_reported_and_nothing_restarts(self):
        def fail(app, pcs):
            raise IOError("Read-only file system")
        self.store.save = fail
        status, data, _ = self._save(masked(_app(project_name="P2")))
        self.assertEqual(500, status)
        self.assertIn("Read-only file system", data["errors"][""])
        self.assertEqual([], self.restarts)

    def test_not_found(self):
        self.assertEqual(404, self._call("GET", "/nothing")[0])

    def test_changed_paths(self):
        old = _app()
        new = _app(ibis_ip__gnss_port=1, cis__mode="poll")
        self.assertEqual(["ibis_ip.gnss_port", "cis"], changed_paths(old, new))


if __name__ == "__main__":
    unittest.main()
