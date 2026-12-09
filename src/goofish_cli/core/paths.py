"""Writable state-directory resolution for sandboxed / containerised runs.

Background
----------
In restricted environments (sandboxed agents, CI containers, locked-down
Windows profiles) the user's home directory and the OS temp directory are
often **read-only**.  The CLI keeps all of its runtime state there:

* the cookie jar (``~/.goofish-cli/cookies.json``)
* the browser profile directories (``~/.goofish-cli/profiles``)
* the playwright scratch directories (``%TEMP%\\playwright-artifacts-*``)
* the circuit-breaker / rate-limiter / IM-token files
  (``~/.goofish-cli/circuit.json``, ``limiter.json``, ``im_token.json``)

When those paths are not writable the failure modes are nasty: the browser
never starts, cookies cannot be persisted, and the guarded write operations
raise *"local guard state could not be persisted"*.  Because these happen
inside a browser-launch helper, the CLI frequently **hangs without any
output** instead of failing loudly.

This module funnels every on-disk location into a single, **deterministic
and writable** directory, resolved in a fixed order so that different
processes on the same machine always agree on the location (the login state
has to be shareable between processes):

``GOOFISH_STATE_DIR`` > ``~/.goofish-cli`` > ``$XDG_STATE_HOME/goofish-cli``
> ``./.goofish-state`` > ``<tempdir>/goofish-cli``

Every individual path can also be overridden on its own
(``GOOFISH_COOKIES_PATH``, ``GOOFISH_PROFILES_DIR``, ``GOOFISH_TMP_DIR``,
``GOOFISH_GUARD_PATH``, ``GOOFISH_LIMITER_PATH``).
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


def _state_home() -> Path:
    """XDG-style per-user state directory (falls back to ``~/.local/state``)."""
    xdg = os.environ.get("XDG_STATE_HOME")
    if xdg:
        return Path(xdg) / "goofish-cli"
    return Path.home() / ".local" / "state" / "goofish-cli"


# Candidate order is fixed: the first one that exists or can be created and
# is writable wins.
_FALLBACK_DIRS = (
    _state_home(),
    Path.cwd() / ".goofish-state",
)


def _writable(path: Path) -> bool:
    """Return ``True`` when ``path`` can be created and written to.

    The probe deliberately uses a plain write + unlink instead of
    ``tempfile.NamedTemporaryFile(delete=True)``: on some sandboxes the
    latter blocks forever on a non-writable directory instead of raising,
    which hangs the whole process with no output.
    """
    probe = path / "_probe_write.tmp"
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe.write_text("x")
        probe.unlink()
        return True
    except Exception:  # noqa: BLE001
        return False


def state_dir() -> Path:
    """Return the writable state directory (cached via the env override)."""
    override = os.environ.get("GOOFISH_STATE_DIR")
    if override:
        return Path(override)
    for cand in (Path.home() / ".goofish-cli", *_FALLBACK_DIRS):
        if _writable(cand):
            return cand
    return Path(tempfile.gettempdir()) / "goofish-cli"


def cookies_path() -> Path:
    """Path of the cookie jar (same semantics as ``session.resolve_cookie_path``)."""
    env = os.environ.get("GOOFISH_COOKIES_PATH")
    if env:
        return Path(env)
    return state_dir() / "cookies.json"


def profiles_dir() -> Path:
    """Root directory for the browser profiles."""
    env = os.environ.get("GOOFISH_PROFILES_DIR")
    if env:
        return Path(env)
    return state_dir() / "profiles"


def temp_dir() -> Path:
    """Scratch directory for playwright / the node driver (must be writable)."""
    env = os.environ.get("GOOFISH_TMP_DIR")
    if env:
        return Path(env)
    return state_dir() / "tmp"


def guard_path() -> Path:
    """Circuit-breaker state file."""
    env = os.environ.get("GOOFISH_GUARD_PATH")
    if env:
        return Path(env)
    return state_dir() / "circuit.json"


def limiter_path() -> Path:
    """Rate-limiter budget file."""
    env = os.environ.get("GOOFISH_LIMITER_PATH")
    if env:
        return Path(env)
    return state_dir() / "limiter.json"


def apply_env() -> None:
    """Export the resolved paths so child processes use the same location.

    ``TMPDIR`` alone is not enough: python's :func:`tempfile.gettempdir`
    honours ``TMPDIR`` while Node's ``os.tmpdir()`` honours ``TEMP``/``TMP``.
    The playwright driver runs under Node, so all three have to be set.
    """
    for key, value in (
        ("GOOFISH_COOKIES_PATH", str(cookies_path())),
        ("GOOFISH_PROFILES_DIR", str(profiles_dir())),
        ("GOOFISH_TMP_DIR", str(temp_dir())),
        ("GOOFISH_GUARD_PATH", str(guard_path())),
        ("GOOFISH_LIMITER_PATH", str(limiter_path())),
    ):
        os.environ.setdefault(key, value)
    tmp = str(temp_dir())
    os.environ["TMPDIR"] = tmp
    os.environ["TEMP"] = tmp
    os.environ["TMP"] = tmp
    tempfile.tempdir = tmp
