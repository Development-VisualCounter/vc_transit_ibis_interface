"""User and password of the configuration page (HTTP Basic authentication).

The password is stored in app_config.json as config_web.password_hash, never in clear.
While there is no password_hash the password is DEFAULT_PASSWORD, and the page asks to change it."""
import base64
import binascii
import hashlib
import hmac
import os
import threading

DEFAULT_PASSWORD = "admin"
ITERATIONS = 20000
SCHEME = "pbkdf2_sha256"
MIN_PASSWORD_LENGTH = 6


def _bytes(text):
    return text.encode("utf-8") if not isinstance(text, bytes) else text


def hash_password(password, salt=None, iterations=ITERATIONS):
    salt = salt or binascii.hexlify(os.urandom(16)).decode("ascii")
    digest = hashlib.pbkdf2_hmac("sha256", _bytes(password), _bytes(salt), iterations)
    return "{}${}${}${}".format(SCHEME, iterations, salt, binascii.hexlify(digest).decode("ascii"))


def check_password(password, stored_hash):
    if not stored_hash:
        return hmac.compare_digest(_bytes(password), _bytes(DEFAULT_PASSWORD))
    try:
        scheme, iterations, salt, _ = stored_hash.split("$")
        expected = hash_password(password, salt, int(iterations))
    except ValueError:
        return False
    return scheme == SCHEME and hmac.compare_digest(_bytes(expected), _bytes(stored_hash))


class Authenticator(object):
    """Checks the Authorization header. Accepted headers are remembered, so the slow hash runs once."""

    def __init__(self, user, password_hash):
        self._user = user
        self._password_hash = password_hash or ""
        self._accepted = set()
        self._lock = threading.Lock()

    @property
    def uses_default_password(self):
        return not self._password_hash

    def check(self, header):
        if not header or not header.startswith("Basic "):
            return False
        with self._lock:
            if header in self._accepted:
                return True
        try:
            decoded = base64.b64decode(header[len("Basic "):].strip()).decode("utf-8")
        except (TypeError, ValueError, binascii.Error):
            return False
        user, _, password = decoded.partition(":")
        if not (hmac.compare_digest(_bytes(user), _bytes(self._user)) and check_password(password, self._password_hash)):
            return False
        with self._lock:
            self._accepted.add(header)
        return True
