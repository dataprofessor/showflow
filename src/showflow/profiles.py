"""Local encrypted Playwright state. Never import the user's normal browser profile."""

import json
import os
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .credentials import check, private_dir


class ProfileError(RuntimeError):
    """A private profile could not be opened safely."""


def _root():
    return private_dir(private_dir(Path.home() / ".showflow") / "profiles")


def _name(value):
    if not isinstance(value, str) or not re.fullmatch("[a-z][a-z0-9_-]{0,39}", value):
        raise ValueError("Choose a lowercase profile name of up to 40 characters")
    if re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[1-9]", value):
        raise ValueError("Reserved profile name")
    return value


def _keychain():
    # Choose native backends explicitly. Never use third-party plaintext fallbacks.
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring
    elif sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring as Keyring
    elif sys.platform.startswith("linux"):
        from keyring.backends.SecretService import Keyring
    else:
        raise ProfileError("No supported OS keychain")
    backend = Keyring()
    if sys.platform == "win32":
        # Avoid the default enterprise credential roaming policy.
        backend.persist = "local machine"
    return backend


_SERVICE = "showflow.browser.v1"


def _key(name, operation):
    from cryptography.fernet import Fernet

    try:
        store = _keychain()
        value = store.get_password(_SERVICE, name)
        if operation == "delete":
            if value:
                store.delete_password(_SERVICE, name)
            return
        if operation == "create" and not value:
            value = Fernet.generate_key().decode("ascii")
            store.set_password(_SERVICE, name, value)
        if value:
            return Fernet(value.encode("ascii"))
    except Exception:  # noqa: BLE001 - backend errors may include sensitive data
        raise ProfileError("Unlock the native OS keychain or use an ephemeral session") from None
    raise ProfileError("Unlock the native OS keychain or use an ephemeral session")


def names():
    root = _root()
    return sorted(p.stem for p in root.glob("*.state") if not p.is_symlink() and p.is_file())


@contextmanager
def _lock(name):
    name = _name(name)
    root = _root()
    lock = root / (name + ".lock")
    if lock.is_symlink():
        raise ProfileError("Unsafe lock")
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        check(lock)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ProfileError("Profile is already in use") from None
        path = root / (name + ".state")
        if path.is_symlink():
            raise ProfileError("Unsafe profile")
        if path.exists():
            check(path)
        yield path
    finally:
        os.close(fd)


def _save(path, key, sites):
    data = key.encrypt(json.dumps(sites, allow_nan=False).encode())
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def create(name):
    with _lock(name) as path:
        if path.exists():
            raise ProfileError("Profile already exists")
        _save(path, _key(name, "create"), {})


def delete(name):
    with _lock(name) as path:
        if not path.exists():
            raise ProfileError("Unknown profile")
        _key(name, "delete")
        path.unlink()


@contextmanager
def session(name):
    with _lock(name) as path:
        if not path.is_file():
            raise ProfileError("Create this profile first with showflow profile create")
        key = _key(name, "read")
        try:
            data = json.loads(key.decrypt(path.read_bytes()))
            if not isinstance(data, dict):
                raise TypeError
        except Exception:  # noqa: BLE001 - do not expose profile contents
            raise ProfileError("Cannot decrypt this profile") from None
        original = json.dumps(data)
        yield data
        if original != json.dumps(data):
            _save(path, key, data)
