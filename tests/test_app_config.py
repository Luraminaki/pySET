"""Tests for pyset.modules.misc.models.AppConfig: environment overrides and value normalisation."""

import logging

import pytest
from pydantic import ValidationError

from pyset.modules.misc.models import AppConfig
from pyset.view_model_app import ViewModelApp
from tests.api_support import ADMIN_SECRET, UNIT_CONFIG, clear_config_environment

#: Admin secret set through the documented variable.
DOCUMENTED_SECRET = "from-PYSET_ADMIN_SECRET"
#: Admin secret set through the short fallback name.
FALLBACK_SECRET = "from-SECRET"
#: A developer's shell, as hostile as it gets: field names, aliases and both secret names, in
#: assorted cases (AppConfig matches them in any case), each with a valid value that differs from
#: UNIT_CONFIG's. The keys are config.json keys, like UNIT_CONFIG's.
HOSTILE_ENVIRONMENT = {
    "max_sessions": "1",
    "Session_TTL_Seconds": "1",
    "PENALTY_TIMEOUT_SECONDS": "99",
    "LOGGING_LEVEL": "DEBUG",
    "VERSION": "9.9.9-shell",
    "Ai": '{"easy": [1, 2]}',
    "SECRET": FALLBACK_SECRET,
    "pyset_admin_secret": DOCUMENTED_SECRET,
}
#: A level name ``logging`` doesn't know.
UNKNOWN_LEVEL = "VERBOSE"
#: ``logging.INFO`` as a number: the config takes level names only.
NUMERIC_LEVEL = 20


def _set_environment(monkeypatch: pytest.MonkeyPatch, variables: dict[str, str]) -> None:
    """Sets environment variables for one test.

    Args:
        monkeypatch: Pytest's monkeypatch fixture, which restores them afterwards.
        variables: Name -> value.
    """
    for name, value in variables.items():
        monkeypatch.setenv(name, value)


def test_a_hostile_environment_does_not_change_the_fixture_config(
    app_config: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What the autouse isolation runs removes every variable AppConfig would read."""
    _set_environment(monkeypatch, HOSTILE_ENVIRONMENT)
    assert AppConfig.model_validate(UNIT_CONFIG) != app_config  # The environment does bite.

    clear_config_environment(monkeypatch)

    assert AppConfig.model_validate(UNIT_CONFIG) == app_config


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        pytest.param({}, ADMIN_SECRET, id="config.json-only"),
        pytest.param({"SECRET": FALLBACK_SECRET}, FALLBACK_SECRET, id="SECRET-beats-config.json"),
        pytest.param(
            {"PYSET_ADMIN_SECRET": DOCUMENTED_SECRET},
            DOCUMENTED_SECRET,
            id="PYSET_ADMIN_SECRET-beats-config.json",
        ),
        pytest.param(
            {"SECRET": FALLBACK_SECRET, "PYSET_ADMIN_SECRET": DOCUMENTED_SECRET},
            DOCUMENTED_SECRET,
            id="PYSET_ADMIN_SECRET-beats-SECRET",
        ),
    ],
)
def test_admin_secret_precedence(
    monkeypatch: pytest.MonkeyPatch, environment: dict[str, str], expected: str
) -> None:
    """PYSET_ADMIN_SECRET beats SECRET, and either beats config.json's ``secret``."""
    _set_environment(monkeypatch, environment)

    assert AppConfig.model_validate(UNIT_CONFIG).secret == expected


def test_the_admin_secret_stays_out_of_the_public_config(monkeypatch: pytest.MonkeyPatch) -> None:
    """``get_config`` shows the admin secret under no name, whichever variable set it."""
    _set_environment(monkeypatch, {"PYSET_ADMIN_SECRET": DOCUMENTED_SECRET})

    public = ViewModelApp(AppConfig.model_validate(UNIT_CONFIG)).get_config().model_dump_json()

    assert DOCUMENTED_SECRET not in public


@pytest.mark.parametrize("level", ["info", "Info", "INFO"])
def test_logging_level_is_case_insensitive(level: str) -> None:
    """A level name in any case is accepted and stored upper-case, as ``logging`` wants it."""
    config = AppConfig.model_validate({**UNIT_CONFIG, "logging_level": level})

    assert config.logging_level == logging.getLevelName(logging.INFO)


def test_logging_level_from_the_environment_is_case_insensitive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``LOGGING_LEVEL=debug`` in the shell is DEBUG."""
    _set_environment(monkeypatch, {"LOGGING_LEVEL": "debug"})

    assert AppConfig.model_validate(UNIT_CONFIG).logging_level == logging.getLevelName(
        logging.DEBUG
    )


@pytest.mark.parametrize("level", [UNKNOWN_LEVEL, NUMERIC_LEVEL, ""])
def test_logging_level_rejects_anything_but_a_level_name(level: object) -> None:
    """An unknown name, a number or an empty value is refused at startup, not at the first log."""
    with pytest.raises(ValidationError):
        _ = AppConfig.model_validate({**UNIT_CONFIG, "logging_level": level})
