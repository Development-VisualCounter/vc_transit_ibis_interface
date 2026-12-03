"""Requests of the configuration page: the page itself, reading and saving the configuration, restarting."""
import json
from collections import OrderedDict

from Utils.logSupport import log
from WebConfig import configPage
from WebConfig.configAuth import Authenticator, MIN_PASSWORD_LENGTH, hash_password
from WebConfig.configSchema import (SCHEMA, SECRET_MASK, DEFAULT_WEB_PORT, DEFAULT_WEB_USER,
                                    get_path, set_path, validate_app, validate_pcs)
from WebConfig.configStore import masked, restore_secrets

REALM = "transitIBISInterface configuration"
JSON_TYPE = "application/json"


def _response(status, payload, content_type=JSON_TYPE, headers=None):
    if content_type == JSON_TYPE:
        payload = json.dumps(payload)
    if not isinstance(payload, bytes):
        payload = payload.encode("utf-8")
    return status, content_type + "; charset=utf-8", payload, headers or {}


def changed_paths(old, new, prefix=""):
    """Dotted names of the values that differ between two configurations."""
    changes = []
    for key in list(old.keys()) + [k for k in new.keys() if k not in old]:
        name = prefix + key
        before, after = old.get(key), new.get(key)
        if isinstance(before, dict) and isinstance(after, dict):
            changes.extend(changed_paths(before, after, name + "."))
        elif before != after:
            changes.append(name)
    return changes


class ConfigWebApp(object):

    def __init__(self, store, restarter, info_provider=None):
        self._store = store
        self._restarter = restarter
        self._info_provider = info_provider or (lambda: {})
        app, _ = store.load()
        web = app.get("config_web", {})
        self._auth = Authenticator(web.get("user", DEFAULT_WEB_USER), web.get("password_hash", ""))

    def handle(self, method, path, headers, body, client=""):
        """headers: a dict-like object with .get(). Returns (status, content type, body, extra headers)."""
        route = path.split("?", 1)[0]
        if (method, route) == ("GET", "/api/ping"):
            return _response(200, {"ok": True})
        if not self._auth.check(headers.get("Authorization")):
            return _response(401, "Login required", "text/plain",
                             {"WWW-Authenticate": 'Basic realm="{}"'.format(REALM)})
        if method == "GET" and route in ("/", "/index.html"):
            return _response(200, configPage.HTML, "text/html")
        if (method, route) == ("GET", "/api/config"):
            return self._get_config()
        if method == "POST" and route in ("/api/config", "/api/restart"):
            if not (headers.get("Content-Type") or "").startswith(JSON_TYPE):
                return _response(415, {"error": "Send the request as application/json"})
            if route == "/api/restart":
                log.info("{} --> restart requested from {}".format(self.__class__.__name__, client))
                self._restarter()
                return _response(200, {"restarting": True})
            return self._save(body, client)
        return _response(404, {"error": "Not found"})

    def _get_config(self):
        app, pcs = self._store.load()
        return _response(200, OrderedDict([
            ("app", masked(app)),
            ("pcs", pcs),
            ("schema", SCHEMA),
            ("secret_mask", SECRET_MASK),
            ("default_password", self._auth.uses_default_password),
            ("min_password_length", MIN_PASSWORD_LENGTH),
            ("info", self._info_provider()),
        ]))

    def _save(self, body, client):
        try:
            request = json.loads(body.decode("utf-8") if isinstance(body, bytes) else body,
                                 object_pairs_hook=OrderedDict)
        except ValueError as error:
            return _response(400, {"errors": {"": "Not valid JSON: {}".format(error)}})
        if not isinstance(request, dict):
            return _response(400, {"errors": {"": "Send an object with app and pcs"}})
        stored_app, stored_pcs = self._store.load()
        app, pcs = request.get("app"), request.get("pcs")
        errors = {}
        if isinstance(app, dict):
            restore_secrets(app, stored_app)
            errors.update(self._set_new_password(app, request.get("new_password")))
            errors.update(validate_app(app))
        else:
            errors["app"] = "app_config.json must be a JSON object"
        pcs_errors = validate_pcs(pcs)
        errors.update(dict(("pcs:" + key, value) for key, value in pcs_errors.items()))
        if errors:
            return _response(400, {"errors": errors})

        changes = changed_paths(stored_app, app) + ["pcs:" + name for name in changed_paths(stored_pcs, pcs)]
        if not changes:
            return _response(200, {"saved": False, "restarting": False, "changes": []})
        try:
            self._store.save(app, pcs)
        except (IOError, OSError) as error:
            log.error("{} --> could not save the configuration: {}".format(self.__class__.__name__, error))
            return _response(500, {"errors": {"": "Could not write the files: {}".format(error)}})
        log.info("{} --> configuration saved from {}, changed: {}. Restarting".format(
            self.__class__.__name__, client, ", ".join(changes)))
        self._restarter()
        old_port = get_path(stored_app, ["config_web", "port"]) or DEFAULT_WEB_PORT
        new_port = get_path(app, ["config_web", "port"]) or DEFAULT_WEB_PORT
        # Only a changed port moves the page; otherwise it reloads where it is (it may be behind a forwarded port).
        return _response(200, {"saved": True, "restarting": True, "changes": changes,
                               "web_port": new_port if new_port != old_port else None})

    @staticmethod
    def _set_new_password(app, new_password):
        if not new_password:
            return {}
        if len(new_password) < MIN_PASSWORD_LENGTH:
            return {"new_password": "At least {} characters".format(MIN_PASSWORD_LENGTH)}
        set_path(app, ["config_web", "password_hash"], hash_password(new_password))
        return {}

