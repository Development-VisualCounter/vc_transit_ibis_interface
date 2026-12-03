"""Reads and writes app_config.json and pcs_config.json for the configuration page."""
import copy
import io
import json
import os
import shutil
from collections import OrderedDict

from WebConfig.configSchema import SECRET_MASK, SECRET_PATHS, get_path, has_path, set_path

APP_FILE = "app_config.json"
PCS_FILE = "pcs_config.json"
BACKUP_SUFFIX = ".bak"

# Python 2 has no os.replace; its os.rename already replaces the file on Linux.
_replace = getattr(os, "replace", os.rename)


def to_json(data):
    text = json.dumps(data, indent=2, separators=(",", ": "), ensure_ascii=False)
    if isinstance(text, bytes):  # Python 2 gives str when every value is plain ASCII
        text = text.decode("utf-8")
    return text + u"\n"


def masked(app):
    """A copy of app_config with the passwords replaced by SECRET_MASK, to send to the browser."""
    shown = copy.deepcopy(app)
    for path in SECRET_PATHS:
        if get_path(shown, path):
            set_path(shown, path, SECRET_MASK)
    return shown


def restore_secrets(app, stored):
    """Puts back the stored passwords where the browser sent SECRET_MASK, that is, left them unchanged."""
    for path in SECRET_PATHS:
        if get_path(app, path) == SECRET_MASK:
            if has_path(stored, path):
                set_path(app, path, get_path(stored, path))
            else:
                set_path(app, path, "")
    return app


class ConfigStore(object):

    def __init__(self, config_dir):
        self._app_path = os.path.join(config_dir, APP_FILE)
        self._pcs_path = os.path.join(config_dir, PCS_FILE)

    def load(self):
        return self._read(self._app_path), self._read(self._pcs_path)

    def save(self, app, pcs):
        """Writes both files. The previous version of each one is kept as <file>.bak."""
        self._write(self._app_path, app)
        self._write(self._pcs_path, pcs)

    @staticmethod
    def _read(path):
        if not os.path.exists(path):
            return OrderedDict()
        with io.open(path, "r", encoding="utf-8") as fd:
            return json.load(fd, object_pairs_hook=OrderedDict)

    @staticmethod
    def _write(path, data):
        # Write next to the file and rename, so a power cut never leaves a half-written file.
        temporary = path + ".tmp"
        with io.open(temporary, "w", encoding="utf-8") as fd:
            fd.write(to_json(data))
            fd.flush()
            os.fsync(fd.fileno())
        if os.path.exists(path):
            shutil.copyfile(path, path + BACKUP_SUFFIX)
        _replace(temporary, path)
