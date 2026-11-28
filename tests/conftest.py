"""Shared pytest fixtures for the pySET test suite."""

# pylint: disable=redefined-outer-name  # pytest injects fixtures by parameter name

import json
import logging
import time
from typing import TYPE_CHECKING

import pytest

from pyset import server_app
from pyset.modules.game import player as player_module
from pyset.modules.game import round_clock as round_clock_module
from pyset.modules.misc.models import AppConfig
from pyset.modules.web.app_factory import NOT_FOUND_TEMPLATE
from pyset.session_store import SessionStore
from pyset.view_model_app import ViewModelApp
from tests.api_support import (
    INDEX_PAGE,
    NOT_FOUND_PAGE,
    UNIT_CONFIG,
    clear_config_environment,
)
from tests.game_support import FAKE_CLOCK_START, FakeClock

if TYPE_CHECKING:
    from pathlib import Path

    from flask.testing import FlaskClient


@pytest.fixture(autouse=True)
def _isolated_from_real_environment(tmp_path: "Path", monkeypatch: pytest.MonkeyPatch) -> None:
    """Keeps tests deterministic regardless of the developer's own shell/.env setup.

    AppConfig reads every field (``MAX_SESSIONS``, ``SECRET``, ``PYSET_ADMIN_SECRET``...) from the
    environment, in any case, and from a `.env` file in the working directory, and both take
    precedence over whatever a fixture passes explicitly. Without this, a developer who has set
    any of them for their own local server run would see fixtures like `secret='top-secret'`
    silently overridden when running the test suite. Working in `tmp_path` also keeps the
    rotating log file of `create_app` out of the repo.

    Args:
        tmp_path: Pytest's per-test temporary directory.
        monkeypatch: Pytest's monkeypatch fixture.
    """
    clear_config_environment(monkeypatch)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def app_config() -> AppConfig:
    """Small, deterministic configuration for unit tests (no penalty delay, small session cap).

    Returns:
        AppConfig: The configuration.
    """
    return AppConfig.model_validate(UNIT_CONFIG)


@pytest.fixture
def vm(app_config: AppConfig) -> ViewModelApp:
    """A ViewModelApp wired with the test config, exercised without going through Flask.

    Args:
        app_config: The unit test configuration.

    Returns:
        ViewModelApp: The view model.
    """
    return ViewModelApp(app_config)


@pytest.fixture
def session_store(app_config: AppConfig) -> SessionStore:
    """A SessionStore wired with the test config, for direct unit testing.

    Args:
        app_config: The unit test configuration.

    Returns:
        SessionStore: The store.
    """
    return SessionStore(config=app_config, logger=logging.getLogger(__name__))


@pytest.fixture
def dist_path(tmp_path: "Path") -> "Path":
    """A placeholder ``flask/dist``: the HTTP tests don't need the real frontend build.

    Args:
        tmp_path: Pytest's per-test temporary directory.

    Returns:
        Path: The directory, holding an index and a 404 page.
    """
    dist = tmp_path / "dist"
    dist.mkdir()
    _ = (dist / "index.html").write_text(INDEX_PAGE, encoding="utf-8")
    _ = (dist / NOT_FOUND_TEMPLATE).write_text(NOT_FOUND_PAGE, encoding="utf-8")
    return dist


@pytest.fixture
def config_file(tmp_path: "Path") -> "Path":
    """The unit test configuration, written as the JSON file ``create_app`` reads.

    Args:
        tmp_path: Pytest's per-test temporary directory.

    Returns:
        Path: The file.
    """
    path = tmp_path / "config.json"
    _ = path.write_text(json.dumps(UNIT_CONFIG), encoding="utf-8")
    return path


@pytest.fixture
def client(config_file: "Path", dist_path: "Path") -> "FlaskClient":
    """A test client of the real Flask app (routing, JSON wire format, aliases).

    Args:
        config_file: The configuration file.
        dist_path: The placeholder frontend build.

    Returns:
        FlaskClient: The client.
    """
    app = server_app.create_app(str(config_file), dist_path=str(dist_path))
    app.config.update(TESTING=True)
    return app.test_client()


@pytest.fixture
def fake_clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    """Replaces the clock of the game modules that read time with one moved by hand.

    Args:
        monkeypatch: Pytest's monkeypatch fixture.

    Returns:
        FakeClock: The clock, starting at FAKE_CLOCK_START.
    """
    clock = FakeClock(FAKE_CLOCK_START)
    for module in (player_module, round_clock_module):
        monkeypatch.setattr(module, time.__name__, clock)
    return clock
