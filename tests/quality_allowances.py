"""pySET's own exceptions to the project-wide quality tests (dead code, repeated logic).

Kept apart from ``test_unused.py`` and ``test_duplication.py``: the gunicorn settings and the
``KNOWN_*`` lists live here. The exemptions for what a framework calls by itself (``visit_Name``,
``settings_customise_sources``, and the ``@export``, ``@route`` and ``@model_validator``
methods) stay in ``test_unused.py``, as its ``FRAMEWORK_HOOKS`` and ``HOOK_DECORATORS``. The
``KNOWN_*`` lists are frozen: they may only shrink, and a test fails on an entry that no longer
applies.
"""

from gunicorn.config import KNOWN_SETTINGS

from tests.test_conventions import GUNICORN_CONFIG_DIR, ROOT

#: Module-level names gunicorn reads from a ``-c`` config module, from gunicorn's own registry.
GUNICORN_SETTINGS = frozenset(setting.name for setting in KNOWN_SETTINGS)


def without_line(entry: str) -> str:
    """Drop the line number from a report entry (lines drift; entries are keyed without them).

    Args:
        entry: ``path:line name``.

    Returns:
        ``path name``.
    """
    where, _, rest = entry.partition(":")
    return f"{where} {rest.partition(' ')[2]}"


#: Product definitions only the tests use, kept on the owner's call: ``path name`` -> reason.
KNOWN_DEAD: dict[str, str] = {}
#: Repeated runs of product logic kept for now, by their places (see ``test_duplication.places``),
#: with the reason.
KNOWN_REPEATED_RUNS: dict[frozenset[str], str] = {}


def is_allowed_dead(entry: str) -> bool:
    """Tell whether an unreferenced product definition is a known exception.

    Args:
        entry: ``path:line name``, as ``unreferenced`` reports it.

    Returns:
        Whether it is a gunicorn setting of a config module, or listed in :data:`KNOWN_DEAD`.
    """
    spot = without_line(entry)
    where, _, name = spot.partition(" ")
    is_setting = (ROOT / where).is_relative_to(GUNICORN_CONFIG_DIR) and name in GUNICORN_SETTINGS
    return is_setting or spot in KNOWN_DEAD
